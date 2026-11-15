#!/usr/bin/env python3
"""CME index roll dates and Cboe monthly VX dates; no trading actions."""
import csv, io, json, re, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
CME = 'https://www.cmegroup.com/trading/equity-index/rolldates.html'
CBOE = 'https://www.cboe.com/markets/us/futures/market-statistics/settlement/futures/daily'
CSV = 'https://www-api.cboe.com/us/futures/market_statistics/settlement/csv?dt='
SPEC = 'https://www.cboe.com/tradable_products/vix/vix_futures/specifications'
ET = ZoneInfo('America/New_York')
MONTHS = 'FGHJKMNQUVXZ'

def fetch(url):
    with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (calendar updater)','Accept':'*/*'}), timeout=15) as r:
        raw = r.read(12_000_001)
    if len(raw)>12_000_000: raise ValueError('Source too large')
    return raw.decode('utf-8-sig')

def parse_cme(html):
    out = {}
    for table in BeautifulSoup(html,'html.parser').find_all('table'):
        year = None
        for row in table.find_all('tr'):
            cells = [' '.join(c.stripped_strings).strip() for c in row.find_all(['td','th'],recursive=False)]
            if cells and re.fullmatch(r'20\d{2}', cells[0]):
                year=int(cells.pop(0))
            if not year or len(cells)<3 or cells[0] not in {'3','6','9','12'}: continue
            m=int(cells[0]); dates=[]
            for value in cells[1:3]:
                match=re.fullmatch(r'(\d{1,2})/(\d{1,2})(?:/\d{2,4})?',value)
                if not match: break
                dates.append(date(year,*map(int,match.groups())))
            if len(dates)==2 and dates[0].month==m and dates[1].month==m and dates[1]<dates[0]:
                out[f'{year}-{m:02}']={'expiration':dates[0].isoformat(),'roll':dates[1].isoformat()}
    if len(out)<4: raise ValueError('CME table not recognized or incomplete')
    return out

# Only VX (monthly), not VX47/VX48 etc. VXM shares the monthly settlement date.
VX_RE = re.compile(r'(?<![A-Z0-9])VX\s*(?:/|\s+)\s*([FGHJKMNQUVXZ])\s*(\d{1,2})(?!\d)',re.I)
DATE_RE = re.compile(r'\b(20\d{2}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/20\d{2})\b')

def parse_vx_rows(rows):
    out={}
    for row in rows:
        line=' '.join(str(c).strip() for c in row)
        match=VX_RE.search(line)
        if not match: continue
        code, digit=match.groups(); month=MONTHS.index(code.upper())+1
        for d in DATE_RE.findall(line):
            try: expiry=date.fromisoformat(d) if '-' in d else datetime.strptime(d,'%m/%d/%Y').date()
            except ValueError: continue
            if expiry.month!=month or not str(expiry.year).endswith(digit): continue
            if expiry.weekday() not in (0,1,2,3): continue
            key=f'{expiry.year}-{month:02}'
            if key in out and out[key]!=expiry.isoformat(): raise ValueError('Conflicting VX dates in source: '+key)
            out[key]=expiry.isoformat(); break
    return out

def parse_vx_html(html):
    soup=BeautifulSoup(html,'html.parser')
    return parse_vx_rows([[' '.join(row.stripped_strings)] for row in soup.find_all('tr')])

def current_vx():
    # Cboe daily CSV link is exposed by its official settlement page.
    today=datetime.now(ET).date()
    for offset in range(10):
        day=today-timedelta(days=offset)
        if day.weekday()>4: continue
        try:
            data=parse_vx_rows(csv.reader(io.StringIO(fetch(CSV+day.isoformat()))))
            if sum(date.fromisoformat(d)>=today for d in data.values())>=4: return data
        except Exception as exc: print(f'CSV {day}: {exc}')
        if offset>=4: break
    data=parse_vx_html(fetch(CBOE))
    if sum(date.fromisoformat(d)>=today for d in data.values())<4:
        raise ValueError('Cboe VX data incomplete; refusing to replace calendar')
    return data

def next_month(y,m,step):
    n=y*12+m-1+step
    return n//12,n%12+1

def suffix(y,m): return MONTHS[m-1]+str(y)[-2:]

def previous_weekday(d):
    d-=timedelta(days=1)
    while d.weekday()>4: d-=timedelta(days=1)
    return d

def esc(s): return s.replace('\\','\\\\').replace('\n','\\n').replace(';','\\;').replace(',','\\,')

def fold(s):
    lines=[]; part=''
    for c in s:
        if len((part+c).encode())>75: lines.append(part); part=' '+c
        else: part+=c
    return '\r\n'.join(lines+[part])

def build(data):
    events=[]
    stamp=data['stamp']
    def event(uid, day, title, detail, url, timed=False):
        if timed:
            start=datetime.combine(day,datetime.strptime('09:00','%H:%M').time(),ET).astimezone(timezone.utc)
            end=start+timedelta(minutes=5)
            dt=['DTSTART:'+start.strftime('%Y%m%dT%H%M%SZ'),'DTEND:'+end.strftime('%Y%m%dT%H%M%SZ')]
        else: dt=['DTSTART;VALUE=DATE:'+day.strftime('%Y%m%d'),'DTEND;VALUE=DATE:'+(day+timedelta(days=1)).strftime('%Y%m%d')]
        events.append((day,title,['BEGIN:VEVENT','UID:'+uid+'@futures-roll','DTSTAMP:'+stamp,*dt,'SUMMARY:'+esc(title),'DESCRIPTION:'+esc(detail),'URL:'+url,'TRANSP:TRANSPARENT','END:VEVENT']))
    for key,v in data['cme'].items():
        y,m=map(int,key.split('-')); a=suffix(y,m); b=suffix(*next_month(y,m,3))
        pairs=' / '.join(f'{p}{a} -> {p}{b}' for p in ('ES','NQ','YM','RTY','MES','MNQ','MYM','M2K'))
        event('cme-roll-'+key,date.fromisoformat(v['roll']),f'Futures Roll: ES/NQ/YM/RTY {a} -> {b}',pairs+'\nCME customary roll date, not a mandatory position rollover. Check relative volume and broker symbols.',CME)
        event('cme-exp-'+key,date.fromisoformat(v['expiration']),f'Futures Expiration: ES/NQ/YM/RTY {a}',f'Quarterly expiration for {a}. Check product-specific last trading time and settlement rules.',CME)
    for key,value in data['vx'].items():
        y,m=map(int,key.split('-')); a=suffix(y,m); b=suffix(*next_month(y,m,1)); d=date.fromisoformat(value)
        event('vx-roll-'+key,previous_weekday(d),f'VIX Roll Reminder: VX{a} -> VX{b}',f'VX and VXM monthly contracts. Custom reminder on the preceding weekday, not an exchange-mandated roll date. Check holiday sessions, liquidity and broker-specific symbols. Official expiry: {d}.',CBOE)
        event('vx-exp-'+key,d,f'VIX Final Settlement: VX{a} / VXM{a}', '09:00 ET: last trading cutoff for expiring VX futures. Final settlement is calculated through the SPX opening auction (VRO/SOQ), not at the cutoff. Five-minute calendar block is only a display placeholder.',SPEC,True)
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Futures Roll Calendar//EN','CALSCALE:GREGORIAN','X-WR-CALNAME:Futures Roll','X-WR-TIMEZONE:America/New_York','X-WR-CALDESC:CME index futures roll and Cboe monthly VX settlement; verify official exchange schedules.']
    for _,_,ls in sorted(events): lines.extend(ls)
    lines.append('END:VCALENDAR')
    return ('\r\n'.join(map(fold,lines))+'\r\n').encode()

def main():
    p=ROOT/'dates.json'; data=json.loads(p.read_text())
    if '--seed' not in sys.argv:
        cme=parse_cme(fetch(CME)); vx=current_vx(); today=datetime.now(ET).date()
        if not any(date.fromisoformat(x['roll'])>=today for x in cme.values()): raise ValueError('No future CME rolls in source')
        updated_cme={**data['cme'],**cme}; updated_vx={**data['vx'],**vx}
        if updated_cme!=data['cme'] or updated_vx!=data['vx']:
            data.update(cme=updated_cme,vx=updated_vx,stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    ics=build(data)
    (ROOT/'futures-roll.ics').write_bytes(ics)
    p.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    print(f"CME quarters: {len(data['cme'])}; VX months: {len(data['vx'])}; events: {ics.count(b'BEGIN:VEVENT')}")

if __name__=='__main__': main()
