-- 020_ingredient_family_modes_and_names: family tree v2 and name fixes (D-092, D-093). Data + one column.
-- 1) ingredients.substitution_mode ('closed' | 'generic' | 'interchangeable'), default 'generic'
--    (replaces the on/off switch children_satisfy_parent, which stays until the final cleanup).
-- 2) merges: Harina -> Harina de trigo, Arroz blanco -> Arroz, Orégano seco -> Orégano, Crema doble -> Nata para montar.
-- 3) family changes: eggs and some oils/vinegars leave their parent; new groups (Nata, Pimiento, Tomate común,
--    Plátano macho, Chile especia, spice forms, rice varieties, caldo de carne, pastilla de caldo...).
-- 4) name fixes: main names (Salmón, Chorizo, Nata agria, Caldo de ternera), plurals, wrong synonyms.
-- Nothing here touches the semaphore engine. Idempotent where practical: safe to run twice.
-- Merges repoint recipe lines, pantry, shopping list and user ingredients before deleting a card.

alter table public.ingredients
  add column if not exists substitution_mode text not null default 'generic'
  check (substitution_mode in ('closed','generic','interchangeable'));

create or replace function pg_temp.ing(p_code text) returns uuid language sql as
$$ select id from public.ingredients where code = p_code $$;

-- sets the two main names (singular / plural) of one language
create or replace function pg_temp.set_main(p_code text, p_lang text, p_one text, p_other text) returns void
language plpgsql as $$
declare v uuid := pg_temp.ing(p_code);
begin
  if v is null then raise exception 'unknown ingredient %', p_code; end if;
  delete from public.ingredient_names where ingredient_id = v and language = p_lang and name_kind = 'main';
  insert into public.ingredient_names (ingredient_id, language, name_kind, variant_no, plural_form, name, normalized_name, origin, is_reviewed)
  values (v, p_lang, 'main', 0, 'one', p_one, '', 'admin', true),
         (v, p_lang, 'main', 0, 'other', p_other, '', 'admin', true);
end $$;

create or replace function pg_temp.add_syn(p_code text, p_lang text, p_name text) returns void
language plpgsql as $$
declare v uuid := pg_temp.ing(p_code);
begin
  if v is null then raise exception 'unknown ingredient %', p_code; end if;
  if exists (select 1 from public.ingredient_names where ingredient_id = v
             and normalized_name = public.kb_normalize_name(p_name)) then return; end if;
  insert into public.ingredient_names (ingredient_id, language, name_kind, variant_no, plural_form, name, normalized_name, origin, is_reviewed)
  select v, p_lang, 'synonym', coalesce(max(variant_no), 0) + 1, 'one', p_name, '', 'admin', true
  from public.ingredient_names where ingredient_id = v and language = p_lang and name_kind = 'synonym';
end $$;

create or replace function pg_temp.del_name(p_code text, p_name text) returns void
language sql as $$
  delete from public.ingredient_names
  where ingredient_id = pg_temp.ing(p_code) and name_kind <> 'main'
    and normalized_name = public.kb_normalize_name(p_name)
$$;

create or replace function pg_temp.new_ing(p_name text, p_code text, p_cat text, p_base text, p_fam text) returns void
language sql as $$
  insert into public.ingredients (name, code, category_id, base_unit, is_key_default, default_unit_id, allowed_families, can_omit_quantity)
  select p_name, p_code, c.id, p_base, false, u.id, p_fam::text[], false
  from public.ingredient_categories c, public.units u
  where c.code = p_cat and u.code = case p_base when 'g' then 'gram' else 'milliliter' end
  on conflict (code) where code is not null do nothing
$$;

create or replace function pg_temp.set_parent(p_child text, p_parent text) returns void
language plpgsql as $$
begin
  if p_child is null or pg_temp.ing(p_child) is null then raise exception 'unknown child %', p_child; end if;
  if p_parent is not null and pg_temp.ing(p_parent) is null then raise exception 'unknown parent %', p_parent; end if;
  update public.ingredients set parent_id = pg_temp.ing(p_parent) where code = p_child;
end $$;

create or replace function pg_temp.set_default(p_parent text, p_child text) returns void
language sql as $$
  update public.ingredients set default_child_id = pg_temp.ing(p_child) where code = p_parent
$$;

