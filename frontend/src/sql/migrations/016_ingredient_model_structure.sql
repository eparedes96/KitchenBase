-- KitchenBase — Migration 016
-- Structure for the recipe-load design: unit calculator columns, ingredient
-- card (codes, parent/child, allowed measure families, density), names table
-- (singular/plural, synonyms, translations), recipe metadata and
-- piece-by-piece ingredient lines. Decisions D-085 to D-091.
--
-- What this migration does (ADDITIVE ONLY)
-- ----------------------------------------
--   1. units                 code, family, measure_system, to_base_factor,
--                            allows_fractions, preferred range, rounding.
--   2. ingredient_categories code.
--   3. ingredients           code, parent/child, allowed families, density,
--                            can_omit_quantity, USDA / Open Food Facts refs,
--                            diet flags. Parent cycles are rejected.
--   4. ingredient_names      NEW table: names of ingredients, units and
--                            categories per language, with kind (main,
--                            synonym, abbreviation), variant number and
--                            plural form. A normalized name cannot point to
--                            two different owners of the same type.
--   5. unit_conversions      size_code, source, source_ref + uniqueness.
--   6. recipes               original_language, original_author, source_key,
--                            metadata.
--   7. recipe_ingredients    quantity/unit optional; range, size,
--                            preparation, state, variety, optional flag,
--                            alternative ingredient, section, original text.
--   8. recipe_steps          unique (recipe_id, step_number).
--   9. shopping_list_items   needed_quantity optional.
--  10. translations          is_machine, is_reviewed, source_hash,
--                            created_at + cleanup when the original is
--                            deleted.
--
-- What it does NOT do
-- -------------------
--   * It does NOT change the semáforo engine (frozen). Lines without
--     quantity are only allowed by the table; the engine change comes in a
--     later release migration.
--   * It does NOT insert or change any catalog data (units factors, codes,
--     ingredient fields): that is migration 017/018 after Enrique's review.
--   * It does NOT drop anything (external_db_id and units.unit_system stay
--     until the cleanup migration).
--
-- Idempotent: safe to run more than once.

-- ---------------------------------------------------------------------
-- 0) Name normalization (single source of truth for matching names)
-- ---------------------------------------------------------------------
-- Lowercase, strip accents (the letter ñ is kept), turn punctuation into
-- spaces, collapse spaces, trim. Pure translate()/regexp so it is IMMUTABLE
-- and needs no extension.
create or replace function public.kb_normalize_name(p_name text)
returns text
language sql
immutable
set search_path = public
as $$
  select trim(regexp_replace(
           regexp_replace(
             translate(
               lower(coalesce(p_name, '')),
               'áàäâãåéèëêíìïîóòöôõúùüûýÿçšž',
               'aaaaaaeeeeiiiiooooouuuuyycsz'
             ),
             '[^[:alnum:][:space:]]', ' ', 'g'
           ),
           '\s+', ' ', 'g'
         ));
$$;

grant execute on function public.kb_normalize_name(text) to authenticated;

