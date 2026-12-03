# 移动游戏热点发现与选品分析平台

当前仓库只包含**阶段 1：真实数据源可行性验证**。在四个数据源的字段、稳定性和合规边界被实测确认前，不建设完整的 Streamlit 页面，也不使用模拟数据填充结果。

## 快速开始

```powershell
py -m pip install -r requirements.txt
py scripts/probe_sources.py
```

脚本仅请求公开页面、记录响应状态及页面指纹；不会登录、绕过验证码/访问控制或下载任何游戏、脚本与安装包。输出保存在 `artifacts/source-probes/`（已被 Git 忽略）。

公开请求使用可追溯的联系标识；数据库连接串、API 密钥等敏感值只通过 `.env` 或部署平台 Secret 提供，绝不提交到仓库。

详细的页面范围、字段矩阵、标准化方案、架构与后续任务拆分见 [阶段一可行性报告](docs/phase-1-feasibility.md)。

2026-12-03 的小样本实测结果及字段可用性见 [来源证据报告](docs/source-evidence.md)。

数据库迁移和不含密钥的 Supabase 接入步骤见 [Supabase 接入清单](docs/supabase-setup.md)。

当 `DATABASE_URL` 已作为本地环境变量设置后，可将一个已完成的本地证据文件写入数据库：

```powershell
$env:PYTHONPATH = 'src'
py scripts/persist_evidence.py artifacts/source-evidence/<sample>.json --source taptap_cn
```

连接串只能存在于本地 `.env`、GitHub Secret 或 Streamlit Secret，不能放在命令行、聊天或 Git 中。
