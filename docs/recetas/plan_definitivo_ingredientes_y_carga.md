# Plan definitivo: ingredientes, medidas, nombres y carga de recetas

Fecha: 2026-12-16 · Versión 1 · Sustituye a todas las propuestas anteriores de este hilo (diseño de carga v4, cierre, nombres y formato, modelo de ingredientes v1 y v2), que quedan como historia.

Solo diseño: aún no se ha tocado el repositorio ni la estructura de la base. Lo único hecho en la base hoy es borrar los datos de prueba, con tu permiso. La tabla de recetas está vacía.

Cómo leer este documento: la sección 1 recoge todo lo que has decidido, la 2 las tablas que quedan, la 3 la lógica (cómo trabajan juntas), la 4 el orden de ejecución y la 5 los avisos.

---

## 1. Decisiones cerradas (todas tuyas)

**Recetas y permisos**
- El administrador lo ve y lo puede cambiar todo. Ya está aplicado (migración 015).
- Las recetas de Sistema se publican al instante. El administrador puede pasar cualquier receta de privada a pública y al revés. Las recetas de usuarios son privadas hasta que exista el flujo de publicación.
- Cada receta guarda su idioma original, su autor original, su fuente, su licencia y sus metadatos.
- Los pasos son texto libre. Los traduce la IA y la traducción se aplica tal cual. El usuario elige su idioma y qué idiomas quiere ver; por defecto ve el suyo y, al abrir una receta, puede cambiar de idioma. Esto último se implementará más adelante.

**Ingredientes**
- Todo lo que no sean pasos va codificado y normalizado: ingredientes, cantidades, unidades, equivalencias, tamaños y preparaciones.
- Todo se cruza por ID. Además, cada ingrediente, unidad y categoría tiene un código legible fijo.
- Un nombre pertenece a un solo ingrediente en todo el catálogo. Si un nombre no está, la línea pasa a revisión para crear el ingrediente o añadir el nombre. Los ingredientes raros se deciden caso a caso.
- Cada ingrediente tiene varios nombres por idioma: principal, sinónimos y abreviaturas, cada uno en singular y plural.
- Hay ingredientes padre e hijo, por ejemplo Cebolla, con hijas Cebolla blanca y Cebolla roja. El padre puede tener un hijo por defecto (para Cebolla, Cebolla blanca). Tener el mismo padre no hace intercambiables a dos hermanos.
- Si falta un ingrediente («Cebolla roja»), se crea en el catálogo. Si lo propone un usuario, queda privado para él y va al administrador para aprobarlo.
- Open Food Facts es la fuente principal de propuestas: nombres, jerarquía, dietas y el código USDA para la nutrición y los pesos. Siempre propone y tú revisas; lo sospechoso pasa a dudoso.
- La alternativa de una línea es siempre otro ingrediente y se muestra como subtítulo pequeño. Va una por línea; si una línea trae varias, pasa a dudosa.

**Medidas**
- Cada ingrediente declara qué tipos de medida admite: el arroz, peso y medida casera; la cebolla, peso y piezas.
- Hay una calculadora de unidades: cada unidad guarda lo que vale y no hay tablas de pares. El resultado se redondea a un número bonito.
- Fracciones ¼, ½ y ¾ en tazas, cucharas y piezas.
- Taza 240 ml, cucharada 15 ml y cucharadita 5 ml, iguales en todo el mundo.
- En un rango se usa el mínimo.
- La unidad preferida depende de la cantidad: gramos por debajo de 1 kg y kilos a partir de ahí; cucharaditas por debajo de 15 ml, cucharadas hasta 60 ml y tazas a partir de ahí.
- Te valen las cifras de rango y redondeo propuestas, incluida la regla del 10 %.
- Más adelante, en la configuración, el usuario podrá elegir sistema métrico, imperial (libras en vez de kilos) o ambos (el imperial como alternativa).
- Una línea puede no llevar cantidad, pero solo si el ingrediente lo admite.

**Orden de carga**: primero se cargan los ingredientes que salen de las recetas cosechadas, para tener la base, y después las recetas completas.