-- ---------------------------------------------------------------------
-- 1) units: the calculator lives here
-- ---------------------------------------------------------------------
alter table public.units
  add column if not exists code                text,
  add column if not exists family              text,
  add column if not exists measure_system      text,
  add column if not exists to_base_factor      numeric(14,6),
  add column if not exists allows_fractions    boolean not null default false,
  add column if not exists preferred_min_base  numeric(14,4),
  add column if not exists preferred_max_base  numeric(14,4),
  add column if not exists rounding_step       numeric(10,4),
  add column if not exists is_approximate      boolean not null default false;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'units_family_check') then
    alter table public.units add constraint units_family_check
      check (family is null or family in ('mass','volume','household','count','informal'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'units_measure_system_check') then
    alter table public.units add constraint units_measure_system_check
      check (measure_system is null or measure_system in ('metric','imperial','universal'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'units_code_format_check') then
    alter table public.units add constraint units_code_format_check
      check (code is null or code ~ '^[a-z][a-z0-9_]*$');
  end if;
  if not exists (select 1 from pg_constraint where conname = 'units_factor_positive_check') then
    alter table public.units add constraint units_factor_positive_check
      check (to_base_factor is null or to_base_factor > 0);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'units_preferred_range_check') then
    alter table public.units add constraint units_preferred_range_check
      check (
        preferred_min_base is null or preferred_max_base is null
        or preferred_max_base > preferred_min_base
      );
  end if;
end$$;

create unique index if not exists uq_units_code on public.units (code) where code is not null;

-- ---------------------------------------------------------------------
-- 2) ingredient_categories: code
-- ---------------------------------------------------------------------
alter table public.ingredient_categories
  add column if not exists code text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'ingredient_categories_code_format_check') then
    alter table public.ingredient_categories add constraint ingredient_categories_code_format_check
      check (code is null or code ~ '^[a-z][a-z0-9_]*$');
  end if;
end$$;

create unique index if not exists uq_ingredient_categories_code
  on public.ingredient_categories (code) where code is not null;

-- ---------------------------------------------------------------------
-- 3) ingredients: the card
-- ---------------------------------------------------------------------
alter table public.ingredients
  add column if not exists code                     text,
  add column if not exists parent_id                uuid references public.ingredients(id) on delete set null,
  add column if not exists default_child_id         uuid references public.ingredients(id) on delete set null,
  add column if not exists children_satisfy_parent  boolean not null default true,
  add column if not exists allowed_families         text[],
  add column if not exists density_g_per_ml         numeric(8,4),
  add column if not exists can_omit_quantity        boolean not null default false,
  add column if not exists usda_fdc_id              text,
  add column if not exists off_id                   text,
  add column if not exists is_vegan                 boolean,
  add column if not exists is_vegetarian            boolean,
  add column if not exists allergens                text[];

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'ingredients_code_format_check') then
    alter table public.ingredients add constraint ingredients_code_format_check
      check (code is null or code ~ '^[a-z][a-z0-9_]*$');
  end if;
  if not exists (select 1 from pg_constraint where conname = 'ingredients_allowed_families_check') then
    alter table public.ingredients add constraint ingredients_allowed_families_check
      check (
        allowed_families is null
        or allowed_families <@ array['mass','volume','household','count','informal']::text[]
      );
  end if;
  if not exists (select 1 from pg_constraint where conname = 'ingredients_density_positive_check') then
    alter table public.ingredients add constraint ingredients_density_positive_check
      check (density_g_per_ml is null or density_g_per_ml > 0);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'ingredients_parent_not_self_check') then
    alter table public.ingredients add constraint ingredients_parent_not_self_check
      check (parent_id is null or parent_id <> id);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'ingredients_default_child_not_self_check') then
    alter table public.ingredients add constraint ingredients_default_child_not_self_check
      check (default_child_id is null or default_child_id <> id);
  end if;
end$$;

create unique index if not exists uq_ingredients_code on public.ingredients (code) where code is not null;
create index if not exists idx_ingredients_parent on public.ingredients (parent_id) where parent_id is not null;

-- Parent/child integrity: no cycles; the default child must be a descendant
-- (direct child) of the ingredient that names it.
create or replace function public.kb_check_ingredient_hierarchy()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  v_cursor uuid;
  v_depth  integer := 0;
begin
  if new.parent_id is not null then
    v_cursor := new.parent_id;
    while v_cursor is not null loop
      if v_cursor = new.id then
        raise exception 'ingredient hierarchy cycle: % cannot be its own ancestor', new.id
          using errcode = '23514';
      end if;
      v_depth := v_depth + 1;
      if v_depth > 10 then
        raise exception 'ingredient hierarchy too deep (more than 10 levels) at %', new.id
          using errcode = '23514';
      end if;
      select parent_id into v_cursor from public.ingredients where id = v_cursor;
    end loop;
  end if;
  if new.default_child_id is not null then
    if not exists (
      select 1 from public.ingredients c
      where c.id = new.default_child_id and c.parent_id = new.id
    ) then
      raise exception 'default_child_id must be a direct child of the ingredient'
        using errcode = '23514';
    end if;
  end if;
  return new;