-- moves everything that points to the absorbed card to the keeper and deletes the absorbed card
create or replace function pg_temp.merge_ing(p_absorbed text, p_keeper text) returns void
language plpgsql as $$
declare a uuid := pg_temp.ing(p_absorbed); k uuid := pg_temp.ing(p_keeper);
begin
  if a is null then return; end if;               -- already merged (idempotent)
  if k is null then raise exception 'unknown keeper %', p_keeper; end if;
  update public.recipe_ingredients set ingredient_id = k where ingredient_id = a;
  update public.recipe_ingredients set alt_ingredient_id = k where alt_ingredient_id = a;
  update public.pantry_items set ingredient_id = k where ingredient_id = a;
  update public.shopping_list_items set ingredient_id = k where ingredient_id = a;
  update public.user_ingredients set merged_into_id = k where merged_into_id = a;
  delete from public.unit_conversions u where u.ingredient_id = a
    and exists (select 1 from public.unit_conversions o where o.ingredient_id = k and o.unit_id = u.unit_id);
  update public.unit_conversions set ingredient_id = k where ingredient_id = a;
  -- names: keep one row per normalized name, turn the rest into synonyms of the keeper
  delete from public.ingredient_names n where n.ingredient_id = a and n.id <> (
    select min(m.id::text)::uuid from public.ingredient_names m where m.ingredient_id = a and m.normalized_name = n.normalized_name);
  delete from public.ingredient_names n where n.ingredient_id = a and exists (
    select 1 from public.ingredient_names o where o.ingredient_id = k and o.normalized_name = n.normalized_name);
  with src as (
    select id, row_number() over (partition by language order by name_kind, variant_no, plural_form, name) rn
    from public.ingredient_names where ingredient_id = a)
  update public.ingredient_names n
     set ingredient_id = k, name_kind = 'synonym', plural_form = 'one',
         variant_no = 100 + s.rn
    from src s where n.id = s.id;
  update public.ingredient_names n set variant_no = x.rn
    from (select id, row_number() over (partition by language order by variant_no, name) rn
          from public.ingredient_names where ingredient_id = k and name_kind = 'synonym') x
   where n.id = x.id and n.variant_no <> x.rn;
  delete from public.ingredients where id = a;
end $$;


-- 1) frees names, renames and merges
update public.ingredients set code = 'whipping_cream', name = 'Nata para montar' where code = 'cream' and name = 'Nata líquida';
select pg_temp.del_name('whipping_cream', 'nata');
select pg_temp.del_name('whipping_cream', 'crema');
select pg_temp.del_name('whipping_cream', 'crema de leche');
select pg_temp.del_name('whipping_cream', 'nata para montar');
select pg_temp.del_name('whipping_cream', 'nata líquida para montar');
select pg_temp.del_name('whipping_cream', 'whipping cream');
select pg_temp.set_main('whipping_cream','es','Nata para montar','Nata para montar');
select pg_temp.set_main('whipping_cream','en','Whipping cream','Whipping cream');
select pg_temp.merge_ing('double_cream','whipping_cream');
select pg_temp.add_syn('whipping_cream','es','nata líquida para montar');
select pg_temp.add_syn('whipping_cream','es','crema doble');
select pg_temp.add_syn('whipping_cream','es','nata doble');
select pg_temp.add_syn('whipping_cream','en','double cream');
select pg_temp.merge_ing('flour','wheat_flour');
select pg_temp.merge_ing('white_rice','rice');
select pg_temp.merge_ing('dried_oregano','oregano');
update public.ingredients set name = 'Salmón', code = 'salmon' where code = 'fresh_salmon';
select pg_temp.set_main('salmon','es','Salmón','Salmones');
select pg_temp.set_main('salmon','en','Salmon','Salmon');
select pg_temp.add_syn('salmon','es','salmón fresco');
update public.ingredients set name = 'Chorizo' where code = 'chorizo';
select pg_temp.set_main('chorizo','es','Chorizo','Chorizos');
update public.ingredients set name = 'Nata agria' where code = 'sour_cream';
select pg_temp.del_name('sour_cream','nata agria');
select pg_temp.set_main('sour_cream','es','Nata agria','Natas agrias');
select pg_temp.add_syn('sour_cream','es','crema agria');
update public.ingredients set name = 'Caldo de ternera' where code = 'beef_broth';
select pg_temp.del_name('beef_broth','caldo de ternera');
select pg_temp.set_main('beef_broth','es','Caldo de ternera','Caldo de ternera');
select pg_temp.add_syn('beef_broth','es','caldo de vaca');
select pg_temp.del_name('chicken_broth','pastilla de caldo de pollo');
select pg_temp.del_name('chicken_broth','chicken stock cube');
select pg_temp.del_name('green_plantain','plantain');
select pg_temp.del_name('chili_pepper', 'pimentón picante');
select pg_temp.del_name('shrimp', 'langostino');
select pg_temp.del_name('shrimp', 'gambón');
select pg_temp.del_name('bacon', 'tocino');
select pg_temp.del_name('paprika', 'pimienta roja dulce');
select pg_temp.del_name('seasoning', 'coating');
select pg_temp.del_name('icing_sugar', 'azúcar glass');
select pg_temp.set_main('red_onion','es','Cebolla roja','Cebollas rojas');
select pg_temp.set_main('white_onion','es','Cebolla blanca','Cebollas blancas');
select pg_temp.set_main('rosemary','en','Rosemary','Rosemary');
select pg_temp.set_main('chives','en','Chives','Chives');
select pg_temp.set_main('celery','en','Celery','Celery');
select pg_temp.set_main('ginger','en','Ginger','Ginger');
select pg_temp.set_main('broccoli','es','Brócoli','Brócolis');
select pg_temp.set_main('broccoli','en','Broccoli','Broccoli');
select pg_temp.set_main('tuna','es','Atún','Atunes');
select pg_temp.set_main('courgette','es','Calabacín','Calabacines');
select pg_temp.set_main('hogao','en','Colombian hogao','Colombian hogao');
select pg_temp.set_main('chuno','en','Freeze-dried potato (chuño)','Freeze-dried potato (chuño)');

