-- citabilitygraph Postgres schema (idempotent and additive)
-- Uses SUPABASE_ANON_KEY + strict RLS + SECURITY INVOKER RPCs only.

create table if not exists public.citabilitygraph_audits (
  audit_id text primary key,
  workspace_id text not null default 'default',
  source_label text not null,
  source_mode text not null default 'paste' check (source_mode in ('paste', 'url', 'sample')),
  source_url text,
  original_score double precision not null check (original_score >= 0 and original_score <= 100),
  rewritten_score double precision not null check (rewritten_score >= 0 and rewritten_score <= 100),
  coverage_before double precision not null default 0,
  coverage_after double precision not null default 0,
  subscores_before jsonb not null default '{}'::jsonb,
  subscores_after jsonb not null default '{}'::jsonb,
  passages jsonb not null default '[]'::jsonb,
  passages_after jsonb not null default '[]'::jsonb,
  queries jsonb not null default '[]'::jsonb,
  citation_matrix jsonb not null default '[]'::jsonb,
  citation_matrix_after jsonb not null default '[]'::jsonb,
  json_ld_findings jsonb not null default '{}'::jsonb,
  original_markdown text not null default '',
  rewritten_markdown text not null default '',
  generated_jsonld text not null default '',
  rewrite_notes jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_citabilitygraph_audits_workspace_created
  on public.citabilitygraph_audits (workspace_id, created_at desc);

create table if not exists public.citabilitygraph_rate_limits (
  bucket_key text not null,
  window_start timestamptz not null,
  hit_count integer not null default 1 check (hit_count >= 1),
  primary key (bucket_key, window_start)
);

create index if not exists idx_citabilitygraph_rate_limits_window_start
  on public.citabilitygraph_rate_limits (window_start desc);

alter table public.citabilitygraph_audits enable row level security;
alter table public.citabilitygraph_rate_limits enable row level security;

do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_audits'
      and policyname = 'citabilitygraph_audits_select_scoped'
  ) then
    create policy citabilitygraph_audits_select_scoped
      on public.citabilitygraph_audits
      for select
      to anon, authenticated
      using (char_length(workspace_id) between 1 and 64);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_audits'
      and policyname = 'citabilitygraph_audits_insert_scoped'
  ) then
    create policy citabilitygraph_audits_insert_scoped
      on public.citabilitygraph_audits
      for insert
      to anon, authenticated
      with check (
        char_length(workspace_id) between 1 and 64
        and char_length(source_label) between 1 and 240
        and original_score >= 0 and original_score <= 100
        and rewritten_score >= 0 and rewritten_score <= 100
      );
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_audits'
      and policyname = 'citabilitygraph_audits_delete_scoped'
  ) then
    create policy citabilitygraph_audits_delete_scoped
      on public.citabilitygraph_audits
      for delete
      to anon, authenticated
      using (char_length(workspace_id) between 1 and 64);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_rate_limits'
      and policyname = 'citabilitygraph_rate_limits_select_scoped'
  ) then
    create policy citabilitygraph_rate_limits_select_scoped
      on public.citabilitygraph_rate_limits
      for select
      to anon, authenticated
      using (char_length(bucket_key) between 1 and 160);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_rate_limits'
      and policyname = 'citabilitygraph_rate_limits_insert_scoped'
  ) then
    create policy citabilitygraph_rate_limits_insert_scoped
      on public.citabilitygraph_rate_limits
      for insert
      to anon, authenticated
      with check (char_length(bucket_key) between 1 and 160);
  end if;

  if not exists (
    select 1 from pg_policies
    where schemaname = 'public'
      and tablename = 'citabilitygraph_rate_limits'
      and policyname = 'citabilitygraph_rate_limits_update_scoped'
  ) then
    create policy citabilitygraph_rate_limits_update_scoped
      on public.citabilitygraph_rate_limits
      for update
      to anon, authenticated
      using (char_length(bucket_key) between 1 and 160)
      with check (char_length(bucket_key) between 1 and 160);
  end if;
end $$;

create or replace function public.citabilitygraph_consume_rate_limit(
  p_bucket_key text,
  p_window_seconds integer default 60,
  p_max_hits integer default 30
)
returns table (allowed boolean, current_count integer, retry_after_seconds integer)
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_now timestamptz := now();
  v_epoch bigint := floor(extract(epoch from v_now))::bigint;
  v_window_len integer := greatest(1, least(p_window_seconds, 3600));
  v_window_start timestamptz := to_timestamp((v_epoch / v_window_len) * v_window_len);
  v_count integer;
  v_retry integer;
begin
  if p_bucket_key is null or char_length(p_bucket_key) = 0 or char_length(p_bucket_key) > 160 then
    return query select false, 0, v_window_len;
    return;
  end if;

  insert into public.citabilitygraph_rate_limits (bucket_key, window_start, hit_count)
  values (p_bucket_key, v_window_start, 1)
  on conflict (bucket_key, window_start)
  do update set hit_count = public.citabilitygraph_rate_limits.hit_count + 1
  returning hit_count into v_count;

  v_retry := greatest(1, v_window_len - (v_epoch % v_window_len)::integer);
  return query select (v_count <= greatest(1, p_max_hits)), v_count, v_retry;
end;
$$;

grant usage on schema public to anon, authenticated;
grant select, insert, delete on public.citabilitygraph_audits to anon, authenticated;
grant select, insert, update on public.citabilitygraph_rate_limits to anon, authenticated;
grant execute on function public.citabilitygraph_consume_rate_limit(text, integer, integer) to anon, authenticated;