end$$;

drop trigger if exists trg_ingredients_hierarchy on public.ingredients;
create trigger trg_ingredients_hierarchy
  before insert or update of parent_id, default_child_id on public.ingredients
  for each row execute function public.kb_check_ingredient_hierarchy();

-- ---------------------------------------------------------------------
-- 4) ingredient_names: names, plurals, synonyms, translations
-- ---------------------------------------------------------------------
create table if not exists public.ingredient_names (
  id               uuid primary key default gen_random_uuid(),
  ingredient_id    uuid references public.ingredients(id) on delete cascade,
  unit_id          uuid references public.units(id) on delete cascade,
  category_id      uuid references public.ingredient_categories(id) on delete cascade,
  language         text not null,
  name_kind        text not null,
  variant_no       smallint not null default 0,
  plural_form      text not null,
  name             text not null,
  normalized_name  text not null,
  gender           text,
  origin           text not null default 'admin',
  is_reviewed      boolean not null default false,
  created_at       timestamptz not null default now(),
  constraint ingredient_names_one_owner check (
    (ingredient_id is not null)::int
    + (unit_id is not null)::int
    + (category_id is not null)::int = 1
  ),
  constraint ingredient_names_language_check
    check (language ~ '^[a-z]{2,3}(-[A-Z]{2})?$'),
  constraint ingredient_names_kind_check
    check (name_kind in ('main','synonym','abbreviation')),
  constraint ingredient_names_plural_form_check
    check (plural_form in ('zero','one','two','few','many','other')),
  constraint ingredient_names_variant_check
    check ((name_kind = 'main' and variant_no = 0) or (name_kind <> 'main' and variant_no >= 1)),
  constraint ingredient_names_gender_check
    check (gender is null or gender in ('m','f','n')),
  constraint ingredient_names_origin_check
    check (origin in ('off','usda','ai','admin','user')),
  constraint ingredient_names_not_blank_check
    check (length(trim(name)) > 0 and length(normalized_name) > 0)
);

-- One row per slot: (owner, language, kind, variant, plural form).
create unique index if not exists uq_ingredient_names_slot
  on public.ingredient_names (
    coalesce(ingredient_id, unit_id, category_id),
    language, name_kind, variant_no, plural_form
  );
create index if not exists idx_ingredient_names_normalized
  on public.ingredient_names (normalized_name);
create index if not exists idx_ingredient_names_ingredient
  on public.ingredient_names (ingredient_id) where ingredient_id is not null;
create index if not exists idx_ingredient_names_unit
  on public.ingredient_names (unit_id) where unit_id is not null;
create index if not exists idx_ingredient_names_category
  on public.ingredient_names (category_id) where category_id is not null;

-- Normalize on write and enforce: one normalized name belongs to ONE owner
-- among owners of the same type (ingredient, unit or category). The same
-- owner may repeat a name (same text in two languages, or singular equal to
-- plural). An advisory lock serializes concurrent writers of the same name.
create or replace function public.kb_check_ingredient_name()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  v_owner uuid := coalesce(new.ingredient_id, new.unit_id, new.category_id);
  v_clash uuid;