-- 2) new ingredients and their names
select pg_temp.new_ing('Nata','cream','fermentados_cremas','ml','{volume,household}');
select pg_temp.set_main('cream','es','Nata','Natas');
select pg_temp.set_main('cream','en','Cream','Creams');
select pg_temp.add_syn('cream','es','nata líquida');
select pg_temp.add_syn('cream','es','crema de leche');
select pg_temp.new_ing('Nata para cocinar','cooking_cream','fermentados_cremas','ml','{volume,household}');
select pg_temp.set_main('cooking_cream','es','Nata para cocinar','Natas para cocinar');
select pg_temp.set_main('cooking_cream','en','Cooking cream','Cooking creams');
select pg_temp.add_syn('cooking_cream','es','nata líquida para cocinar');
select pg_temp.new_ing('Tomate común','common_tomato','verduras_hortalizas','g','{mass,household,count}');
select pg_temp.set_main('common_tomato','es','Tomate común','Tomates comunes');
select pg_temp.set_main('common_tomato','en','Common tomato','Common tomatoes');
select pg_temp.new_ing('Tomate rama','vine_tomato','verduras_hortalizas','g','{mass,household,count}');
select pg_temp.set_main('vine_tomato','es','Tomate rama','Tomates rama');
select pg_temp.set_main('vine_tomato','en','Vine tomato','Vine tomatoes');
select pg_temp.add_syn('vine_tomato','es','tomate de rama');
select pg_temp.new_ing('Pimiento','bell_pepper','verduras_hortalizas','g','{mass,household,count}');
select pg_temp.set_main('bell_pepper','es','Pimiento','Pimientos');
select pg_temp.set_main('bell_pepper','en','Bell pepper','Bell peppers');
select pg_temp.new_ing('Plátano macho','plantain','frutas','g','{mass,count}');
select pg_temp.set_main('plantain','es','Plátano macho','Plátanos macho');
select pg_temp.set_main('plantain','en','Plantain','Plantains');
select pg_temp.add_syn('plantain','es','plátano de cocinar');
select pg_temp.new_ing('Plátano maduro','ripe_plantain','frutas','g','{mass,count}');
select pg_temp.set_main('ripe_plantain','es','Plátano maduro','Plátanos maduros');
select pg_temp.set_main('ripe_plantain','en','Ripe plantain','Ripe plantains');
select pg_temp.new_ing('Chile serrano','serrano_chili','verduras_hortalizas','g','{mass,count}');
select pg_temp.set_main('serrano_chili','es','Chile serrano','Chiles serranos');
select pg_temp.set_main('serrano_chili','en','Serrano chili','Serrano chilies');
select pg_temp.add_syn('serrano_chili','en','serrano pepper');
select pg_temp.new_ing('Chile habanero','habanero_chili','verduras_hortalizas','g','{mass,count}');
select pg_temp.set_main('habanero_chili','es','Chile habanero','Chiles habaneros');
select pg_temp.set_main('habanero_chili','en','Habanero chili','Habanero chilies');
select pg_temp.add_syn('habanero_chili','es','habanero');
select pg_temp.add_syn('habanero_chili','en','habanero pepper');
select pg_temp.new_ing('Chile especia','chili_spice','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('chili_spice','es','Chile especia','Chiles especia');
select pg_temp.set_main('chili_spice','en','Chili spice','Chili spices');
select pg_temp.new_ing('Cayena','cayenne','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('cayenne','es','Cayena','Cayenas');
select pg_temp.set_main('cayenne','en','Cayenne pepper','Cayenne peppers');
select pg_temp.add_syn('cayenne','es','pimienta de cayena');
select pg_temp.add_syn('cayenne','es','cayena molida');
select pg_temp.add_syn('cayenne','en','cayenne');
select pg_temp.add_syn('cayenne','en','ground cayenne');
select pg_temp.new_ing('Pimienta negra en grano','whole_black_pepper','especias_secas','g','{household,count,informal}');
select pg_temp.set_main('whole_black_pepper','es','Pimienta negra en grano','Pimientas negras en grano');
select pg_temp.set_main('whole_black_pepper','en','Black peppercorns','Black peppercorns');
select pg_temp.add_syn('whole_black_pepper','es','granos de pimienta negra');
select pg_temp.add_syn('whole_black_pepper','es','pimienta en grano');
select pg_temp.new_ing('Pimienta negra molida','ground_black_pepper','especias_secas','g','{household,informal}');
select pg_temp.set_main('ground_black_pepper','es','Pimienta negra molida','Pimienta negra molida');
select pg_temp.set_main('ground_black_pepper','en','Ground black pepper','Ground black pepper');
select pg_temp.add_syn('ground_black_pepper','es','pimienta molida');
select pg_temp.add_syn('ground_black_pepper','en','ground pepper');
select pg_temp.new_ing('Nuez moscada entera','whole_nutmeg','especias_secas','g','{household,count,informal}');
select pg_temp.set_main('whole_nutmeg','es','Nuez moscada entera','Nueces moscadas enteras');
select pg_temp.set_main('whole_nutmeg','en','Whole nutmeg','Whole nutmegs');
select pg_temp.new_ing('Nuez moscada molida','ground_nutmeg','especias_secas','g','{household,informal}');
select pg_temp.set_main('ground_nutmeg','es','Nuez moscada molida','Nuez moscada molida');
select pg_temp.set_main('ground_nutmeg','en','Ground nutmeg','Ground nutmeg');
select pg_temp.new_ing('Clavo de olor entero','whole_clove','especias_secas','g','{count,household,mass}');
select pg_temp.set_main('whole_clove','es','Clavo de olor entero','Clavos de olor enteros');
select pg_temp.set_main('whole_clove','en','Whole cloves','Whole cloves');
select pg_temp.new_ing('Clavo de olor molido','ground_clove','especias_secas','g','{household,mass,informal}');
select pg_temp.set_main('ground_clove','es','Clavo de olor molido','Clavo de olor molido');
select pg_temp.set_main('ground_clove','en','Ground cloves','Ground cloves');
select pg_temp.add_syn('ground_clove','es','clavo molido');
select pg_temp.new_ing('Cardamomo en vaina','cardamom_pods','especias_secas','g','{count,household,mass}');
select pg_temp.set_main('cardamom_pods','es','Cardamomo en vaina','Cardamomos en vaina');
select pg_temp.set_main('cardamom_pods','en','Cardamom pods','Cardamom pods');
select pg_temp.add_syn('cardamom_pods','es','vainas de cardamomo');
select pg_temp.new_ing('Cardamomo molido','ground_cardamom','especias_secas','g','{household,mass,informal}');
select pg_temp.set_main('ground_cardamom','es','Cardamomo molido','Cardamomo molido');
select pg_temp.set_main('ground_cardamom','en','Ground cardamom','Ground cardamom');
select pg_temp.new_ing('Vainilla en vaina','vanilla_pod','reposteria','g','{count,household}');
select pg_temp.set_main('vanilla_pod','es','Vainilla en vaina','Vainillas en vaina');
select pg_temp.set_main('vanilla_pod','en','Vanilla pod','Vanilla pods');
select pg_temp.add_syn('vanilla_pod','es','vaina de vainilla');
select pg_temp.add_syn('vanilla_pod','en','vanilla bean');
select pg_temp.new_ing('Vainilla en polvo','vanilla_powder','reposteria','g','{household,informal,mass}');
select pg_temp.set_main('vanilla_powder','es','Vainilla en polvo','Vainilla en polvo');
select pg_temp.set_main('vanilla_powder','en','Vanilla powder','Vanilla powder');
select pg_temp.new_ing('Azafrán en hebras','saffron_threads','especias_secas','g','{informal,household,mass}');
select pg_temp.set_main('saffron_threads','es','Azafrán en hebras','Azafrán en hebras');
select pg_temp.set_main('saffron_threads','en','Saffron threads','Saffron threads');
select pg_temp.add_syn('saffron_threads','es','hebras de azafrán');
select pg_temp.new_ing('Azafrán molido','ground_saffron','especias_secas','g','{informal,household,mass}');
select pg_temp.set_main('ground_saffron','es','Azafrán molido','Azafrán molido');
select pg_temp.set_main('ground_saffron','en','Ground saffron','Ground saffron');
select pg_temp.new_ing('Achiote en grano','annatto_seeds','especias_secas','g','{mass,household}');
select pg_temp.set_main('annatto_seeds','es','Achiote en grano','Achiote en grano');
select pg_temp.set_main('annatto_seeds','en','Annatto seeds','Annatto seeds');
select pg_temp.add_syn('annatto_seeds','es','semillas de achiote');
select pg_temp.new_ing('Jengibre fresco','fresh_ginger','verduras_hortalizas','g','{mass,household,count,informal}');
select pg_temp.set_main('fresh_ginger','es','Jengibre fresco','Jengibre fresco');
select pg_temp.set_main('fresh_ginger','en','Fresh ginger','Fresh ginger');
select pg_temp.add_syn('fresh_ginger','es','raíz de jengibre');
select pg_temp.add_syn('fresh_ginger','en','ginger root');
select pg_temp.new_ing('Jengibre molido','ground_ginger','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('ground_ginger','es','Jengibre molido','Jengibre molido');
select pg_temp.set_main('ground_ginger','en','Ground ginger','Ground ginger');
select pg_temp.add_syn('ground_ginger','es','jengibre en polvo');
select pg_temp.add_syn('ground_ginger','en','ginger powder');
select pg_temp.new_ing('Tomillo seco','dried_thyme','especias_secas','g','{household,count,informal}');
select pg_temp.set_main('dried_thyme','es','Tomillo seco','Tomillo seco');
select pg_temp.set_main('dried_thyme','en','Dried thyme','Dried thyme');
select pg_temp.new_ing('Tomillo fresco','fresh_thyme','hierbas_frescas','g','{household,count,informal}');
select pg_temp.set_main('fresh_thyme','es','Tomillo fresco','Tomillo fresco');
select pg_temp.set_main('fresh_thyme','en','Fresh thyme','Fresh thyme');
select pg_temp.add_syn('fresh_thyme','es','ramitas de tomillo');
select pg_temp.new_ing('Semilla de cilantro','coriander_seed','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('coriander_seed','es','Semilla de cilantro','Semillas de cilantro');
select pg_temp.set_main('coriander_seed','en','Coriander seed','Coriander seeds');
select pg_temp.new_ing('Semilla de cilantro en grano','whole_coriander_seed','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('whole_coriander_seed','es','Semilla de cilantro en grano','Semillas de cilantro en grano');
select pg_temp.set_main('whole_coriander_seed','en','Whole coriander seed','Whole coriander seeds');
select pg_temp.add_syn('whole_coriander_seed','es','cilantro en grano');
select pg_temp.new_ing('Semilla de cilantro molida','ground_coriander_seed','especias_secas','g','{mass,household,informal}');
select pg_temp.set_main('ground_coriander_seed','es','Semilla de cilantro molida','Semilla de cilantro molida');
select pg_temp.set_main('ground_coriander_seed','en','Ground coriander','Ground coriander');
select pg_temp.add_syn('ground_coriander_seed','es','cilantro molido');
select pg_temp.new_ing('Harina de repostería','pastry_flour','harinas_pan_pasta','g','{mass,household}');
select pg_temp.set_main('pastry_flour','es','Harina de repostería','Harinas de repostería');
select pg_temp.set_main('pastry_flour','en','Pastry flour','Pastry flours');
select pg_temp.add_syn('pastry_flour','es','harina para repostería');
select pg_temp.add_syn('pastry_flour','en','cake flour');
select pg_temp.new_ing('Arroz integral','brown_rice','cereales_granos','g','{mass,household}');
select pg_temp.set_main('brown_rice','es','Arroz integral','Arroz integral');
select pg_temp.set_main('brown_rice','en','Brown rice','Brown rice');
select pg_temp.new_ing('Arroz basmati','basmati_rice','cereales_granos','g','{mass,household}');
select pg_temp.set_main('basmati_rice','es','Arroz basmati','Arroz basmati');
select pg_temp.set_main('basmati_rice','en','Basmati rice','Basmati rice');
select pg_temp.new_ing('Arroz jazmín','jasmine_rice','cereales_granos','g','{mass,household}');
select pg_temp.set_main('jasmine_rice','es','Arroz jazmín','Arroz jazmín');
select pg_temp.set_main('jasmine_rice','en','Jasmine rice','Jasmine rice');
select pg_temp.new_ing('Arroz bomba','bomba_rice','cereales_granos','g','{mass,household}');
select pg_temp.set_main('bomba_rice','es','Arroz bomba','Arroz bomba');
select pg_temp.set_main('bomba_rice','en','Bomba rice','Bomba rice');
select pg_temp.new_ing('Arroz arborio','arborio_rice','cereales_granos','g','{mass,household}');
select pg_temp.set_main('arborio_rice','es','Arroz arborio','Arroz arborio');
select pg_temp.set_main('arborio_rice','en','Arborio rice','Arborio rice');
select pg_temp.new_ing('Vinagre de vino','wine_vinegar','condimentos_basicos','ml','{volume,household}');
select pg_temp.set_main('wine_vinegar','es','Vinagre de vino','Vinagre de vino');
select pg_temp.set_main('wine_vinegar','en','Wine vinegar','Wine vinegar');
select pg_temp.new_ing('Vinagre de vino blanco','white_wine_vinegar','condimentos_basicos','ml','{volume,household}');
select pg_temp.set_main('white_wine_vinegar','es','Vinagre de vino blanco','Vinagre de vino blanco');
select pg_temp.set_main('white_wine_vinegar','en','White wine vinegar','White wine vinegar');
select pg_temp.new_ing('Vinagre de Jerez','sherry_vinegar','condimentos_basicos','ml','{volume,household}');
select pg_temp.set_main('sherry_vinegar','es','Vinagre de Jerez','Vinagre de Jerez');
select pg_temp.set_main('sherry_vinegar','en','Sherry vinegar','Sherry vinegar');
select pg_temp.add_syn('sherry_vinegar','es','vinagre de jerez');
select pg_temp.new_ing('Caldo de cocido','stew_broth','bebidas_caldos','ml','{volume,household}');
select pg_temp.set_main('stew_broth','es','Caldo de cocido','Caldo de cocido');
select pg_temp.set_main('stew_broth','en','Stew broth','Stew broth');
select pg_temp.new_ing('Caldo de pescado','fish_broth','bebidas_caldos','ml','{volume,household}');
select pg_temp.set_main('fish_broth','es','Caldo de pescado','Caldo de pescado');
select pg_temp.set_main('fish_broth','en','Fish broth','Fish broth');
select pg_temp.add_syn('fish_broth','es','fumet');
select pg_temp.add_syn('fish_broth','en','fish stock');
select pg_temp.new_ing('Pastilla de caldo','bouillon_cube','condimentos_basicos','g','{count,mass}');
select pg_temp.set_main('bouillon_cube','es','Pastilla de caldo','Pastillas de caldo');
select pg_temp.set_main('bouillon_cube','en','Stock cube','Stock cubes');
select pg_temp.add_syn('bouillon_cube','en','bouillon cube');
select pg_temp.new_ing('Pastilla de caldo de pollo','chicken_bouillon_cube','condimentos_basicos','g','{count,mass}');
select pg_temp.set_main('chicken_bouillon_cube','es','Pastilla de caldo de pollo','Pastillas de caldo de pollo');
select pg_temp.set_main('chicken_bouillon_cube','en','Chicken stock cube','Chicken stock cubes');
select pg_temp.add_syn('chicken_bouillon_cube','en','chicken bouillon cube');
select pg_temp.new_ing('Pastilla de caldo de carne','meat_bouillon_cube','condimentos_basicos','g','{count,mass}');
select pg_temp.set_main('meat_bouillon_cube','es','Pastilla de caldo de carne','Pastillas de caldo de carne');
select pg_temp.set_main('meat_bouillon_cube','en','Meat stock cube','Meat stock cubes');
select pg_temp.add_syn('meat_bouillon_cube','en','beef stock cube');
select pg_temp.new_ing('Pastilla de caldo de verduras','vegetable_bouillon_cube','condimentos_basicos','g','{count,mass}');
select pg_temp.set_main('vegetable_bouillon_cube','es','Pastilla de caldo de verduras','Pastillas de caldo de verduras');
select pg_temp.set_main('vegetable_bouillon_cube','en','Vegetable stock cube','Vegetable stock cubes');
select pg_temp.add_syn('vegetable_bouillon_cube','en','vegetable bouillon cube');
select pg_temp.new_ing('Pastilla de caldo de pescado','fish_bouillon_cube','condimentos_basicos','g','{count,mass}');
select pg_temp.set_main('fish_bouillon_cube','es','Pastilla de caldo de pescado','Pastillas de caldo de pescado');
select pg_temp.set_main('fish_bouillon_cube','en','Fish stock cube','Fish stock cubes');
select pg_temp.add_syn('fish_bouillon_cube','en','fish bouillon cube');

-- 3) hierarchy (defaults are cleared first so parents can move)
update public.ingredients set default_child_id = null where code in ('oil','broth','cream','plantain','bell_pepper','black_pepper','nutmeg','clove','cardamom','vanilla','saffron','annatto','ginger','thyme','coriander_seed','cumin','white_wine','rice');
select pg_temp.set_parent('egg_yolk',null);
select pg_temp.set_parent('egg_white',null);
select pg_temp.set_parent('boiled_egg',null);
select pg_temp.set_parent('vegetable_oil','oil');
select pg_temp.set_parent('sunflower_oil','vegetable_oil');
select pg_temp.set_parent('sesame_oil',null);
select pg_temp.set_parent('wine_vinegar','vinegar');
select pg_temp.set_parent('white_wine_vinegar','wine_vinegar');
select pg_temp.set_parent('red_wine_vinegar','wine_vinegar');
select pg_temp.set_parent('sherry_vinegar','wine_vinegar');
select pg_temp.set_parent('balsamic_vinegar',null);
select pg_temp.set_parent('beef_broth','meat_broth');
select pg_temp.set_parent('stew_broth','meat_broth');
select pg_temp.set_parent('fish_broth','broth');
select pg_temp.set_parent('bouillon_cube',null);
select pg_temp.set_parent('chicken_bouillon_cube','bouillon_cube');
select pg_temp.set_parent('meat_bouillon_cube','bouillon_cube');
select pg_temp.set_parent('vegetable_bouillon_cube','bouillon_cube');
select pg_temp.set_parent('fish_bouillon_cube','bouillon_cube');
select pg_temp.set_parent('wheat_flour',null);
select pg_temp.set_parent('pastry_flour','wheat_flour');
select pg_temp.set_parent('self_raising_flour',null);
select pg_temp.set_parent('cream',null);
select pg_temp.set_parent('whipping_cream','cream');
select pg_temp.set_parent('cooking_cream','cream');
select pg_temp.set_parent('cream_cheese','cheese');
select pg_temp.set_parent('salmon','fish');
select pg_temp.set_parent('tuna','fish');
select pg_temp.set_parent('common_tomato','tomato');
select pg_temp.set_parent('vine_tomato','common_tomato');
select pg_temp.set_parent('plum_tomato','common_tomato');
select pg_temp.set_parent('plantain',null);
select pg_temp.set_parent('green_plantain','plantain');
select pg_temp.set_parent('ripe_plantain','plantain');
select pg_temp.set_parent('bell_pepper',null);
select pg_temp.set_parent('red_bell_pepper','bell_pepper');
select pg_temp.set_parent('green_bell_pepper','bell_pepper');
select pg_temp.set_parent('serrano_chili','chili_pepper');
select pg_temp.set_parent('habanero_chili','chili_pepper');
select pg_temp.set_parent('chili_spice',null);
select pg_temp.set_parent('dried_chili','chili_spice');
select pg_temp.set_parent('chili_flakes','chili_spice');
select pg_temp.set_parent('chili_powder','chili_spice');
select pg_temp.set_parent('cayenne','chili_spice');
select pg_temp.set_parent('whole_black_pepper','black_pepper');
select pg_temp.set_parent('ground_black_pepper','black_pepper');
select pg_temp.set_parent('whole_nutmeg','nutmeg');
select pg_temp.set_parent('ground_nutmeg','nutmeg');
select pg_temp.set_parent('whole_clove','clove');
select pg_temp.set_parent('ground_clove','clove');
select pg_temp.set_parent('cardamom_pods','cardamom');
select pg_temp.set_parent('ground_cardamom','cardamom');
select pg_temp.set_parent('vanilla_pod','vanilla');
select pg_temp.set_parent('vanilla_extract','vanilla');
select pg_temp.set_parent('vanilla_powder','vanilla');
select pg_temp.set_parent('saffron_threads','saffron');
select pg_temp.set_parent('ground_saffron','saffron');
select pg_temp.set_parent('annatto_seeds','annatto');
select pg_temp.set_parent('fresh_ginger','ginger');
select pg_temp.set_parent('ground_ginger','ginger');
select pg_temp.set_parent('dried_thyme','thyme');
select pg_temp.set_parent('fresh_thyme','thyme');
select pg_temp.set_parent('coriander_seed',null);
select pg_temp.set_parent('whole_coriander_seed','coriander_seed');
select pg_temp.set_parent('ground_coriander_seed','coriander_seed');
select pg_temp.set_parent('brown_rice','rice');
select pg_temp.set_parent('basmati_rice','long_grain_rice');
select pg_temp.set_parent('jasmine_rice','long_grain_rice');
select pg_temp.set_parent('bomba_rice','round_grain_rice');
select pg_temp.set_parent('arborio_rice','round_grain_rice');
select pg_temp.set_default('oil','olive_oil');
select pg_temp.set_default('broth','chicken_broth');
select pg_temp.set_default('cream','whipping_cream');
select pg_temp.set_default('plantain','green_plantain');
select pg_temp.set_default('bell_pepper','red_bell_pepper');
select pg_temp.set_default('black_pepper','ground_black_pepper');
select pg_temp.set_default('nutmeg','ground_nutmeg');
select pg_temp.set_default('clove','whole_clove');
select pg_temp.set_default('cardamom','cardamom_pods');
select pg_temp.set_default('vanilla','vanilla_extract');
select pg_temp.set_default('saffron','saffron_threads');
select pg_temp.set_default('annatto','ground_annatto');
select pg_temp.set_default('ginger','fresh_ginger');
select pg_temp.set_default('thyme','dried_thyme');
select pg_temp.set_default('coriander_seed','ground_coriander_seed');
select pg_temp.set_default('cumin','ground_cumin');
select pg_temp.set_default('white_wine','dry_white_wine');

-- 4) substitution modes (everything else stays 'generic')
update public.ingredients set substitution_mode = 'generic';
update public.ingredients set substitution_mode = 'closed' where code in ('wine','white_wine','ginger','fish');
update public.ingredients set substitution_mode = 'interchangeable' where code in ('vegetable_oil','meat_broth','minced_meat','onion','common_tomato','wine_vinegar','red_wine');

-- 5) safety checks: a mode other than generic only makes sense on a card that has children
do $$
begin
  if exists (select 1 from public.ingredients p where p.substitution_mode <> 'generic'
             and not exists (select 1 from public.ingredients c where c.parent_id = p.id)) then
    raise exception 'a closed/interchangeable card has no children';
  end if;
  if exists (select 1 from public.ingredients where code is null) then
    raise exception 'ingredient without code';
  end if;
end $$;

