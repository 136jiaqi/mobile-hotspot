"""Read-only Streamlit dashboard for evidence-backed mobile game signals."""

from __future__ import annotations

import os
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent / "src"))

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv
from mobile_hotspot.presentation import display_game_name, format_beijing, format_global_date, prioritized_game_types, stage_and_time


st.set_page_config(page_title="XMODhub移动热点辅助工具", page_icon="🎮", layout="wide")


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
with latest_run as (
  select id
  from public.ingest_run
  where source_key = 'taptap_cn' and status = 'completed'
  order by finished_at desc, started_at desc
  limit 1
), latest as (
  select rs.source_game_id, rs.list_key, rs.rank_position, rs.score_raw, rs.platform_raw,
    rs.description_raw, rs.download_action_raw, rs.is_test, rs.is_new, rs.metric_value_raw,
    rs.observed_at, rs.ingest_run_id
  from public.ranking_snapshot rs
  join latest_run on latest_run.id = rs.ingest_run_id
  where rs.list_key = '热门榜'
)
select
  ds.display_name as 来源,
  evidence.extracted_raw ->> 'name_raw' as 解析名称,
  sg.title_raw as 标题原文,
  latest.rank_position as 排名,
  latest.score_raw as 评分,
  latest.platform_raw as 端,
  latest.description_raw as 说明,
  latest.download_action_raw as _下载按钮文案,
  latest.is_test as _测试版,
  evidence.extracted_raw -> 'fields_raw' ->> 'launch_date_raw' as _详情页上线日期,
  evidence.extracted_raw -> 'fields_raw' ->> 'updated_at_raw' as _详情页最近更新日期,
  evidence.extracted_raw -> 'fields_raw' ->> 'game_types_raw' as _类型标签,
  evidence.extracted_raw -> 'fields_raw' ->> 'region_raw' as _区服地区,
  evidence.extracted_raw -> 'fields_raw' ->> 'follower_count_raw' as _追随者数,
  latest.metric_value_raw as 数据,
  latest.observed_at as 采集时间,
  previous.rank_position - latest.rank_position as 名次变化,
  case
    when previous.rank_position is null then '暂无历史'
    when previous.rank_position > latest.rank_position then '上升'
    when previous.rank_position < latest.rank_position then '下降'
    else '持平'
  end as 趋势,
  sg.detail_url as 原始链接
from latest
join public.source_game sg on sg.id = latest.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
left join lateral (
  select se.extracted_raw
  from public.source_evidence se
  where se.ingest_run_id = latest.ingest_run_id and se.source_game_id = latest.source_game_id
  order by se.fetched_at desc
  limit 1
) evidence on true
left join lateral (
  select rs.rank_position
  from public.ranking_snapshot rs
  where rs.source_game_id = latest.source_game_id
    and rs.list_key = latest.list_key
    and rs.observed_at <= latest.observed_at - interval '12 hours'
  order by rs.observed_at desc, rs.created_at desc
  limit 1
) previous on true
order by latest.rank_position asc
"""

RANKING_CHANGES_SQL = """
with latest_run as (
  select id
  from public.ingest_run
  where source_key = 'taptap_cn' and status = 'completed'
  order by finished_at desc, started_at desc
  limit 1
), latest as (
  select rs.id, rs.source_game_id, rs.list_key, rs.list_name_raw, rs.rank_position, rs.observed_at, rs.ingest_run_id
  from public.ranking_snapshot rs
  join latest_run on latest_run.id = rs.ingest_run_id
  where rs.list_key = '热门榜'
)
select
  ds.display_name as 来源,
  evidence.extracted_raw ->> 'name_raw' as 解析名称,
  sg.title_raw as 标题原文,
  latest.list_name_raw as 榜单,
  previous.rank_position as 前次排名,
  latest.rank_position as 当前排名,
  previous.rank_position - latest.rank_position as 名次变化,
  case
    when previous.rank_position > latest.rank_position then '上升'
    when previous.rank_position < latest.rank_position then '下降'
    else '持平'
  end as 趋势,
  round(extract(epoch from (latest.observed_at - previous.observed_at)) / 3600, 1) as 对比间隔小时,
  latest.observed_at as 当前采集时间