begin
  new.normalized_name := public.kb_normalize_name(new.name);
  if new.normalized_name = '' then
    raise exception 'name has no usable characters: %', new.name using errcode = '23514';
  end if;

  perform pg_advisory_xact_lock(hashtext('kb_name:' || new.normalized_name));

  if new.ingredient_id is not null then
    select n.ingredient_id into v_clash
    from public.ingredient_names n
    where n.normalized_name = new.normalized_name
      and n.ingredient_id is not null
      and n.ingredient_id <> new.ingredient_id
      and n.id <> new.id
    limit 1;
  elsif new.unit_id is not null then
    select n.unit_id into v_clash
    from public.ingredient_names n
    where n.normalized_name = new.normalized_name
      and n.unit_id is not null
      and n.unit_id <> new.unit_id
      and n.id <> new.id
    limit 1;
  else
    select n.category_id into v_clash
    from public.ingredient_names n
    where n.normalized_name = new.normalized_name
      and n.category_id is not null
      and n.category_id <> new.category_id
      and n.id <> new.id
    limit 1;
  end if;

  if v_clash is not null then
    raise exception 'name "%" already belongs to another record (%)', new.name, v_clash
      using errcode = '23505';
  end if;
  return new;
end$$;

drop trigger if exists trg_ingredient_names_check on public.ingredient_names;
create trigger trg_ingredient_names_check
  before insert or update on public.ingredient_names
  for each row execute function public.kb_check_ingredient_name();

alter table public.ingredient_names enable row level security;

-- Table privileges for logged-in users; row access is decided by the policies
-- below (read for everyone, write only for admins).
grant select, insert, update, delete on public.ingredient_names to authenticated;

drop policy if exists catalog_ingredient_names_select on public.ingredient_names;
create policy catalog_ingredient_names_select
  on public.ingredient_names
  as permissive
  for select
  to authenticated
  using (true);

drop policy if exists ingredient_names_admin_all on public.ingredient_names;
create policy ingredient_names_admin_all
  on public.ingredient_names
  as permissive
  for all
  to authenticated
  using (public.is_admin())
  with check (public.is_admin());

-- ---------------------------------------------------------------------
-- 5) unit_conversions: size, source, uniqueness
-- ---------------------------------------------------------------------
alter table public.unit_conversions
  add column if not exists size_code   text,
  add column if not exists source      text,
  add column if not exists source_ref  text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'unit_conversions_size_check') then
    alter table public.unit_conversions add constraint unit_conversions_size_check
      check (size_code is null or size_code in ('small','medium','large'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'unit_conversions_source_check') then
    alter table public.unit_conversions add constraint unit_conversions_source_check
      check (source is null or source in ('usda','off','admin','user'));
  end if;
end$$;

create unique index if not exists uq_unit_conversions_ingredient_unit_size
  on public.unit_conversions (ingredient_id, unit_id, coalesce(size_code, ''));

-- ---------------------------------------------------------------------
-- 6) recipes: language, author, source key, metadata
-- ---------------------------------------------------------------------
alter table public.recipes
  add column if not exists original_language  text,
  add column if not exists original_author    text,
  add column if not exists source_key         text,
  add column if not exists metadata           jsonb not null default '{}'::jsonb;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'recipes_original_language_check') then
    alter table public.recipes add constraint recipes_original_language_check
      check (original_language is null or original_language ~ '^[a-z]{2,3}(-[A-Z]{2})?$');
  end if;
  -- Recipes loaded by the system or the admin must say their language.
  if not exists (select 1 from pg_constraint where conname = 'recipes_language_required_check') then
    alter table public.recipes add constraint recipes_language_required_check
      check (origin = 'user' or original_language is not null) not valid;
  end if;
end$$;

create unique index if not exists uq_recipes_source_key
  on public.recipes (source_key) where source_key is not null;

-- ---------------------------------------------------------------------
-- 7) recipe_ingredients: the line, piece by piece
-- ---------------------------------------------------------------------
alter table public.recipe_ingredients
  alter column quantity drop not null,
  alter column unit_id  drop not null;