---

## 2. Las tablas

Quedan **15 tablas**: las 14 de hoy más una nueva, `ingredient_names`. A continuación, solo lo que cambia. Los nombres técnicos van en inglés, como irán en la base.

### 2.1 `units`: la calculadora vive aquí

| Columna | Tipo | Qué guarda |
|---|---|---|
| `id` | uuid | ya existe |
| `code` | text, único | `gram`, `kilogram`, `milliliter`, `liter`, `teaspoon`, `tablespoon`, `cup`, `ounce`, `pound`, `fluid_ounce`, `pinch`, `unit`, `clove`, `leaf`… |
| `family` | text | `mass` (peso) · `volume` (volumen métrico o imperial) · `household` (medida casera) · `count` (piezas) · `informal` (pizca, chorrito, puñado) |
| `measure_system` | text | `metric` · `imperial` · `universal` |
| `dimension` | text | ya existe: `mass` o `volume` si la unidad tiene valor fijo; vacía en piezas |
| `to_base_factor` | numeric | cuánto vale en g o ml (kg = 1000, cup = 240, pound = 453.59). Vacío en piezas |
| `is_base` | boolean | ya existe (g y ml) |
| `allows_fractions` | boolean | true en tazas, cucharas y piezas |
| `preferred_min_base` / `preferred_max_base` | numeric | rango en el que la unidad es la preferida (g de 0 a 1000; kg desde 1000…) |
| `rounding_step` | numeric | 1, 5, 0.05 o 0.25 (cuartos) |
| `is_approximate` | boolean | true en las informales (pizca ≈ 0,3 ml) |

Se mantiene `name` como etiqueta interna. `unit_system` se retira en la limpieza final.

### 2.2 `ingredients`: la ficha

| Columna | Tipo | Qué guarda |
|---|---|---|
| `code` | text, único | `onion`, `white_onion`, `olive` (inglés, fijo para siempre) |
| `parent_id` | uuid → ingredients | padre (Cebolla blanca → Cebolla); admite varios niveles |
| `default_child_id` | uuid → ingredients | hijo por defecto del padre (Cebolla → Cebolla blanca), opcional |
| `children_satisfy_parent` | boolean, por defecto true | si una receta que pide el padre se cumple con cualquier hijo. El administrador lo pone en false cuando los hijos son demasiado distintos |
| `allowed_families` | text[] | subconjunto de `mass`, `volume`, `household`, `count`, `informal` |
| `density_g_per_ml` | numeric | obligatoria si la base es ml (para la nutrición) o si admite medida casera sin equivalencia propia |
| `can_omit_quantity` | boolean | sal, pimienta, agua, aceite para freír |
| `usda_fdc_id`, `off_id` | text | referencias a USDA y a Open Food Facts |
| `is_vegan`, `is_vegetarian` | boolean | preparadas, aún sin usar |
| `allergens` | text[] | preparada, aún sin usar |

Se mantienen `name` (nombre principal en español, como copia de lectura rápida), `category_id`, `base_unit` (g o ml), `is_key_default`, la nutrición, `default_unit_id` y `created_at`. **La nutrición pasa a ser siempre por 100 g**: hay que corregir los dos ingredientes en ml que existen hoy, Leche entera y Aceite de oliva. `external_db_id` se retira en la limpieza final.

### 2.3 `ingredient_categories`
Se añade `code` (`vegetables`, `dairy`…). Los nombres por idioma pasan a la tabla de nombres.

### 2.4 `ingredient_names` (nueva): nombres, plurales, sinónimos y traducciones

