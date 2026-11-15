import unittest,json
from futures_roll import *
class TestRoll(unittest.TestCase):
    def test_cme(self):
        html='<table><tr><td rowspan="4">2027</td><td>3</td><td>3/19</td><td>3/15</td><td>3/12</td></tr>'+''.join(f'<tr><td>{m}</td><td>{m}/{e}</td><td>{m}/{r}</td></tr>' for m,e,r in [(6,18,14),(9,17,13),(12,17,13)])+'</table>'
        self.assertEqual(parse_cme(html)['2027-06']['roll'],'2027-06-14')
    def test_vx(self):
        self.assertEqual(parse_vx_rows([['VX/K7','2027-05-18','21.3'],['VX47/X6','2026-11-24'],['VX','Z6','12/16/2026'],['VXM/F7','2027-01-20']]),{'2027-05':'2027-05-18','2026-12':'2026-12-16'})
    def test_seed(self):
        data=json.loads((ROOT/'dates.json').read_text()); ics=build(data)
        self.assertEqual(ics.count(b'BEGIN:VEVENT'),2*(len(data['cme'])+len(data['vx'])))
        self.assertEqual(ics.count(b'END:VEVENT'),2*(len(data['cme'])+len(data['vx'])))
        self.assertIn(b'DTSTART:20270518T130000Z',ics)
        self.assertIn(b'DTSTART:20261118T140000Z',ics)
        self.assertIn(b'DTSTART;VALUE=DATE:20261117',ics)
        self.assertTrue(all(len(line)<=75 for line in ics.split(b'\r\n')))
if __name__=='__main__': unittest.main()