alter table public.recipe_ingredients
  add column if not exists quantity_max      numeric(10,4),
  add column if not exists size_code         text,
  add column if not exists preparation_codes text[],
  add column if not exists state_code        text,
  add column if not exists variety_text      text,
  add column if not exists is_optional       boolean not null default false,
  add column if not exists alt_ingredient_id uuid references public.ingredients(id),
  add column if not exists alt_quantity      numeric(10,4),
  add column if not exists alt_unit_id       uuid references public.units(id),
  add column if not exists section           text,
  add column if not exists original_text     text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'recipe_ingredients_unit_needs_quantity_check') then
    alter table public.recipe_ingredients add constraint recipe_ingredients_unit_needs_quantity_check
      check (quantity is not null or unit_id is null);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'recipe_ingredients_range_check') then
    alter table public.recipe_ingredients add constraint recipe_ingredients_range_check
      check (quantity_max is null or (quantity is not null and quantity_max >= quantity));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'recipe_ingredients_size_check') then
    alter table public.recipe_ingredients add constraint recipe_ingredients_size_check
      check (size_code is null or size_code in ('small','medium','large'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'recipe_ingredients_codes_format_check') then
    alter table public.recipe_ingredients add constraint recipe_ingredients_codes_format_check
      check (
        (state_code is null or state_code ~ '^[a-z][a-z0-9_]*$')
        and (preparation_codes is null
             or array_to_string(preparation_codes, ',') ~ '^[a-z][a-z0-9_,]*$')
      );
  end if;
  if not exists (select 1 from pg_constraint where conname = 'recipe_ingredients_alt_check') then
    alter table public.recipe_ingredients add constraint recipe_ingredients_alt_check
      check (
        (alt_ingredient_id is not null or (alt_quantity is null and alt_unit_id is null))
        and (alt_quantity is not null or alt_unit_id is null)
        and (user_ingredient_id is null or alt_ingredient_id is null)
      );
  end if;
end$$;

-- ---------------------------------------------------------------------
-- 8) recipe_steps: one step number per recipe
-- ---------------------------------------------------------------------
create unique index if not exists uq_recipe_steps_recipe_number
  on public.recipe_steps (recipe_id, step_number);

-- ---------------------------------------------------------------------
-- 9) shopping_list_items: quantity optional ("salt")
-- ---------------------------------------------------------------------
alter table public.shopping_list_items
  alter column needed_quantity drop not null;

-- ---------------------------------------------------------------------
-- 10) translations: machine flag, review flag, source hash, cleanup
-- ---------------------------------------------------------------------
alter table public.translations
  add column if not exists is_machine   boolean not null default false,
  add column if not exists is_reviewed  boolean not null default false,
  add column if not exists source_hash  text,
  add column if not exists created_at   timestamptz not null default now();

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'translations_language_check') then
    alter table public.translations add constraint translations_language_check
      check (language ~ '^[a-z]{2,3}(-[A-Z]{2})?$') not valid;
  end if;
end$$;

-- When a recipe, a step or an ingredient line is deleted, its translations
-- go with it. SECURITY DEFINER because ordinary users cannot write the
-- (read-only) translations table.
create or replace function public.kb_delete_translations()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  delete from public.translations
  where table_name = tg_table_name and record_id = old.id;
  return old;
end$$;

revoke all on function public.kb_delete_translations() from public;
revoke all on function public.kb_delete_translations() from anon;

drop trigger if exists trg_recipes_delete_translations on public.recipes;
create trigger trg_recipes_delete_translations
  after delete on public.recipes
  for each row execute function public.kb_delete_translations();

drop trigger if exists trg_recipe_steps_delete_translations on public.recipe_steps;
create trigger trg_recipe_steps_delete_translations
  after delete on public.recipe_steps
  for each row execute function public.kb_delete_translations();

drop trigger if exists trg_recipe_ingredients_delete_translations on public.recipe_ingredients;
create trigger trg_recipe_ingredients_delete_translations
  after delete on public.recipe_ingredients
  for each row execute function public.kb_delete_translations();