from latest
join lateral (
  select rs.rank_position, rs.observed_at
  from public.ranking_snapshot rs
  where rs.source_game_id = latest.source_game_id
    and rs.list_key = latest.list_key
    and rs.observed_at <= latest.observed_at - interval '12 hours'
  order by rs.observed_at desc, rs.created_at desc
  limit 1
) previous on true
join public.source_game sg on sg.id = latest.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
left join lateral (
  select se.extracted_raw
  from public.source_evidence se
  where se.ingest_run_id = latest.ingest_run_id and se.source_game_id = latest.source_game_id
  order by se.fetched_at desc
  limit 1
) evidence on true
order by 名次变化 desc, latest.observed_at desc, 当前排名 asc
"""

OVERSEAS_RANKINGS_SQL = (
    LATEST_RANKINGS_SQL
    .replace("source_key = 'taptap_cn'", "source_key = 'taptap_global'")
    .replace("list_key = '热门榜'", "list_key = 'Top Charts'")
)

SNAPSHOT_HISTORY_SQL = """
select
  ds.display_name as 来源,
  evidence.extracted_raw ->> 'name_raw' as 解析名称,
  sg.title_raw as 标题原文,
  rs.list_name_raw as 榜单,
  rs.rank_position as 排名,
  rs.is_new as 新上榜,
  rs.score_raw as 游戏评分,
  rs.platform_raw as 端,
  rs.description_raw as 说明,
  rs.download_action_raw as 下载按钮文案,
  rs.is_test as 测试版,
  rs.metric_value_raw as 页面热度原文,
  rs.observed_at as 采集时间,
  rs.source_url as 原始链接
from public.ranking_snapshot rs
join public.source_game sg on sg.id = rs.source_game_id
join public.data_source ds on ds.source_key = sg.source_key
left join lateral (
  select se.extracted_raw
  from public.source_evidence se
  where se.ingest_run_id = rs.ingest_run_id and se.source_game_id = rs.source_game_id
  order by se.fetched_at desc
  limit 1
) evidence on true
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


def display_frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    data = pd.DataFrame(rows)
    if data.empty:
        return data
    if "解析名称" in data:
        data["游戏名称"] = [display_game_name(name, title) for name, title in zip(data["解析名称"], data["标题原文"])]
        data = data.drop(columns=["解析名称", "标题原文"])
    for column in ("采集时间", "开始时间", "完成时间", "更新时间"):
        if column in data:
            data[column] = [format_beijing(value) for value in data[column]]
    if "当前采集时间" in data:
        data["当前采集时间"] = [format_beijing(value) for value in data["当前采集时间"]]
    if "对比间隔小时" in data:
        data["对比间隔"] = [f"{float(value):g} 小时" for value in data["对比间隔小时"]]
        data = data.drop(columns=["对比间隔小时"])
    return data


def safe_link(url: object) -> str:
    value = str(url or "")
    return value if urlparse(value).scheme in {"http", "https"} else ""


def display_bool(value: object, true_text: str) -> str:
    return true_text if str(value).lower() in {"true", "1"} else "—"


def display_text(value: object, fallback: str = "暂无") -> str:
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return fallback
    return str(value)


def trend_cell(row: pd.Series) -> str:
    """Render a trend only when an evidence-qualified comparison exists."""
    trend = str(row.get("趋势") or "暂无历史")
    change = row.get("名次变化")
    if trend == "上升" and change is not None:
        return f"<span class='trend-up'>↑{int(change)}</span>"
    if trend == "下降" and change is not None:
        return f"<span class='trend-down'>↓{abs(int(change))}</span>"
    if trend == "持平":
        return "<span class='trend-stable'>-</span>"
    return "<span class='trend-unknown'>NEW!</span>"


def game_types_cell(value: object) -> str:
    tags = prioritized_game_types(value)
    if not tags:
        return "—"
    visible = " ".join(f"<span class='type-tag'>{escape(tag)}</span>" for tag in tags[:3])
    overflow = " <span class='type-more'>...</span>" if len(tags) > 3 else ""
    return f"<span title='{escape('、'.join(tags), quote=True)}'>{visible}{overflow}</span>"


