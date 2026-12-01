begin;
alter table public.shopping_items add column if not exists quantity numeric not null default 1 check (quantity > 0 and quantity <= 10000);
alter table public.shopping_items add column if not exists unit text not null default 'unit' check (unit in ('unit','kg','g','L','ml','bottle','packet'));
-- Run once after creating shopping_trips and shopping_items.
-- SECURITY INVOKER means the existing customer RLS policies apply.
create or replace function public.shopmate_trip_action(p_action text, p_items jsonb default '[]'::jsonb, p_id uuid default null)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare uid uuid := auth.uid(); tid uuid;
begin
 if uid is null then raise exception 'Authentication required'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(uid::text, 0));
 if p_action = 'delete' then
   delete from public.shopping_trips where id=p_id and user_id=uid and status='completed';
   return jsonb_build_object('ok',true);
 end if;
 if p_action not in ('save','complete') then raise exception 'Invalid action'; end if;
 if jsonb_typeof(p_items) is distinct from 'array' or jsonb_array_length(p_items)>100 then raise exception 'Invalid items'; end if;
 select id into tid from public.shopping_trips where user_id=uid and status='active';
 if tid is null then
   if jsonb_array_length(p_items)=0 then return jsonb_build_object('ok',true); end if;
   insert into public.shopping_trips(user_id) values(uid) returning id into tid;
 end if;
 delete from public.shopping_items where trip_id=tid;
 insert into public.shopping_items(trip_id,product_name,shelf_number,category,collected,quantity,unit)
 select tid, x.product_name,x.shelf_number,x.category,x.collected,coalesce(x.quantity,1),coalesce(x.unit,'unit')
 from jsonb_to_recordset(p_items) as x(product_name text,shelf_number integer,category text,collected boolean,quantity numeric,unit text);
 if p_action='complete' then
   if jsonb_array_length(p_items)=0 then raise exception 'Empty trip'; end if;
   update public.shopping_trips set status='completed',completed_at=now() where id=tid;
 end if;
 return jsonb_build_object('ok',true,'id',tid);
end; $$;
revoke all on function public.shopmate_trip_action(text,jsonb,uuid) from public, anon;
grant execute on function public.shopmate_trip_action(text,jsonb,uuid) to authenticated;

commit;
