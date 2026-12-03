# Supabase 接入清单

## 已准备的仓库内容

- 首次数据库迁移：`supabase/migrations/202612030001_initial_schema.sql`
- 本地变量模板：`.env.example`
- 默认安全姿态：所有业务表开启 RLS，且没有匿名或登录用户的访问策略。

## 你需要在 Supabase 完成的操作

1. 打开刚创建的 `mobile-hotspot` 项目，等待状态变为可用。
2. 进入 **SQL Editor**，新建查询，将迁移文件的全部内容粘贴并运行一次。
3. 在 **Table Editor** 确认已出现 `data_source`、`ingest_run`、`game`、`game_release`、`source_game`、`source_evidence`、`ranking_snapshot`、`competitor_resource`、`rating_assessment` 九张表，且 `data_source` 有四条来源记录。
4. 不要在聊天中发送数据库密码、Connection string、service role key 或任何 API key。

## 后续密钥配置

后续由你分别在部署平台保存，不提交到 Git：

| 使用位置 | 建议保存的 Secret | 用途 |
|---|---|---|
| 本地开发 | `.env` | `DATABASE_URL` |
| GitHub Actions | Repository secrets | `DATABASE_URL` |
| Streamlit Community Cloud | App secrets | `DATABASE_URL`；如使用 API 再加 `SUPABASE_URL` 与 service role key |

仅允许后端任务使用 `DATABASE_URL` 或 service role key。浏览器端及 Streamlit 的公开组件不得展示密钥；在还没有经过审查的读取策略前，不直接使用 anon key 访问业务表。
