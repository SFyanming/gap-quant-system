# 跳空缺口量化系统（gap-quant-system）

基于多源行情数据的 A 股跳空缺口量化分析 Web 系统。输入股票代码，自动识别跳空缺口、判定缺口类型（突破 / 衰竭 / 中继）、评估缺口质量（A/B/C/D 四级），并生成带推理链与可视化图表的 HTML 分析报告。

线上演示：<https://gap.yanming.site>

> ⚠️ 本项目仅用于学习研究，所有分析结果由 AI 基于公开数据自动生成，不构成任何投资建议。股市有风险，投资决策请自行判断。

---

## 功能特性

- **跳空识别**：严格口径（开盘价须开在昨日最高/最低价之外），近 5 个交易日缺口扫描，未回补缺口持久化标注
- **缺口定性**：突破缺口 / 衰竭缺口 / 中继缺口，带完整判定依据链
- **十二维成色体检**：硬性条件检查 → 基础门槛检查 → 成色深度检查三段式
- **质量评分**：圆环 + 勋章可视化，综合质量评分 A/B/C/D 分级
- **无缺口闸门**：近 5 日无真实缺口时不评分、不评级，避免误导
- **多源数据降级**：腾讯财经 → 新浪财经 → 东方财富多级降级链，真实日 K 计算均线与位置
- **限时链接**：基于令牌 + 过期时间的学员限时入口（`/g/<token>`）

## 目录结构

```
.
├── app.py              # Flask 路由 + 限时令牌校验
├── gap_engine.py       # 分析主引擎（缺口识别、定性、评分校准、无缺口闸门）
├── gap_metrics.py      # 指标计算（均线、位置、历史统计、数据抓取）
├── report.py           # HTML 报告生成（SVG 可视化、CSS 样式）
├── templates/
│   └── index.html      # 查询首页
├── static/
│   └── ghs.png         # 公安备案图标
├── gap_skill/          # 核心分析 skill（数据源 / 指标 / 报告脚本）
│   ├── SKILL.md
│   ├── data_sources.md
│   └── scripts/
├── nginx_gapweb.conf        # nginx 独立端口示例配置
├── nginx_gapweb_location.conf  # nginx 域名 /gap/ 挂载示例
├── requirements.txt
├── start.sh / stop.sh  # gunicorn 启停脚本
└── UPLOAD_GUIDE.md     # 上传与更新指南
```

## 本地运行

```bash
# 1. 创建虚拟环境并安装依赖
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. 启动（默认 8010 端口）
bash start.sh
# 或手动：gunicorn -w 2 -b 0.0.0.0:8010 app:app

# 3. 访问
# 浏览器打开 http://127.0.0.1:8010/
# 分析接口：POST /analyze  query=股票代码
#           GET  /api/analyze?code=股票代码
```

## 服务器部署

1. 将本项目放到服务器目录（如 `~/gapweb/`），按上面步骤建 venv 装依赖。
2. 用 gunicorn + systemd（建议 `--user` 服务并开启 `loginctl enable-linger <用户>`，避免 SSH 断开后服务被回收）。
3. nginx 反代：参考 `nginx_gapweb.conf`（独立端口）或 `nginx_gapweb_location.conf`（域名子路径挂载）。
4. 限时学员入口：在仓库根目录放 `cohorts.json`（格式见下），无需该文件也可只用主站功能。

```json
{
  "a1b2c3d4e5f6": "2026-12-31T23:59:59"
}
```

令牌即 `https://<域名>/g/<令牌>` 的 URL 路径，值为过期时间（ISO 8601）。`cohorts.json` 已加入 `.gitignore`，不会入库。

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 查询首页 |
| POST | `/analyze` | 表单提交分析（query=代码） |
| GET | `/api/analyze?code=` | JSON 接口，返回 `report_html` |
| GET | `/healthz` | 健康检查 |
| GET | `/g/<token>` | 学员限时入口首页 |
| POST | `/g/<token>/analyze` | 学员限时分析 |

## 数据源说明

- 行情：腾讯财经（qt.gtimg.cn）实时接口，新浪财经（hq.sinajs.cn）备用
- 历史日 K：新浪财经，用于计算真实 MA / 60 日高低点 / 历史回补统计
- 新闻 / 板块：同花顺、东方财富页面抓取（带降级）
- 东方财富搜索 suggest 的公开 web token 可通过环境变量 `EASTMONEY_SEARCH_TOKEN` 覆盖
- 所有数据均为公开来源，系统内无任何私密 API Key

## 免责声明

以上内容为 AI 生成的公开数据整理，仅供参考，不构成任何投资建议。股市有风险，投资决策请自行判断，或咨询持牌证券投资咨询机构。
