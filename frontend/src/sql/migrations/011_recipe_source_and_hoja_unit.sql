-- KitchenBase — Migration 011
-- Recipe source traceability + the `hoja` count unit.
-- Decision D-038 (Registro de Decisiones v1.10), Modelo de Datos v1.8.
--
-- Background
-- ----------
-- The initial recipe load (D-038) brings recipes from several sources
-- (open datasets, Wikibooks, Directo al Paladar, AI-generated drafts...),
-- each with its own license and attribution rule. To keep that traceable
-- and to be able to attribute or drop a source later, every recipe gets
-- three optional source fields.
--
-- D-038 also adds the unit `hoja` (bay leaf, basil leaf...) to the units
-- catalog, as an ordinary count unit per D-034: dimension NULL, reaching
-- the base unit through a per-ingredient row in `unit_conversions`.
-- This amends the D-034 statement that the MVP count catalog is limited
-- to 'unidad' and 'diente'.
--
-- This migration only:
--   1) Adds nullable columns recipes.source_name / source_url /
--      source_license (no default, no backfill, no constraint).
--   2) Adds the unit `hoja` (idempotent on name).
--
-- Authorship (D-038): loaded recipes belong to the 'Administrador' account
-- (recipes.user_id). That auth.users row is created or identified outside
-- this migration, which never writes to auth.users. The UI credits the
-- source as "Administrador (<source_name>)"; no extra column is needed.
--
-- It does NOT touch the semáforo engine (frozen by E1.1, migration 009),
-- RLS policies, triggers or any frontend file. It seeds NO conversions
-- for `hoja`: the standard-weights table is built from open composition
-- sources (D-038) and loaded in a later data migration, after review.
-- Safe to re-run.

-- =====================================================================
-- Section 1 — Recipe source fields (all nullable, no default)
-- =====================================================================
-- Existing RLS on `recipes` is row-level and covers new columns as is.
ALTER TABLE public.recipes
  ADD COLUMN IF NOT EXISTS source_name    text,
  ADD COLUMN IF NOT EXISTS source_url     text,
  ADD COLUMN IF NOT EXISTS source_license text;

COMMENT ON COLUMN public.recipes.source_name    IS 'Name of the source the recipe comes from (e.g. Wikilibros). NULL for user-authored recipes.';
COMMENT ON COLUMN public.recipes.source_url     IS 'URL of the original recipe or dataset, used for attribution.';
COMMENT ON COLUMN public.recipes.source_license IS 'License or terms declared by the source (e.g. CC BY-SA 4.0), for attribution.';

-- =====================================================================
-- Section 2 — Add the `hoja` unit (idempotent on name)
-- =====================================================================
-- dimension stays NULL: a leaf is neither mass nor volume (D-034).
-- is_base is false; unit_system='culinary' like 'diente' and 'unidad'.
INSERT INTO public.units (name, symbol, unit_system, is_base, dimension)
SELECT 'hoja', 'hoja', 'culinary', false, NULL
WHERE NOT EXISTS (
  SELECT 1 FROM public.units WHERE name = 'hoja'
);
