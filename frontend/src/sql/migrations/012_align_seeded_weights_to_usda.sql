-- KitchenBase — Migration 012
-- Align seeded count-unit weights with USDA FoodData Central.
-- Decision D-038 (Registro de Decisiones v1.10), data-priority rule.
--
-- Background
-- ----------
-- Migration 010 seeded a few per-ingredient count conversions
-- (unit_conversions) from rough figures. D-038 sets a data-priority rule:
-- an external source beats our own, and an official source beats an
-- unofficial one. USDA FoodData Central (CC0 1.0, SR Legacy portions,
-- checked 2026-12-03) is the reference for piece weights:
--
--   Egg, whole, raw, fresh : 1 large = 50 g   (medium 44, extra large 56)
--   Garlic, raw            : 1 clove = 3 g
--   Onions, raw            : medium = 110 g, large = 150 g
--
-- Changes made here
--   * Huevo / unidad : 60 g (pre-existing live row; 010 would have used 50)
--                      -> 50 g.
--   * Ajo   / diente : 5 g (seeded by 010) -> 3 g.
--   * Cebolla / unidad: 150 g -> 110 g. 'unidad' is a generic piece, and
--     the default size for generic units is USDA "medium" (D-038).
-- Deliberately NOT changed
--   * Huevo stays on USDA "large" (50 g), the size USDA lists first and
--     the commercial reference; USDA "medium" would be 44 g. Switching it
--     is a one-line change if the product owner prefers the medium rule.
--   * 'hoja' has no seeded weight: USDA gives no per-leaf weight.
--
-- Effect: the semáforo converts recipe and pantry quantities through these
-- factors, so existing statuses can shift slightly (e.g. 6 eggs: 360 g ->
-- 300 g). The engine functions are NOT touched (frozen by E1.1).
--
-- Idempotent: each UPDATE only fires while the factor differs from the
-- target value. The notes column records the source of the figure.

UPDATE public.unit_conversions c
SET to_base_factor = 50,
    notes = 'USDA FoodData Central (SR Legacy), egg whole raw fresh: 1 large = 50 g (D-038)'
FROM public.ingredients i, public.units u
WHERE c.ingredient_id = i.id
  AND c.unit_id = u.id
  AND lower(i.name) = lower('Huevo')
  AND u.name = 'unidad'
  AND c.to_base_factor <> 50;

UPDATE public.unit_conversions c
SET to_base_factor = 110,
    notes = 'USDA FoodData Central (SR Legacy), onions raw: 1 medium (2-1/2 in dia) = 110 g (D-038)'
FROM public.ingredients i, public.units u
WHERE c.ingredient_id = i.id
  AND c.unit_id = u.id
  AND lower(i.name) = lower('Cebolla')
  AND u.name = 'unidad'
  AND c.to_base_factor <> 110;

UPDATE public.unit_conversions c
SET to_base_factor = 3,
    notes = 'USDA FoodData Central (SR Legacy), garlic raw: 1 clove = 3 g (D-038)'
FROM public.ingredients i, public.units u
WHERE c.ingredient_id = i.id
  AND c.unit_id = u.id
  AND lower(i.name) = lower('Ajo')
  AND u.name = 'diente'
  AND c.to_base_factor <> 3;
