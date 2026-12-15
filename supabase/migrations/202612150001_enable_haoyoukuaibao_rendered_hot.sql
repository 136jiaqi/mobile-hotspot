-- Public browser-rendered cards were manually verified on 2026-12-15.
-- The collector reads visible DOM only and stops when a verification boundary appears.
update public.data_source
set access_status = 'approved',
    notes = '公开热门榜通过浏览器渲染后采集可见卡片字段；不登录、不调用隐藏接口，遇到验证或访问限制即停止。2026-12-15 已验证前 10 条人工采集。',
    updated_at = now()
where source_key = 'haoyoukuaibao_cn';
