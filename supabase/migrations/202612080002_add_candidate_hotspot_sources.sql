-- Candidate sources are recorded for auditability only. They are deliberately
-- not approved or scheduled until their public-page ranking data is verified.
insert into public.data_source (source_key, display_name, access_status, public_entry_url, notes)
values
  (
    'haoyoukuaibao_cn',
    '好游快爆',
    'candidate',
    'https://www.3839.com/top/hot.html',
    '热门榜入口可公开打开；2026-12-08 服务端 HTML 返回“暂时没有排行榜数据”，尚未验证可稳定、无需隐藏接口的榜单条目采集。'
  ),
  (
    'google_play_phone',
    'Google Play 手机热门排行榜',
    'candidate',
    'https://play.google.com/store/games?device=phone',
    '公开页可见热门免费、创收最高、热门付费三类榜单标题；2026-12-08 的公开 HTML 未含这三榜的可解析条目与分页，尚未启用采集。'
  )
on conflict (source_key) do update
  set display_name = excluded.display_name,
      access_status = excluded.access_status,
      public_entry_url = excluded.public_entry_url,
      notes = excluded.notes,
      updated_at = now();