| Columna | Tipo | Qué guarda |
|---|---|---|
| `id` | uuid | |
| `ingredient_id` / `unit_id` / `category_id` | uuid | **exactamente uno** relleno (a quién pertenece) |
| `language` | text | código de idioma estándar (ver 3.1): `es`, `en`, `es-MX` |
| `name_kind` | text | `main` (principal) · `synonym` (sinónimo) · `abbreviation` (abreviatura) |
| `variant_no` | smallint | 0 el principal; 1, 2, 3… cada sinónimo o abreviatura |
| `plural_form` | text | `one` (singular) · `other` (plural): categorías estándar CLDR (ver 3.1) |
| `name` | text | «olivas» |
| `normalized_name` | text | «olivas» sin mayúsculas, tildes ni signos (función `kb_normalize_name`) |
| `gender` | text | `m` / `f` (para concordar «picada»); solo en idiomas con género |
| `origin` | text | `off`, `usda`, `ai`, `admin`, `user` |
| `is_reviewed` | boolean | revisado por el administrador |

Reglas que impone la base (no dependen de la buena voluntad):
- Una sola fila por casilla: (dueño, idioma, clase, variante, forma).
- **Un nombre normalizado no puede apuntar a dos dueños distintos**, en ningún idioma. Lo comprueba un disparador al guardar. Si «tomate» es igual en español y en portugués, se admite porque los dos apuntan al mismo ingrediente.
- Todo ingrediente del catálogo tiene al menos `es / main / 0 / one`.
- Lectura para usuarios con sesión; escritura solo del administrador.

### 2.5 `unit_conversions`: equivalencias propias del ingrediente
Se añaden `size_code` (vacío, `small`, `medium` o `large`), `source` (`usda`, `admin`…) y `source_ref` (el código USDA). La fila es única por (ingrediente, unidad, tamaño). Solo se usa para **piezas** (1 cebolla mediana = 110 g) y para **volumen → peso de sólidos** (1 taza de arroz = 185 g). Las que ya resuelve la calculadora se borran (cucharada y taza de aceite y de leche). Hoy no hay duplicados, así que la unicidad entra sin problema.

### 2.6 `recipes`
Se añaden `original_language` (código estándar; obligatorio cuando el origen es Sistema o Administrador), `original_author`, `source_key` (único, para no cargar dos veces la misma receta de la misma fuente) y `metadata` (JSON: todo lo demás de la cosecha).

### 2.7 `recipe_ingredients`: la línea por piezas

| Columna | Qué guarda | Ejemplo |
|---|---|---|
| `ingredient_id` / `user_ingredient_id` | ya existen (uno de los dos) | Cebolla |
| `quantity` | **opcional**: la cantidad o el mínimo del rango | 2 |
| `quantity_max` | máximo del rango | 3 |
| `unit_id` | **opcional**: vacía en piezas («2 cebollas» usa la unidad `unit`) y en líneas sin cantidad | — |
| `size_code` | código de tamaño | `large` |
| `preparation_codes` | lista de códigos | `{chopped, finely}` |
| `state_code` | código de estado | `room_temperature` |
| `variety_text` | variedad no distintiva, texto | Chardonnay |
| `is_optional` | ingrediente opcional | false |
| `alt_ingredient_id`, `alt_quantity`, `alt_unit_id` | la alternativa | Chalota, 3 |
| `section` | sección en el idioma original | Para la masa |
| `original_text` | la línea tal como venía | «1 cebolla grande, picada finamente (o 3 chalotas)» |
| `is_key`, `notes`, `sort_order` | ya existen | |

Reglas de la base: sin cantidad no hay unidad; el máximo es mayor o igual que el mínimo; los códigos tienen forma `^[a-z_]+$`. Las listas de códigos válidos (tamaños, preparaciones, estados) viven en el código de la app y en el cargador, con sus traducciones y formas («picado/picada/picados/picadas»).

**Cambio frente a la v2**: las medidas alternativas («(185 g · 1 taza)») **no se guardan**: se calculan siempre (ver 3.4). Las que traiga la receta original sirven al cargador para comprobar: si la receta dice «1 taza (200 g)» de arroz y nuestra equivalencia dice 185 g, la diferencia está dentro del 15 % y se da por buena; si es mayor, la línea pasa a dudosa.

