-- KitchenBase — Migration 013
-- Add the ingredients Zanahoria and Pimiento verde, with USDA piece weights.
-- Decision D-038 (Registro de Decisiones v1.10): single standard-weights
-- table built from open sources; edible weight; generic unit = USDA "medium".
--
-- Source: USDA FoodData Central, SR Legacy (CC0 1.0), checked 2026-12-03.
--   Carrots, raw (FDC 170393)               : 1 medium = 61 g
--   Peppers, sweet, green, raw (FDC 170427) : 1 medium = 119 g
-- (Portions read through a mirror of the USDA data because the FDC API
-- returned HTTP 429 for DEMO_KEY; re-verify with an own api.data.gov key.)
--
-- Deliberately NOT done
--   * Laurel (hoja) and "piel de limón": USDA gives no per-piece weight
--     (bay leaf: 1 g per teaspoon crumbled; lemon peel: 6 g per tablespoon).
--     They stay without a conversion until a formal source exists.
--   * Nutrition columns stay NULL: not read from the source in this step.
--
-- Does NOT touch the semáforo engine (frozen by E1.1), RLS, triggers or
-- any frontend file. Data only. Idempotent: safe to re-run.

-- Section 1 — Ingredients (name is UNIQUE; category/default unit copied
-- from existing 'Verduras' ingredients such as Cebolla).
INSERT INTO public.ingredients (name, category_id, base_unit, is_key_default, default_unit_id)
SELECT v.name, ref.category_id, 'g', false, ref.default_unit_id
FROM (VALUES ('Zanahoria'), ('Pimiento verde')) AS v(name)
CROSS JOIN (
  SELECT category_id, default_unit_id FROM public.ingredients WHERE name = 'Cebolla'
) AS ref
WHERE NOT EXISTS (SELECT 1 FROM public.ingredients i WHERE i.name = v.name);

-- Section 2 — Piece weights ('unidad' -> grams), edible weight.
INSERT INTO public.unit_conversions (ingredient_id, unit_id, to_base_factor, notes)
SELECT i.id, u.id, w.grams, w.notes
FROM (VALUES
  ('Zanahoria',      61,  'USDA FoodData Central (SR Legacy), carrots raw: 1 medium = 61 g (D-038)'),
  ('Pimiento verde', 119, 'USDA FoodData Central (SR Legacy), sweet green peppers raw: 1 medium = 119 g (D-038)')
) AS w(name, grams, notes)
JOIN public.ingredients i ON i.name = w.name
JOIN public.units u ON u.name = 'unidad'
WHERE NOT EXISTS (
  SELECT 1 FROM public.unit_conversions c
  WHERE c.ingredient_id = i.id AND c.unit_id = u.id
);
