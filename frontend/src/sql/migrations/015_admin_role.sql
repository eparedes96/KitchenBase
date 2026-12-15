-- KitchenBase — Migration 015
-- Administrator role: an all-powerful admin who can read and write every
-- row of every public table. Decision D-078 (Registro de Decisiones).
--
-- Background
-- ----------
-- Until now the database had no notion of "admin": Enrique's account was
-- like any other, every user table was scoped by auth.uid() and catalog
-- writes needed the service-role key. Enrique decided (2026-12-15) that the
-- admin sees everything (recipes, quarantine, pantries, shopping lists,
-- history...) and can change anything.
--
-- What this migration does
-- ------------------------
--   1. public.admins      one row per admin account (user_id -> auth.users).
--   2. public.is_admin()  true when the caller (auth.uid()) is in admins.
--                         SECURITY DEFINER so it can read admins without
--                         being blocked by RLS and without recursion.
--   3. One extra permissive policy "<table>_admin_all" FOR ALL on every
--      public table, using is_admin(). Permissive policies are OR-ed, so the
--      existing owner/catalog policies are untouched: regular users keep
--      exactly the access they had.
--
-- What it does NOT do
-- -------------------
--   * It does NOT insert any admin. The repository is public, so account ids
--     are kept out of it. The first admin row is inserted by hand when the
--     migration is applied, with Enrique's express permission:
--       insert into public.admins (user_id, notes) values ('<uuid>', 'owner');
--   * It does NOT touch the semáforo engine (frozen since E1.1), triggers,
--     table columns or any frontend file.
--   * Triggers still apply to admins (e.g. quarantine ownership on
--     pantry_items).
--
-- Additive and idempotent: safe to re-run.

-- ---- 1. admins table -------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admins (
  user_id    uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  notes      text,
  created_at timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE public.admins IS 'Accounts with the all-powerful admin role (D-078). Checked by public.is_admin().';

ALTER TABLE public.admins ENABLE ROW LEVEL SECURITY;

-- ---- 2. is_admin() ---------------------------------------------------
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $function$
  SELECT EXISTS (
    SELECT 1 FROM public.admins a WHERE a.user_id = auth.uid()
  );
$function$;

COMMENT ON FUNCTION public.is_admin() IS 'True when the calling user is listed in public.admins (D-078).';

REVOKE ALL ON FUNCTION public.is_admin() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.is_admin() FROM anon;
GRANT EXECUTE ON FUNCTION public.is_admin() TO authenticated;

-- ---- 3. admin policies on every public table -------------------------
-- A user can always see whether they themselves are an admin.
DROP POLICY IF EXISTS admins_select_self ON public.admins;
CREATE POLICY admins_select_self
  ON public.admins
  AS PERMISSIVE
  FOR SELECT
  TO authenticated
  USING (user_id = auth.uid());

DO $$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'admins',
    'cooking_history',
    'ingredient_categories',
    'ingredients',
    'library',
    'pantry_items',
    'recipe_ingredients',
    'recipe_steps',
    'recipes',
    'shopping_list_items',
    'translations',
    'unit_conversions',
    'units',
    'user_ingredients'
  ]
  LOOP
    EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', t || '_admin_all', t);
    EXECUTE format(
      'CREATE POLICY %I ON public.%I AS PERMISSIVE FOR ALL TO authenticated '
      'USING (public.is_admin()) WITH CHECK (public.is_admin())',
      t || '_admin_all', t
    );
  END LOOP;
END $$;