def render_latest_rankings(rows: list[dict[str, object]], metric_help: str, overseas: bool = False) -> None:
    data = display_frame(rows)
    if data.empty:
        st.info("暂无真实榜单快照。")
        return
    if overseas:
        for column in ("_详情页上线日期", "_详情页最近更新日期"):
            data[column] = [format_global_date(value) for value in data[column]]
    data[["阶段", "上线时间"]] = data.apply(
        lambda row: stage_and_time(
            row["说明"],
            row["_下载按钮文案"],
            row["_测试版"],
            row["_详情页上线日期"],
            row["_详情页最近更新日期"],
        ),
        axis=1,
        result_type="expand",
    )
    body = "".join(
        "<tr>"
        f"<td>{escape(str(row['来源']))}</td>"
        f"<td>{escape(str(row['游戏名称']))}</td>"
        + (f"<td>{escape(display_text(row['_区服地区'], '—'))}</td>" if overseas else "")
        +
        f"<td class='center'>{escape(str(row['排名']))}</td>"
        f"<td>{trend_cell(row)}</td>"
        f"<td class='center'>{escape(display_text(row['评分']))}</td>"
        f"<td>{escape(display_text(row['端'], '移动'))}</td>"
        f"<td>{game_types_cell(row['_类型标签'])}</td>"
        f"<td>{escape(str(row['阶段']))}</td>"
        f"<td>{escape(str(row['上线时间']))}</td>"
        f"<td>{escape(display_text(row['说明']))}</td>"
        f"<td class='center'>{escape(display_text(row['数据']))}</td>"
        + (f"<td class='center'>{escape(display_text(row['_追随者数'], '—'))}</td>" if overseas else "")
        +
        f"<td>{escape(str(row['采集时间']))}</td>"
        f"<td><a href='{escape(safe_link(row['原始链接']), quote=True)}' target='_blank' rel='noopener noreferrer'>查看来源</a></td>"
        "</tr>"
        for _, row in data.iterrows()
    )
    st.markdown(
        """<style>
        .hotspot-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; white-space: nowrap; }
        .hotspot-table th, .hotspot-table td { border: 1px solid #31363a; padding: 0.36rem 0.42rem; text-align: center; vertical-align: middle; }
        .hotspot-table th { background: #1b2226; color: #d9e2dd; }
        .hotspot-table .center { text-align: center; }
        .hotspot-table a { color: #57c7ff; }
        .hotspot-table .trend-up { color: #ff6b6b; font-weight: 700; }
        .hotspot-table .trend-down { color: #52d08b; font-weight: 700; }
        .hotspot-table .trend-stable, .hotspot-table .trend-unknown { color: #a8b2ad; }
        .hotspot-table .type-tag { display: inline-block; margin: 0.05rem; padding: 0.06rem 0.26rem; border: 1px solid #4e5b55; border-radius: 0.25rem; color: #d7e6df; }
        .hotspot-table .type-more { color: #d7e6df; font-weight: 700; letter-spacing: 0.08rem; }
        .hotspot-table .field-help { display: inline-flex; align-items: center; justify-content: center; width: 1.05rem; height: 1.05rem; margin-left: 0.2rem; border: 1px solid #8d9893; border-radius: 50%; color: #c5d1cc; cursor: help; font-size: 0.72rem; }
        </style>""",
        unsafe_allow_html=True,
    )
    metric_label = "下载数" if overseas else "数据"
    headers = (
        "<th>来源</th><th>游戏名</th>"
        + ("<th>区服/地区</th>" if overseas else "")
        + "<th>排名</th><th>趋势</th><th>评分</th><th>端</th><th>类型</th>"
        + "<th>阶段</th><th>上线时间</th><th>说明</th>"
        + f"<th>{metric_label} <span class='field-help' title='{escape(metric_help, quote=True)}' aria-label='{metric_label}字段说明'>?</span></th>"
        + ("<th>Follows</th>" if overseas else "")
        + "<th>采集时间（北京时间）</th><th>原链接</th>"
    )
    st.markdown(
        f"<table class='hotspot-table'><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>",
        unsafe_allow_html=True,
    )


st.title("XMODhub移动热点辅助工具")
st.caption("该工具输出内容仅做参考，请结合业务实际情况进行决策。")

if st.button("刷新数据", type="secondary"):
    query.clear()
    st.rerun()

domestic, overseas = st.tabs(["国内热点", "海外热点"])

with domestic:
    st.subheader("国内热点")
    render_latest_rankings(query(LATEST_RANKINGS_SQL), "TapTap国内该字段数据为：下载")
    st.info("排名变化将在同一游戏、同一榜单的两次快照相隔至少 12 小时后显示。")

with overseas:
    st.subheader("海外热点")
    render_latest_rankings(
        query(OVERSEAS_RANKINGS_SQL),
        "TapTap 国际游戏详情页 About the Game 中展示的 Downloads。",
        overseas=True,
    )

st.divider()
if "show_data_details" not in st.session_state:
    st.session_state.show_data_details = False
detail_help = "收起数据与采集明细" if st.session_state.show_data_details else "展开数据与采集明细"
if st.button("👁", type="secondary", help=detail_help, key="toggle_data_details"):
    st.session_state.show_data_details = not st.session_state.show_data_details
    st.rerun()

if st.session_state.show_data_details:
    st.caption("数据与采集明细")
    changes, rankings, runs, sources = st.tabs(["排名变化", "榜单快照", "采集记录", "数据源状态"])

    with changes:
        st.subheader("排名变化分析")
        change_rows = query(RANKING_CHANGES_SQL)
        if change_rows:
            st.caption("仅对同一游戏、同一热门榜且相隔至少 12 小时的两次真实快照进行比较；更小的排名数字代表上升。")
            st.dataframe(display_frame(change_rows), use_container_width=True, hide_index=True)
        else:
            st.info("尚无满足“相隔至少 12 小时”的可比快照；下一次定时采集完成后将自动显示。")

    with rankings:
        st.subheader("榜单快照历史")
        st.dataframe(display_frame(query(SNAPSHOT_HISTORY_SQL)), use_container_width=True, hide_index=True)

    with runs:
        st.subheader("最近采集批次")
        st.dataframe(display_frame(query(INGEST_RUNS_SQL)), use_container_width=True, hide_index=True)

    with sources:
        st.subheader("数据源访问状态")
        st.dataframe(display_frame(query(SOURCES_SQL)), use_container_width=True, hide_index=True)
        st.warning("restricted 表示公开页面小样本已验证但自动化权限尚待确认；blocked 来源不会被工作流采集。")