### 2.8 Otras
- `recipe_steps`: unicidad (receta, número de paso).
- `shopping_list_items`: `needed_quantity` opcional (para «sal»).
- `translations`: se añaden `is_machine`, `is_reviewed`, `source_hash` (huella del texto original) y `created_at`. Un disparador borra las traducciones de recetas, pasos y secciones cuando se borran.
- `pantry_items`, `library`, `cooking_history`, `admins`, `user_ingredients`: sin cambios de columnas.

### 2.9 Cómo se relacionan

```
ingredient_categories ◄── ingredients ──► (parent_id, default_child_id) ingredients
        ▲                   ▲   ▲   ▲
        │                   │   │   └── unit_conversions ──► units
        └──── ingredient_names ──┘   │                         ▲
                (también ──► units)  │                         │
recipes ──► recipe_ingredients ──────┘ (ingredient_id, alt_ingredient_id) ──► units
   │    └─► recipe_steps
   └──────► translations (title, steps, sections)
pantry_items ──► ingredients / user_ingredients, units
shopping_list_items ──► ingredients
user_ingredients ──(al aprobar)──► ingredients + su nombre como sinónimo
```

---

## 3. La lógica

### 3.1 Idioma y plural: el sistema de códigos
Tu idea (`es_si`, `es_pl`) es correcta en el fondo. El estándar que usan Android, iPhone y las librerías de idiomas de la web separa dos cosas:
- **Idioma**: código BCP 47, que es el ISO 639-1 en minúsculas con región opcional (`es`, `en`, `pt`, `es-MX`). Se usa igual en todas partes: nombres, traducciones, idioma de la receta y preferencia del usuario.
- **Forma de número**: categorías CLDR, `one` (singular) y `other` (plural). Hay idiomas con más formas (`few`, `many`) y el diseño los admite sin cambiar nada.

Equivalencia con tu idea: `es_si` = `es` + `one`; `es_pl` = `es` + `other`; `en_pl` = `en` + `other`.

**Qué forma se usa al mostrar** (regla de cocina, igual en español y en inglés): cantidad de 1 o menos, singular («½ cebolla», «1 taza»); más de 1, plural («1½ cebollas», «2 tazas»). Si la línea lleva unidad, concuerda la unidad, y el ingrediente va en plural solo si se cuenta («200 g de champiñones», pero «200 g de harina»). Se cuenta si admite `count`.

### 3.2 Cómo se rellena una línea de ingrediente al cargar
El cargador recibe cada receta cosechada (formato 1.3, ver 4) y hace, línea a línea:

1. **Idioma de la receta**: el de la fuente (Directo al Paladar `es`, TheMealDB `en`…), comprobado con un detector. Si no coinciden, la receta pasa a dudosa.
2. **Piezas**: la cosecha ya entrega cantidad (o rango), texto de unidad, texto del nombre, tamaño, preparación, estado, opcional, alternativa y sección.
3. **Nombre → ingrediente**: se normaliza el texto (`kb_normalize_name`: minúsculas, sin tildes, sin signos, espacios simples; la ñ se conserva) y se busca en `ingredient_names` entre los nombres de ingredientes:
   - Encontrado → se guarda el `ingredient_id`. La forma encontrada (singular o plural) no se guarda: la app la vuelve a elegir al mostrar.
   - Encontrado pero en otro idioma que la receta (y ese nombre no existe en el idioma de la receta) → **dudosa**.
   - No encontrado → estado **falta ingrediente** (va al censo para crearlo o añadir el nombre). Nunca se adivina.
4. **Unidad**: igual, en los nombres de unidades («cdas.», «tbsp», «tazas»). Sin unidad y con número → `unit` (pieza). No encontrada → **dudosa**.
5. **¿Admite esa medida?** Si la familia de la unidad no está en `allowed_families` del ingrediente («2 unidades de arroz») → **dudosa**.
6. **Cantidad**: vacía solo si `can_omit_quantity`; si no → **dudosa**. Rango → `quantity` = mínimo, `quantity_max` = máximo.
7. **¿Se puede llevar a la base?** Se intenta la calculadora (3.3). Si no hay forma → estado **falta dato** (falta un peso por pieza o una densidad).
8. **Medidas que trae la receta**: se comparan con las calculadas; diferencia mayor del 15 % → **dudosa**.
9. **Alternativa**: debe ser un ingrediente encontrado por el paso 3; si hay dos o más → **dudosa**.
10. **Códigos**: tamaño, preparación y estado, solo de las listas cerradas; un texto que no encaja → **dudosa**.

