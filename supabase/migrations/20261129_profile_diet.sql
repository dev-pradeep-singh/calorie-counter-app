-- Diet preference, used to steer AI estimates (e.g. "biryani" for a vegetarian is veg biryani).
-- Run once in Supabase → SQL Editor. Safe to re-run.
-- Existing RLS policies on profiles already cover the new column.

alter table public.profiles add column if not exists diet text;

alter table public.profiles drop constraint if exists profiles_diet_check;
alter table public.profiles add constraint profiles_diet_check
  check (diet is null or diet in ('veg', 'egg', 'nonveg'));

-- Make PostgREST see the new column right away.
notify pgrst, 'reload schema';
