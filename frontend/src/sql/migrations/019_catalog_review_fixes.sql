-- 019_catalog_review_fixes: changes from Enrique's second review (2026-12-17). Data only (D-092).
-- 1) the separate 'canned whole tomatoes' ingredient goes away (canned is a state, not an ingredient);
-- 2) 'nata para cocinar' becomes a variety of Nata liquida, not a name;
-- 3) wine tree: Vino > blanco (seco, dulce), tinto (joven, crianza, reserva, gran reserva), de postre.
-- Idempotent: safe to run twice.

delete from public.ingredients i where i.code = 'canned_whole_tomatoes'
  and not exists (select 1 from public.recipe_ingredients r where r.ingredient_id = i.id)
  and not exists (select 1 from public.pantry_items p where p.ingredient_id = i.id);

delete from public.ingredient_names n using public.ingredients i
where i.id = n.ingredient_id and i.code = 'cream'
  and n.normalized_name in (public.kb_normalize_name('nata para cocinar'), public.kb_normalize_name('nata líquida para cocinar'));

insert into public.ingredients (name, code, category_id, base_unit, is_key_default, default_unit_id, allowed_families, can_omit_quantity)
select v.name, v.code, c.id, v.base_unit, false, u.id, v.fam::text[], false from (values
  ('Vino','wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino blanco seco','dry_white_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino blanco dulce','sweet_white_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino de postre','dessert_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino tinto joven','young_red_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino tinto crianza','crianza_red_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino tinto reserva','reserva_red_wine','bebidas_caldos','ml','{volume,household}'),
  ('Vino tinto gran reserva','gran_reserva_red_wine','bebidas_caldos','ml','{volume,household}')
) as v(name, code, cat, base_unit, fam)
join public.ingredient_categories c on c.code = v.cat
join public.units u on u.code = case v.base_unit when 'g' then 'gram' else 'milliliter' end
on conflict (code) where code is not null do nothing;

update public.ingredients i set parent_id = p.id from (values
  ('dry_white_wine','white_wine'),
  ('sweet_white_wine','white_wine'),
  ('dessert_wine','wine'),
  ('young_red_wine','red_wine'),
  ('crianza_red_wine','red_wine'),
  ('reserva_red_wine','red_wine'),
  ('gran_reserva_red_wine','red_wine'),
  ('white_wine','wine'),
  ('red_wine','wine')
) as v(child, parent) join public.ingredients p on p.code = v.parent where i.code = v.child;

insert into public.ingredient_names (ingredient_id, language, name_kind, variant_no, plural_form, name, normalized_name, origin, is_reviewed)
select i.id, v.lang, v.kind, v.var, v.pf, v.nm, '', 'admin', true from (values
  ('wine','es','main',0::smallint,'one','Vino'),
  ('wine','es','main',0::smallint,'other','Vinos'),
  ('wine','en','main',0::smallint,'one','Wine'),
  ('wine','en','main',0::smallint,'other','Wines'),
  ('dry_white_wine','es','main',0::smallint,'one','Vino blanco seco'),
  ('dry_white_wine','es','main',0::smallint,'other','Vinos blancos secos'),
  ('dry_white_wine','en','main',0::smallint,'one','Dry white wine'),
  ('dry_white_wine','en','main',0::smallint,'other','Dry white wines'),
  ('dry_white_wine','es','synonym',1::smallint,'one','vino fino'),
  ('dry_white_wine','es','synonym',2::smallint,'one','vino manzanilla'),
  ('dry_white_wine','es','synonym',3::smallint,'one','vino de jerez fino'),
  ('sweet_white_wine','es','main',0::smallint,'one','Vino blanco dulce'),
  ('sweet_white_wine','es','main',0::smallint,'other','Vinos blancos dulces'),
  ('sweet_white_wine','en','main',0::smallint,'one','Sweet white wine'),
  ('sweet_white_wine','en','main',0::smallint,'other','Sweet white wines'),
  ('dessert_wine','es','main',0::smallint,'one','Vino de postre'),
  ('dessert_wine','es','main',0::smallint,'other','Vinos de postre'),
  ('dessert_wine','en','main',0::smallint,'one','Dessert wine'),
  ('dessert_wine','en','main',0::smallint,'other','Dessert wines'),
  ('young_red_wine','es','main',0::smallint,'one','Vino tinto joven'),
  ('young_red_wine','es','main',0::smallint,'other','Vinos tintos jóvenes'),
  ('young_red_wine','en','main',0::smallint,'one','Young red wine'),
  ('young_red_wine','en','main',0::smallint,'other','Young red wines'),
  ('crianza_red_wine','es','main',0::smallint,'one','Vino tinto crianza'),
  ('crianza_red_wine','es','main',0::smallint,'other','Vinos tintos crianza'),
  ('crianza_red_wine','en','main',0::smallint,'one','Crianza red wine'),
  ('crianza_red_wine','en','main',0::smallint,'other','Crianza red wines'),
  ('reserva_red_wine','es','main',0::smallint,'one','Vino tinto reserva'),
  ('reserva_red_wine','es','main',0::smallint,'other','Vinos tintos reserva'),
  ('reserva_red_wine','en','main',0::smallint,'one','Reserva red wine'),
  ('reserva_red_wine','en','main',0::smallint,'other','Reserva red wines'),
  ('gran_reserva_red_wine','es','main',0::smallint,'one','Vino tinto gran reserva'),
  ('gran_reserva_red_wine','es','main',0::smallint,'other','Vinos tintos gran reserva'),
  ('gran_reserva_red_wine','en','main',0::smallint,'one','Gran reserva red wine'),
  ('gran_reserva_red_wine','en','main',0::smallint,'other','Gran reserva red wines')
) as v(code, lang, kind, var, pf, nm) join public.ingredients i on i.code = v.code
on conflict do nothing;