Una receta solo se carga si **todas** sus líneas quedan resueltas (estado **lista**). Si no, se queda fuera, con el motivo, hasta resolverlo. Estados: los de la decisión D-084 (lista, falta ingrediente, falta decisión, apartada), donde «falta decisión» es la línea dudosa, más uno nuevo: **falta dato** (el ingrediente existe pero le falta un peso o una densidad).

### 3.3 La calculadora: llevar cualquier medida a la base
La receta se guarda **tal como viene** (2 cebollas, 1 taza), y toda la app la **lee en su unidad base** (g o ml) mediante la calculadora. Por qué no se guarda ya convertida: si mañana corregimos que una cebolla mediana pesa 120 g y no 110, todas las recetas se corrigen solas; si guardáramos «220 g», habría que rehacerlas una a una.

Función `kb_convert_to_base(ingrediente, cantidad, unidad, tamaño)`, en este orden:
1. La unidad es la base del ingrediente → tal cual.
2. Hay equivalencia propia del ingrediente para esa unidad y ese tamaño (o sin tamaño si no hay una del tamaño) → cantidad × factor.
3. La unidad tiene factor fijo y es de la misma dimensión que la base (kg para un ingrediente en g) → cantidad × factor.
4. La unidad tiene factor fijo de la otra dimensión y el ingrediente tiene densidad → cantidad × factor × densidad (de ml a g) o ÷ densidad (de g a ml).
5. Nada de lo anterior → se repite con los datos del **padre** si es un hijo, o del **hijo por defecto** si es un padre.
6. Sigue sin haber forma → vacío («sin conversión»).

Las «unidades» (piezas) nunca son la base. Se cuentan y se muestran, pero el cálculo se hace en gramos con el peso medio por pieza. Así se mantiene la regla de oro de g/ml.

### 3.4 Cómo se muestra una cantidad (tu apartado)
Datos de entrada: la línea, la ficha del ingrediente, las raciones elegidas y la preferencia de sistema del usuario: `metric` (por defecto), `imperial` o `both`. La preferencia llegará con la configuración.

1. **Escalar**: cantidad × raciones elegidas ÷ raciones de la receta.
2. **A la base** con la calculadora.
3. **Medida principal**:
   - La línea original era de piezas → piezas («2 cebollas»).
   - Era de medida casera → medida casera («1 taza»).
   - Era de peso o volumen → peso o volumen en el sistema del usuario (`imperial` → libras y onzas).
   - Dentro de esa familia se elige la unidad cuyo rango preferido contiene la cantidad (750 g → g; 1.250 g → kg) y se redondea según esa unidad. Si el redondeo a cuartos se desvía más de un 10 %, se baja a la unidad menor.
4. **Medidas alternativas entre paréntesis**: una por cada otra familia que admita el ingrediente (las informales nunca), en este orden: peso o volumen, medida casera, piezas. Si el usuario eligió `both`, se añade la imperial. Una alternativa que no se puede calcular o que se desvía más de un 10 % al redondear no se muestra.
5. **Sin cantidad**: «Sal, al gusto».
6. **Frase**: cantidad, unidad, nombre en singular o plural (3.1), tamaño, variedad, alternativas entre paréntesis y, tras una coma, preparación y estado concordados en género y número. Subtítulo pequeño: «o 3 chalotas».

Ejemplos con sistema métrico:

| Línea guardada | Admite | Se ve |
|---|---|---|
| 2 · pieza · Cebolla · grande · picada | peso, piezas | 2 cebollas grandes (300 g), picadas |
| 1 · taza · Arroz | peso, casera | 1 taza de arroz (185 g) |
| 500 · g · Harina | peso, casera | 500 g de harina (4 tazas) |
| 1250 · g · Patata | peso, piezas | 1,25 kg de patatas (6¼ patatas) |
| 10 · ml · Aceite | volumen, casera | 10 ml de aceite (2 cucharaditas) |
| (sin cantidad) · Sal | peso, casera, informal | Sal, al gusto |

