-- TapTap International Top Charts has been verified against its public HTML page.
-- Keep automated scheduling disabled until repeated GitHub-hosted runs are reviewed.
update public.data_source
set
  display_name = 'TapTap 国际',
  access_status = 'approved',
  public_entry_url = 'https://www.taptap.io/top',
  notes = 'Public Top Charts HTML and public detail pages sampled on 2026-12-08; manual collection enabled, scheduled collection remains disabled pending stability review.',
  updated_at = now()
where source_key = 'taptap_global';
