"""Read-only Streamlit dashboard for evidence-backed mobile game signals."""

from __future__ import annotations

import os

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv


st.set_page_config(page_title="移动游戏热点发现", page_icon="🎮", layout="wide")


def database_url() -> str | None:
    """Read a server-side secret without rendering it into the app."""
    try:
        value = st.secrets.get("DATABASE_URL")
    except FileNotFoundError:
        value = None
    if value:
        return str(value)
    load_dotenv()
    return os.environ.get("DATABASE_URL")


@st.cache_data(ttl=60, show_spinner=False)
def query(sql: str) -> list[dict[str, object]]:
    url = database_url()
    if not url:
        raise RuntimeError("数据库连接尚未配置")
    separator = "&" if "?" in url else "?"
    connection_url = url if "sslmode=" in url else f"{url}{separator}sslmode=require"
    with psycopg.connect(connection_url, row_factory=psycopg.rows.dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            return list(cursor.fetchall())


def frame(sql: str) -> pd.DataFrame:
    return pd.DataFrame(query(sql))


SUMMARY_SQL = """
select
  (select count(*) from public.source_game) as source_games,
  (select count(*) from public.ranking_snapshot) as ranking_snapshots,
  (select count(*) from public.ingest_run) as ingest_runs,
  (select max(finished_at) from public.ingest_run where status = 'completed') as last_success_at
"""

LATEST_RANKINGS_SQL = """
select distinct on (rs.source_game_id, rs.list_key)
  ds.display_name as 来源,
  sg.title_raw as 游戏名称,
  rs.list_name_raw as 榜单,
  rs.rank_position as 当前排名,
  rs.metric_value_raw as 页面热度原文,
  rs.observed_at as 采集时间,
  sg.detail_url as 原始链接
from public.ranking_snapshot rs
join public.source_game sg on sg.id = rs.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
order by rs.source_game_id, rs.list_key, rs.observed_at desc, rs.created_at desc
"""

SNAPSHOT_HISTORY_SQL = """
select
  ds.display_name as 来源,
  sg.title_raw as 游戏名称,
  rs.list_name_raw as 榜单,
  rs.rank_position as 排名,
  rs.metric_value_raw as 页面热度原文,
  rs.observed_at as 采集时间,
  rs.source_url as 原始链接
from public.ranking_snapshot rs
join public.source_game sg on sg.id = rs.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
order by rs.observed_at desc, rs.created_at desc
limit 200
"""

INGEST_RUNS_SQL = """
select
  ds.display_name as 来源,
  ir.status as 状态,
  ir.trigger_kind as 触发方式,
  ir.item_count as 条目数,
  ir.started_at as 开始时间,
  ir.finished_at as 完成时间,
  ir.error_summary as 错误摘要
from public.ingest_run ir
join public.data_source ds on ds.source_key = ir.source_key
order by ir.started_at desc
limit 50
"""

SOURCES_SQL = """
select display_name as 来源, access_status as 采集状态, public_entry_url as 公开入口, notes as 说明, updated_at as 更新时间
from public.data_source
order by display_name
"""


def show_error() -> None:
    st.error("无法读取数据。请确认 Streamlit Secrets 中已安全配置 DATABASE_URL，且 Supabase 项目可连接。")


st.title("🎮 移动游戏热点发现与选品分析平台")
st.caption("第一版仅展示已采集的真实来源数据；TapTap 平台内热度不等同于整个手游市场热度。")

try:
    summary = query(SUMMARY_SQL)[0]
except (psycopg.Error, RuntimeError):
    show_error()
    st.stop()

columns = st.columns(4)
columns[0].metric("来源游戏", summary["source_games"])
columns[1].metric("榜单快照", summary["ranking_snapshots"])
columns[2].metric("采集批次", summary["ingest_runs"])
columns[3].metric("最近成功采集", str(summary["last_success_at"] or "暂无"))

if st.button("刷新数据", type="secondary"):
    query.clear()
    st.rerun()

overview, rankings, runs, sources = st.tabs(["最新榜单", "榜单快照", "采集记录", "数据源状态"])

with overview:
    st.subheader("最新榜单快照")
    st.dataframe(frame(LATEST_RANKINGS_SQL), use_container_width=True, hide_index=True)
    st.info("排名变化将在同一游戏、同一榜单的两次快照相隔至少 12 小时后显示。")

with rankings:
    st.subheader("榜单快照历史")
    st.dataframe(frame(SNAPSHOT_HISTORY_SQL), use_container_width=True, hide_index=True)

with runs:
    st.subheader("最近采集批次")
    st.dataframe(frame(INGEST_RUNS_SQL), use_container_width=True, hide_index=True)

with sources:
    st.subheader("数据源访问状态")
    st.dataframe(frame(SOURCES_SQL), use_container_width=True, hide_index=True)
    st.warning("restricted 表示公开页面小样本已验证但自动化权限尚待确认；blocked 来源不会被工作流采集。")