Con `both`, «500 g de harina (4 tazas · 1 lb)». Con `imperial`, «1 lb de harina (4 tazas)». Las cifras de la tabla son ilustrativas: las reales saldrán de USDA.

### 3.5 El semáforo (motor)
Cambios en el motor, en una sola decisión y una sola migración:
1. **Calculadora** (3.3) en lugar de la conversión actual, que no sabe que 1 kg son 1.000 g.
2. **Despensa sumada**: hoy el motor coge **solo la primera fila** de la despensa que encuentra. Si tienes arroz en la despensa y en la nevera, solo cuenta una. **Esto corrige algo que te dije mal antes** (que ya sumaba): pasará a sumar todas las filas, convertidas a la base.
3. **Padre e hijos**: si la línea pide un padre y `children_satisfy_parent` está activo, cuentan el padre y todos sus descendientes de la despensa, sumados. Si la línea pide un hijo, solo cuenta ese hijo: ni el padre ni los hermanos.
4. **Sin cantidad**: la línea se cumple si el ingrediente está en la despensa, en cualquier cantidad.
5. **Rango**: se usa el mínimo.
6. **Opcionales**: no cuentan para el color.
7. **Alternativas**: de momento no cuentan, como recomendé y aceptaste. Se pueden añadir más adelante.

Los ingredientes en cuarentena siguen como hoy: solo se comparan si receta y despensa usan su unidad base.

### 3.6 Lista de la compra, despensa y cocinar
- **Lista**: lo que falta se guarda en la base y se muestra con la unidad preferida en métrico. Una línea sin cantidad se apunta sin cantidad. Si falta un padre, se apunta el padre.
- **Despensa**: guarda lo que escribes. Al añadir, la app ofrece solo las unidades de las familias que admite el ingrediente. Si eliges un padre que tiene hijo por defecto, la app te sugiere el hijo.
- **Cocinar** (descontar de la despensa): convierte con la calculadora. Las líneas sin cantidad no descuentan nada. Si había varias filas, descuenta primero de la más antigua.

### 3.7 Ingredientes nuevos de usuarios
1. El usuario escribe un nombre que no existe → se crea en `user_ingredients`, privado para él y pendiente.
2. Se avisa al administrador.
3. El administrador puede **crear** un ingrediente con ficha completa, **fusionarlo** con uno que ya existe (el nombre del usuario se añade como sinónimo y sus recetas y despensa pasan al ingrediente del catálogo) o **rechazarlo**.
4. Al aprobar o fusionar, se recalcula el aviso de «ingredientes pendientes» de las recetas afectadas (deuda técnica que ya teníamos anotada).

### 3.8 Traducción de los pasos
- Por lotes, con IA, para cada receta y cada idioma activo: título, pasos y secciones → `translations` con `is_machine = true` y la huella del original.
- Si cambia el original, la huella deja de coincidir y se retraduce en el siguiente lote.
- Al mostrar: idioma del usuario → idioma original. Aviso «Traducido automáticamente» y botón «Ver original».
- Va después de la carga; no la bloquea.

---

## 4. Orden de ejecución

Cada paso que toca la base real necesita tu permiso expreso para ese paso. Te lo pediré con una frase concreta, por ejemplo «aplica la 016».

