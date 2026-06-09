# 美股牛熊监控仪表盘

融合华尔街主流机构方法（BofA 熊市信号清单 / Goldman 6因子 / CNN Fear&Greed）的
"美股牛熊温度计"，用**公开免费数据**运行。后端 Python 算分 + 写 JSON，前端 React+TS+ECharts 展示。

> 设计文档见 [docs/美股牛熊监控-方案设计.md](docs/美股牛熊监控-方案设计.md)

## 它能告诉你什么
- **综合牛熊评分 0–100**（引擎B 百分位）：<40 偏牛 / 40–70 中性 / >70 高风险
- **熊市信号触发占比**（引擎A）：红黄绿信号灯（对标美银"X% 信号已触发"）
- **牛熊拐点**：历史顶/底用 ▼红 / ▲绿 标在标普走势图上；实时给"拐点临近度"+ Markov P(熊市)
- **5 维度子分** + **指标明细表** + **历史熊市回测校验**

当前实测（2026-06-08）：综合分 59（中性），信号 33%（绿灯），估值极端（CAPE 41.7=百分位100），
但信用平静、趋势向上 → 区制仍为牛市（自 2022-10-12）。回测：2000/2008/2020/2022 四次熊市顶部
全部 0 天偏差检出。

## 目录结构
```
backend/    Python：取数 → 算指标 → 双引擎评分 → 拐点 → 写 JSON
frontend/   React + TS + Vite + Tailwind + ECharts 仪表盘
docs/       方案设计文档
```

## 怎么跑（新手版）

### 1) 后端：生成数据
```bash
cd backend
# 依赖通常 conda 已自带；缺啥就 pip install -r requirements.txt
python run_daily.py            # 取数+算分，结果写到 data/snapshot/ 和 frontend/public/data/
python run_daily.py --force    # 强制重新拉取（忽略缓存）
```
跑完会在终端打印综合分、信号灯、各维度子分、指标明细、回测结果。

### 2) 前端：看仪表盘
```bash
cd frontend
npm install      # 首次
npm run dev      # 打开 http://localhost:5173
```

## 数据源（全部免费）
- **Yahoo Finance**（本网络可达）：标普500、VIX、VIX3M、SKEW、10年/3月国债收益率、HYG/IEF/LQD、TLT、RSP/SPY
- **multpl.com**：Shiller CAPE、标普 PE（估值维度）
- **FRED**（本网络偶尔被墙，自动降级跳过）：Sahm、NY Fed 衰退概率、NFCI、高收益债 OAS、SLOOS、CPI、失业率、工业产出
- 任何源取数失败 → 该指标标记缺失，综合评分**自动重新归一化**，不会崩。

## 拐点方法说明（务必知情）
- **历史拐点**：Lunde-Timmermann ±20% 阈值法（跌20%确认牛转熊，涨20%确认熊转牛）。
  → 必然**事后滞后**，用于复盘标注，不是预测。
- **实时**：2状态 Markov 区制转换给"当前熊市概率"，会在震荡市 whipsaw。
- **真正的领先预警**：综合分穿越 70 + 信号灯转红。拐点模块是辅助佐证。

## 推送告警（微信 / 邮箱 / Telegram）
默认仅在 **黄灯/红灯 或 综合分>70** 时推送；想每天收日报就设 `ALERT_ALWAYS=1`。
**国内渠道（Server酱/邮箱）不需要 VPN。**

1. 复制配置模板并填密钥：
   ```bash
   cd backend && cp .env.example .env   # 然后编辑 .env
   ```
   - **微信·Server酱**：去 https://sct.ftqq.com 微信扫码 → 复制 SendKey → 填 `SCT_SENDKEY`
   - **邮箱·QQ/163**：邮箱设置里开启 SMTP → 生成"授权码" → 填 `MAIL_USER` / `MAIL_PASS`
2. 先测一条：
   ```bash
   ALERT_ALWAYS=1 python -m app.alert --test
   ```
3. 正常运行会自动按规则推送：
   ```bash
   python run_daily.py
   ```
配合 cron 每日运行：`0 6 * * 1-5 cd /path/backend && python run_daily.py`
（你选择每次挂 VPN 跑全量 20 项；推送本身无需 VPN。）

## 🚀 部署到 GitHub 每日自动跑（推荐 · 无需 VPN）

**核心原理**：GitHub Actions 跑在美国服务器，FRED/Yahoo/multpl 原生可达、Server酱推微信走公网 HTTPS，
**全程不需要 VPN**。你之前要 VPN 只是因为家里(中国)访问 FRED 被墙。工作流文件已就绪：
[.github/workflows/daily.yml](.github/workflows/daily.yml)，每个工作日北京时间 06:00 自动跑+推微信，
并把仪表盘部署到 GitHub Pages。

**一次性设置（新手照做）：**
```bash
# 1) 在项目目录初始化 git 并提交
cd /Users/dayu/python-project/us_stock
git init && git add -A && git commit -m "init: 美股牛熊监控"

# 2) 在 github.com 新建一个仓库(public)，然后按它给的命令推上去，例如：
git remote add origin https://github.com/<你的用户名>/us_stock.git
git branch -M main && git push -u origin main
```
3. **配置微信密钥**：仓库 → Settings → Secrets and variables → Actions → New repository secret
   - Name: `SCT_SENDKEY`　Value: 你的 Server酱 SendKey
   - （`.env` 已 gitignore，不会上传；线上用这个 Secret）
4. **开启 Pages**：仓库 → Settings → Pages → Build and deployment → Source 选 **GitHub Actions**
5. **立即测试**：仓库 → Actions → "美股牛熊监控 · 每日运行" → Run workflow（不用等 06:00）
   - 跑完微信会收到推送；Pages 地址在 `https://<用户名>.github.io/us_stock/`

> 注意：仓库连续 60 天无任何提交，GitHub 会暂停定时任务——偶尔 push 一下或手动 Run 一次即可恢复。

## ⚠️ 定位
这是**风险温度计 / 体检表**，不是择时交易信号。单指标不可作为买卖依据。
专有指标（BofA Bull&Bear、Citi Panic/Euphoria）精确值付费，本项目用公开 proxy 重建同款逻辑。

## 指标全景（20 项 / 5 维度）
- **宏观/衰退**：收益率曲线 10Y-3M、Sahm、NY Fed 衰退概率、失业率趋势、ISM 代理、SLOOS
- **估值**：Shiller CAPE、Rule of 20、股权风险溢价 ERP
- **情绪/仓位**：VIX、VIX 期限结构(VIX/VIX3M)、CBOE SKEW、避险需求(股债20日差)
- **信用/流动性**：HYG/IEF、NFCI、高收益债 OAS
- **技术/广度**：标普vs200MA、125日动量、广度(RSP/SPY)、牛市末段回报规则

## 还能补强（可选，需 gated 数据源）
- **Put/Call 比**（CBOE）、**AAII 多空调查**（AAII，本网络 403）、**融资余额**（FINRA，需 VPN/镜像）
  —— 这三项情绪/仓位指标的免费源被墙或需登录，已留好接口，接上即生效（综合分自动纳入）。
