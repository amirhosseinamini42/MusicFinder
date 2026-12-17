-- MusicFinder Updates + per-user read state + maintenance switch.
-- Additive only. Review and apply manually in the Supabase SQL editor.

create table if not exists public.mf_updates (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  title_en text not null check (char_length(title_en) between 1 and 180),
  title_fa text not null check (char_length(title_fa) between 1 and 180),
  summary_en text not null default '' check (char_length(summary_en) <= 360),
  summary_fa text not null default '' check (char_length(summary_fa) <= 360),
  body_en text not null default '' check (char_length(body_en) <= 12000),
  body_fa text not null default '' check (char_length(body_fa) <= 12000),
  kind text not null default 'announcement' check (kind in ('feature','improvement','fix','announcement','maintenance')),
  status text not null default 'draft' check (status in ('draft','published','archived')),
  version text not null default '' check (char_length(version) <= 40),
  pinned boolean not null default false,
  publish_at timestamptz,
  created_by text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  published_at timestamptz
);
create index if not exists mf_updates_public_order on public.mf_updates (status, pinned desc, published_at desc);
create index if not exists mf_updates_schedule on public.mf_updates (publish_at) where status = 'published';

create table if not exists public.mf_update_reads (
  -- Text also supports verified legacy Google subjects during the auth migration.
  user_id text not null check (char_length(user_id) between 1 and 255),
  update_id uuid not null references public.mf_updates(id) on delete cascade,
  read_at timestamptz not null default now(),
  primary key (user_id, update_id)
);
create index if not exists mf_update_reads_update on public.mf_update_reads (update_id);

create table if not exists public.mf_site_status (
  singleton boolean primary key default true check (singleton),
  maintenance_enabled boolean not null default false,
  message_en text not null default 'MusicFinder is getting an update. We’ll be back shortly.' check (char_length(message_en) <= 500),
  message_fa text not null default 'MusicFinder در حال به‌روزرسانی است. به‌زودی برمی‌گردیم.' check (char_length(message_fa) <= 500),
  estimated_end_at timestamptz,
  updated_by text,
  updated_at timestamptz not null default now()
);
insert into public.mf_site_status (singleton) values (true) on conflict (singleton) do nothing;

alter table public.mf_updates enable row level security;
alter table public.mf_update_reads enable row level security;
alter table public.mf_site_status enable row level security;
-- No anon/authenticated policies: the API accesses these tables with the server-only service role.
