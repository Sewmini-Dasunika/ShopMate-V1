begin;
alter table public.products add column if not exists brand text not null default '';
alter table public.products add column if not exists product_type text not null default '';
alter table public.products add column if not exists package_size text not null default '';
alter table public.products add column if not exists package_unit text not null default '';
alter table public.products add column if not exists measure_kind text not null default '';
commit;