| # | Paso | Dónde | Necesita |
|---|---|---|---|
| 1 | **Documentos**: Doc 2 (tablas), Doc 4 (decisiones nuevas, que actualizan D-080 a D-084), Doc 3 (cómo se ve la línea) y el plan | repo, PR | tu OK a este plan |
| 2 | **Migración 016, estructura**: todo lo de la sección 2, solo añadiendo (columnas nuevas, tabla de nombres, `kb_normalize_name`, disparadores, permisos). No toca el motor. Probada antes en una base local | repo + Supabase | «aplica la 016» |
| 3 | **Censo de ingredientes y unidades** de las 891 recetas cosechadas: nombres distintos con frecuencia, idioma y ejemplos | tu PC (solo lectura) | nada |
| 4 | **Propuesta del catálogo**: cruce con Open Food Facts (padre, nombres es/en en singular y plural, sinónimos, categoría, familias, sin cantidad) y USDA (nutrición por 100 g, densidad, pesos por pieza y por taza). Lo sospechoso, a dudoso | tu PC + nube | descargar USDA desde tu PC (su web no está permitida aquí) |
| 5 | **Revisión**: pantalla de revisión con cada ingrediente, sus nombres y sus datos; tú aceptas o corriges | artefacto | tus respuestas |
| 6 | **Migraciones 017 y 018, datos**: unidades (códigos, factores, rangos y nombres) y catálogo de ingredientes revisado; se corrigen Leche y Aceite y se quitan equivalencias sobrantes | Supabase | «aplica la 017», «aplica la 018» |
| 7 | **Cambios en la app** (rama aparte): mostrar líneas (3.4), unidades ofrecidas según la ficha, nutrición calculada en el servidor (hoy se hace en el móvil con un atajo que dejará de valer), lista y cocinar sin cantidad, búsqueda por sinónimos y quitar las búsquedas de unidades por nombre («gramo»), que hoy incumplen la regla de oro | repo | nada (te enseño capturas) |
| 8 | **Migración 020, motor** (3.5), con pruebas automáticas de todos los casos | repo + Supabase, **en versión estable** | tu decisión de versión + «aplica la 020» |
| 9 | **Cosecha formato 1.3**: que la cosecha entregue las piezas nuevas. Es el hilo 2 (gran tanda) | PC | tu orden de lanzar |
| 10 | **Cargador** (3.2) y **piloto de 30 recetas**, revisadas en la app | PC + Supabase | «carga el piloto» |
| 11 | **Carga completa** (hilo 3), por lotes | Supabase | «carga el lote…» |
| 12 | **Migración 021, limpieza**: se retiran `external_db_id` y `unit_system` | Supabase, en versión estable | «aplica la 020» |
| 13 | **Traducción de pasos** por lotes | nube | tu orden |

El paso 7 y el 8 pueden ir a la vez que el 3 al 6. La carga de recetas (10 y 11) no empieza hasta que estén hechos el 6, el 7 y el 8.

---

## 5. Avisos

1. **Las «unidades» como base**: me pediste leer la receta en una unidad base «tipo gramos o unidades». La regla de oro del proyecto (decisiones D-032 y D-033) dice que la base es siempre g o ml. El plan la respeta: las piezas se muestran y se cuentan, pero se calculan en gramos con su peso medio. El resultado que ves es el mismo. Si quieres que las piezas sean base de verdad, habría que cambiar esa decisión, y no lo recomiendo: el semáforo no podría comparar «2 cebollas» con «300 g de cebolla».
2. **Corrección**: te dije que el semáforo ya sumaba la despensa repetida. No es así: coge solo una fila. Queda corregido en el paso 8.
3. **Medidas alternativas**: en la v2 decía que se guardaban. Ahora se calculan siempre y las de la receta original solo sirven para comprobar. Se muestran todas igualmente.
4. **La app actual** busca unidades por su nombre («gramo», «mililitro») y calcula la nutrición en el móvil leyendo las equivalencias directamente. Con la calculadora eso daría cifras mal, así que el paso 7 es obligatorio antes de cargar recetas.
5. **Nutrición por 100 g**: hoy dice «por 100 de la unidad base». Solo hay dos ingredientes en ml (Leche y Aceite) y se corrigen en el paso 6.
6. **El motor está congelado**: el paso 8 solo se aplica en una versión estable (`develop` → `main`), con la decisión registrada en el Doc 4.
7. **Preferencia de idioma y de sistema de medidas**: hoy no hay dónde guardarlas (no existe tabla de perfil). Se añadirán con la configuración. Mientras tanto, la app usa español y sistema métrico.
