# Futures Roll Calendar

## 内容
- CME ES/NQ/YM/RTY 及 Micro：官方惯例换月日、季度到期日（全天事件）。
- Cboe VX/VXM：月度到期日（09:00 ET 为 VX 停止交易时间，不是 SOQ 计算时间）；前一个工作日（仅排除周末）的自定义换月提醒。没有每周 VX 合约，也不计算 VIX 指数换月。
- 换月提醒不是官方交易指令。遇节日请核对 CFE 交易时间，实际换月须核对流动性和券商合约符号。日历不连接券商，也不下单。

## 安装
1. 创建公开仓库 `futures-roll`，上传本目录 6 个普通文件（README、脚本、依赖、测试、dates.json、futures-roll.ics）。
2. 单独创建 `.github/workflows/update-calendar.yml` 并粘贴工作流。Actions → Update Futures Roll → Run workflow。
3. 订阅 `https://raw.githubusercontent.com/你的用户名/futures-roll/main/futures-roll.ics`。初始文件已经生成，可直接使用。
4. 每天 UTC 06:43 检查官方数据。Google Calendar 刷新有延迟。

## 数据
初始 CME 2026–2028、VX 2026-09 至 2027-07 来自官方表格（2026-11-15 核对）。后续脚本每日抓取 CME 官方 HTML 和 Cboe 官方 CSV（或 HTML 表格）；保留已公布月份，不猜测尚未公布的到期日期。任一源失败或解析不完整时，不发布新日历。首次运行需要检查真实网络和解析结果。Cboe CSV 样式在本地只以模拟行测试，未进行真实 HTTP 测试。若官方更改格式，需更新解析器。已发布历史日期保留，若官方删除某条而非改期，需人工核对。

- CME: https://www.cmegroup.com/trading/equity-index/rolldates.html
- Cboe: https://www.cboe.com/markets/us/futures/market-statistics/settlement/futures/daily
- VX specifications: https://www.cboe.com/tradable_products/vix/vix_futures/specifications
