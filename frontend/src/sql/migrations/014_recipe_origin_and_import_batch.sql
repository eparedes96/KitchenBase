-- KitchenBase — Migration 014
-- Recipe upload channel (`origin`) and import-batch traceability.
-- Decision D-041 (Registro de Decisiones v1.13), Modelo de Datos v1.9.
--
-- Background
-- ----------
-- D-038 credits loaded recipes as "Administrador (<source_name>)". D-041
-- splits that credit in two: "Sistema (<source_name>)" when Claude or an AI
-- uploads automatically, "Administrador (<source_name>)" when Enrique
-- uploads by hand. Besides the credit, every automatic load must be
-- traceable (when, which batch) so a bad upload can be found and undone.
--
-- This migration only adds three columns to public.recipes:
--   origin       how the recipe entered the app: 'user' (written in the app,
--                the default), 'admin' (uploaded by hand by the Administrador)
--                or 'system' (uploaded automatically by Claude / AI).
--   import_batch free-text label shared by every recipe of one load, e.g.
--                '2026-12-03T2300_datahiveai_pilot'. NULL outside loads.
--   imported_at  timestamp of the load. NULL outside loads.
-- plus a partial index on import_batch to find and delete a batch quickly.
--
-- It does NOT create the 'Sistema' account: that auth.users row is created
-- outside this migration (which never writes to auth.users), and only with
-- Enrique's express permission. It does NOT touch the semáforo engine
-- (frozen by E1.1), RLS policies, triggers or any frontend file. Additive
-- and idempotent: safe to re-run. Existing rows keep origin = 'user'; no
-- backfill.
--
-- Known limit: existing RLS is row-level, so an authenticated user could set
-- origin = 'system' on their own rows. It only affects how their own recipe
-- is credited; a guard trigger is a possible follow-up before recipes are
-- published (phases 10-11 of the master plan).

ALTER TABLE public.recipes
  ADD COLUMN IF NOT EXISTS origin       text NOT NULL DEFAULT 'user',
  ADD COLUMN IF NOT EXISTS import_batch text,
  ADD COLUMN IF NOT EXISTS imported_at  timestamptz;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'recipes_origin_check'
  ) THEN
    ALTER TABLE public.recipes
      ADD CONSTRAINT recipes_origin_check
      CHECK (origin IN ('user', 'admin', 'system'));
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_recipes_import_batch
  ON public.recipes (import_batch)
  WHERE import_batch IS NOT NULL;

COMMENT ON COLUMN public.recipes.origin       IS 'How the recipe entered the app: user (written in the app), admin (uploaded by hand by the Administrador) or system (uploaded automatically by Claude/AI). Drives the credit shown: "Sistema (source)" vs "Administrador (source)".';
COMMENT ON COLUMN public.recipes.import_batch IS 'Label shared by every recipe of one load, to find and undo a bad upload. NULL for recipes not created by a load.';
COMMENT ON COLUMN public.recipes.imported_at  IS 'Date and time of the load that created the recipe. NULL for recipes not created by a load.';
