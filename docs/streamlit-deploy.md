# Streamlit 只读数据看板部署

当前入口文件为仓库根目录的 `app.py`。它只执行 SELECT 查询，不提供浏览器端写入、数据库密码展示或数据源配置修改功能。

## 本地预览

已有本地 `.env` 时，在项目根目录运行：

```powershell
py -m pip install -r requirements.txt
streamlit run app.py
```

## 部署到 Streamlit Community Cloud

1. 登录 [Streamlit Community Cloud](https://share.streamlit.io/)，选择 **Create app**。
2. 选择仓库 `136jiaqi/mobile-hotspot`、分支 `main`、入口文件 `app.py`。
3. 打开 **Advanced settings → Secrets**，仅粘贴以下 TOML；其中值替换为本地 `.env` 中 `DATABASE_URL=` 后面的完整 URI：

```toml
DATABASE_URL = "替换为完整数据库连接串"
```

4. 不要提交 `.streamlit/secrets.toml` 或将连接串发到聊天、Issue、日志或 Git。
5. 创建应用后，检查“最新榜单”“采集记录”“数据源状态”三个页面只显示数据库真实数据。

Streamlit Community Cloud 的 Secrets 需要在部署时通过 Advanced settings 保存，而不是提交到仓库；详情见 [官方 Secrets 文档](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)。
