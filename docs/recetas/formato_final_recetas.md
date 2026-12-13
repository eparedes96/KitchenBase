# Formato final de recetas: inventario, propuesta y plan de transformación

Fecha: 2026-12-03. Es una **propuesta**: no se ha tocado Supabase, ni el Documento 2 ni el Documento 4.

Analogía para todo el documento: las 7 fuentes son 7 proveedores que nos mandan la compra en cajas distintas. El **formato final** es el almacén: una estantería con huecos fijos. El **traductor** es la persona que desempaqueta cada caja y coloca cada cosa en su hueco, y deja un cartel en lo que no sabe dónde va.

---

## 1. Inventario: qué trae cada fuente

Se revisaron los 35 ficheros extraídos y sus informes (el crudo original solo se conservó en TheMealDB; en el resto el fichero ya viene limpiado por quien lo extrajo, así que lo que se ve es "crudo + primer pelado").

| Fuente | Forma del original | ¿Uniforme dentro de la fuente? | Raciones | Tiempo | Pasos | Ingredientes: g/ml directos | Idioma |
|---|---|---|---|---|---|---|---|
| Directo al Paladar | Ficha schema.org dentro de la página web (muy estructurada) | Sí. Cantidad y unidad separadas casi siempre | 5/5 (una dudosa) | 5/5 (una errónea: 51 h) | 5/5, un bloque de texto con marcas | 72 % | es |
| IA desde listas | Lo escribimos nosotros, ya en nuestro formato | Sí, por construcción | 5/5 | 5/5 (preparación y cocción) | 5/5 | 73 %; el resto trae peso estimado por la IA | es |
| datahiveai | Tabla con ingredientes ya pesados en gramos, en inglés | Sí en la estructura; el texto trae ruido ("unchecked") | 5/5 | 0/5 | **0/5** | 100 % trae gramos (los de "al gusto" son inventados) | en |
| TheMealDB | Respuesta de API con 20 pares ingrediente/medida | Sí en la estructura; la medida es texto libre | **0/5** | **0/5** | 5/5 (en inglés) | 3 % directo, 49 % volumen en tazas y cucharas de EE. UU. | en |
| somosnlp | Una sola cadena con todos los ingredientes pegados | No: hay que trocear por las cantidades | **0/5** | 0/5 | Un texto numerado; solo se guarda un extracto | ~40 % | es |
| Wikilibros | Página libre de wiki, sin etiquetas de máquina (se estructuró a mano) | **No**: cada página escribe distinto; hay valores por defecto que no son reales | 5/5 (no verificables) | 5/5 | 5/5, estilos de redacción mezclados | 36 %; 47 % sin cantidad | es |
| RecetasDeLaAbuela | Lista de textos libres "350 gramos de lentejas" | Regular, pero con erratas | 5/5 | 5/5 | **No se copian** (solo el número) | 19 %; 50 % medidas caseras | es |

**Respuesta a la primera pregunta: ¿son uniformes?**
- **Dentro de cada fuente, casi todas sí** (Directo al Paladar, datahiveai, TheMealDB, IA y RecetasDeLaAbuela repiten la misma estructura). Wikilibros no lo es, y somosnlp lo es solo después de trocear la cadena.
- **Entre fuentes, no.** Los mismos datos se llaman distinto: la cantidad es `quantity`, `qty` o `quantity` + `unit_raw`; el nombre es `name` o `ingredient_en`; el origen es un texto en una fuente y un objeto con 5 a 8 campos en las demás; los tiempos son `time_min`, `time_minutes`, `total_time_min`, `total_time_minutes` o dos campos sueltos. Es la prueba de que hace falta un formato final único.

### Lo que casi ninguna fuente trae (y la base de datos exige)
- **Raciones** es obligatorio en la base de datos y faltan en TheMealDB y somosnlp.
- **Dificultad** es obligatoria (fácil, media, difícil) y solo la trae RecetasDeLaAbuela.
- **Cuál es ingrediente clave** es obligatorio por cada línea y ninguna fuente lo dice.
- **Pasos**: faltan en datahiveai y no se guardan en RecetasDeLaAbuela ni (completos) en somosnlp.
- **Tiempo**: lo trae la mitad de las fuentes.

---

## 2. Propuesta de formato final

Principio: **separar lo que dice la fuente de lo que decide KitchenBase**. Si el traductor se equivoca, el texto original sigue ahí para repetirlo, como guardar el ticket además de apuntar el gasto.

Una receta = un fichero `.json` con cuatro bloques. Los nombres de campos van en inglés (regla del proyecto); los textos, en su idioma original.

```json
{
  "format_version": "1.2",
  "source": {
    "name": "Directo al Paladar",
    "url": "https://...",
    "license": "CC BY-NC (atribución, sin uso comercial)",
    "license_class": "non_commercial",
    "original_author": "Nombre del autor original",
    "origin": "system",
    "retrieved_at": "2026-12-03",
    "url_verified": true,
    "original_url": "https://...",
    "original_site": "Directo al Paladar",
    "license_basis": "original-domain",
    "via_license": "Licencia de la fuente por la que llegó (dataset o API)",
    "credit": "Sistema (directoalpaladar.com)"
  },
  "recipe": {
    "title": "Pan de jamón casero",
    "language": "es",
    "servings": 6,
    "prep_time_minutes": 90,
    "difficulty": "medium",
    "cuisine": "venezolana",
    "tags": ["pan", "navidad"],
    "nutrition": null
  },
  "ingredients": [
    {
      "sort_order": 1,
      "raw_text": "250ml Leche",
      "quantity": 250,
      "unit": "mililitro",
      "name": "Leche",
      "section": null,
      "optional": false,
      "is_key": false,
      "resolution": {
        "status": "ok",
        "ingredient_id": null,
        "unit_note": null,
        "notes": null
      }
    }
  ],
  "steps": [
    { "step_number": 1, "instruction": "Texto del paso (reescrito si hace falta)", "rewritten": false }
  ],
  "quality": {
    "review_status": "draft",
    "flags": ["servings_estimated", "step_text_literal"]
  }
}
```

### Qué hace cada bloque y a qué hueco de la base de datos va

| Bloque / campo | Hueco real en la base de datos | Comentario |
|---|---|---|
| `source.name`, `source.url`, `source.license` | `recipes.source_name`, `source_url`, `source_license` (migración 011) | Ya existen. Coinciden con lo que proponíamos |
| `source.origin` | `recipes.origin` (migración 014, D-041) | Decisión de Enrique: el crédito es **"Sistema (web de origen)"** si la receta la sube Claude o la IA automáticamente, y **"Administrador (web de origen)"** si la sube él a mano. El valor es `system` o `admin`. Decidido: cuenta Sistema aparte + columna `origin` (D-041) |
| `source.original_url`, `original_site`, `license_basis`, `via_license`, `credit` (formato 1.1, D-045) | No existen | La licencia se resuelve por la web de la URL original; la de la fuente por la que llegó queda en `via_license`. `url_verified` solo es verdadero si la URL es única y no es un listado. `credit` es el texto «Sistema (web de origen)» |
| `source.license_class` (formato 1.2, D-052) | No existe | Clase cerrada para filtrar por licencia: `open`, `non_commercial`, `api_terms`, `all_rights_reserved` o `unknown`. Los textos con todos los derechos reservados se guardan, marcados con esta clase. Al filtrar, `unknown` cuenta como derechos reservados (D-055): una web sin licencia publicada conserva todos sus derechos |
| `source.original_author` | **No existe** (la app mostraría "Administrador (fuente)") | Hay fuentes que exigen citar al autor (Directo al Paladar, Wikilibros). Ver sección 4 |
| `recipe.title`, `servings` | `recipes.title`, `recipes.servings` (obligatorios) | |
| `recipe.prep_time_minutes` | `recipes.prep_time_minutes` | La base solo guarda un tiempo. Se guarda el **total** (preparación + cocción) |
| `recipe.difficulty` | `recipes.difficulty` (obligatorio) | Si la fuente no lo trae: `medium` con marca `difficulty_assumed` |
| `recipe.language`, `cuisine`, `tags`, `nutrition` | **No existen en `recipes`** | Se guardan en el fichero para no perderlos; no se cargan hasta decidir (sección 4) |
| `ingredients[].quantity` y `unit` | `recipe_ingredients.quantity` y `unit_id` (obligatorios) | `unit` lleva el **nombre de una unidad del catálogo** (gramo, mililitro, kilogramo, litro, unidad, diente, hoja, cucharada, cucharadita, taza, pizca…). El traductor la cambia a su id al cargar |
| `ingredients[].name` + `resolution.ingredient_id` | `ingredient_id` o `user_ingredient_id` (uno u otro, nunca los dos) | Si el ingrediente no está en el catálogo, queda `status: "not_in_catalog"` y se decide: crearlo o ponerlo en cuarentena |
| `ingredients[].is_key` | `recipe_ingredients.is_key` (obligatorio) | Por defecto hereda `is_key_default` del ingrediente del catálogo; sal, pimienta y especias, `false` |
| `ingredients[].raw_text`, `resolution.notes` | `recipe_ingredients.notes` | La base solo tiene un campo de notas; ahí va el texto original cuando hay duda |
| `ingredients[].section`, `optional` | No existen | `section` resuelve el caso del pandoro y las albóndigas (varias masas); por ahora se aplana y se anota |
| `steps[]` | `recipe_steps.step_number`, `instruction` | Directo |
| `quality.*` | No se carga | Solo para revisión |

### Las reglas del formato (para que no haya "dialectos")
1. **Una cantidad = un número + una unidad del catálogo.** Nunca texto como "1/2" ni "(3⅓ tazas)" dentro de la cantidad. Las fracciones se pasan a decimal.
2. **Sin cantidad real** (sal, pimienta, aceite "al gusto"): `quantity: null`, `unit: null` y el traductor decide si es un ingrediente básico (el semáforo no lo mira). Nunca se inventa un peso (datahiveai pone 8 g de sal "al gusto"; eso se descarta).
3. **Alternativas** ("harina o maicena") se parten en ingrediente principal + nota; no se meten dos ingredientes en una línea.
4. **Peso comestible, sin hueso ni cáscara**, igual que decidió la carga inicial.
5. **Cada dato dudoso lleva una marca en `flags`**, nunca un valor adivinado en silencio. Marcas propuestas: `servings_estimated`, `difficulty_assumed`, `time_suspect`, `quantity_missing`, `unit_unclear`, `not_in_catalog`, `step_text_literal`, `needs_rewrite`. Añadidas en la cosecha: `steps_mismatch` (los pasos parecen de otro plato), `ingredients_maybe_missing` (los pasos usan algún alimento que no está en la lista) y `amount_moved` (la cantidad estaba al final de la línea y se tomó esa; D-046). `doubts_resolved_by_model` (alguna línea dudosa la resolvió el segundo repaso del modelo local; esas líneas llevan `resolution.parsed_by: "repaso"` y `resolution.retried` con el motivo de la duda y si la prueba estaba en la línea o en los pasos; D-053). `reviewed_by_claude` (Claude revisó alguna línea dudosa contra la receta original; esas líneas llevan `resolution.parsed_by: "claude"` y `resolution.reviewed` con el motivo; D-057) y `manual_review` (queda alguna línea o duda de receta que Claude no pudo resolver con certeza y debe revisar Enrique; la línea lleva `resolution.manual_review: true`; D-057) `doubts_resolved_by_pattern` (alguna línea dudosa la resolvió un patrón aprobado por Enrique; esas líneas llevan `resolution.parsed_by: "patron"` y `resolution.pattern` con el nombre del patrón; D-067).
6. **El texto original siempre se conserva** (`raw_text`), para poder repetir la traducción sin volver a la web.

---

## 3. Cómo transformar cada fuente: reglas, programa, IA o mezcla

Tres herramientas:
- **Reglas/programa** ("la cinta transportadora"): barato, repetible, predecible y verificable. No entiende lo ambiguo.
- **IA** ("el ayudante que lee"): entiende frases libres y erratas; pero puede inventar y cuesta más. Su salida se comprueba con un filtro de reglas (como el que ya existe para las recetas de IA).
- **Mezcla**: reglas para lo claro y IA solo para las líneas que las reglas marcan como dudosas. Es la que recomiendo en casi todos los casos.

| Fuente | Recomendación | Por qué (evidencia de la muestra) | Pros | Contras |
|---|---|---|---|---|
| **Directo al Paladar** | **Reglas** para el 83 % (g, ml, conteo con número); **IA solo para** líneas sin unidad ("1 Cebolla"), sin cantidad, ingredientes que aparecen en los pasos pero no en la lista, y para etiquetar secciones (pandoro) | 43 de 60 líneas ya son g/ml; 6 sin unidad y 4 sin cantidad son pocas | Casi todo se resuelve sin IA; es la mejor fuente | La "cocina" siempre dice "española": hay que ignorar ese campo. Tiempos con errores (51 h): validar con la suma de los pasos |
| **IA desde listas** | **Ya está casi en el formato final.** Renombrar campos y cambiar los pesos estimados por la tabla de pesos estándar abierta | 73 % ya en g/ml; las 15 líneas de unidad/diente/pizca traen un peso que puso la propia IA | Cero trabajo de lectura | Nada externo respalda la receta; pesos de la IA sin fuente. Mantener `review_status: draft` |
| **datahiveai** | **Reglas** para ingredientes (traducción de nombre inglés → catálogo) y **IA o redacción propia para los pasos**, que faltan | Los ingredientes ya están pesados en gramos; el límite es la falta de pasos | Es la fuente con mejores cantidades | Sin pasos no hay receta completa. Calorías del total, no por ración. Ingredientes en inglés. Los gramos de "al gusto" son inventados |
| **TheMealDB** | **Reglas** con tablas fijas (libra→g, taza→ml, cucharada→ml) y **IA** para clasificar los conteos ("1 tin") y estimar raciones y tiempo | La estructura es perfecta (20 campos fijos); lo difícil son tazas de sólidos, que necesitan densidad por ingrediente | Estable, sin parseo de texto | Raciones y tiempos inventables, no copiables. Etiquetas erróneas. Medidas de EE. UU. |
| **somosnlp** | **Reglas** para trocear y extraer cantidad/unidad, **IA** para limpiar las líneas rotas (alternativas, "ralladura de 1 limón") | 20 de 51 líneas en g/ml; el parser tropezó en 3 patrones | Mejor de lo esperado | Texto no publicable: los pasos hay que reescribirlos. Sin raciones. Duplicados (≈3.200 filas) |
| **Wikilibros** | **IA con revisión humana** para estructurar; **reglas** solo en la validación | Cada página escribe distinto, así que un parser fijo no sirve (ya se estructuró a mano) | Licencia limpia (CC BY-SA) | Es la que más trabajo cuesta por receta; 47 % de líneas sin cantidad. Solo vale elegir recetas con cantidades completas |
| **RecetasDeLaAbuela** | **Reglas** (el patrón "350 gramos de X" es regular) + **IA** para medidas caseras y erratas | 19 % directo; 50 % medidas caseras; erratas ("granos de azúcar") | Fácil de bajar; recetas clásicas españolas | La más floja en cantidades. Pasos no usables: hay que escribirlos con palabras propias |

### El traductor común (las piezas que sirven a todas las fuentes)
1. **Normalizador de unidades**: unidades de cada fuente (`tbsp`, `cucharadas`, `pound`, `clove`, `cup`) → unidad del catálogo. Una tabla fija, una sola vez.
2. **Casador de ingredientes**: línea → ingrediente del catálogo (por nombre en español y en inglés cuando existan los idiomas). Lo que no case, `not_in_catalog`.
3. **Conversión a g/ml**: con la tabla de pesos por ingrediente (ya sembrada con datos de USDA), nunca con pesos de la IA.
4. **Verificador**: el filtro de errores gordos que ya existe (gramos por ración, sal máxima, kcal por ración) más campos obligatorios de la base de datos.
5. **Informe por fuente**: "de cada 100 líneas, N se traducen sin ayuda".

Orden recomendado: construir las piezas 1 a 4 sobre **IA desde listas + Directo al Paladar + datahiveai** (las más limpias) y ver el porcentaje real. Después, TheMealDB y somosnlp. Dejar para el final Wikilibros y RecetasDeLaAbuela.

---

## 4. Cambios que implica y que NO he hecho (necesitan tu confirmación)

0. **Decisión de Enrique sobre el crédito y lo que implica.** El crédito se muestra como "Sistema (web)" o "Administrador (web)", y el autor original siempre se cita; el idioma se conserva el original y lo que falte lo estima la IA con marca. Hoy la base **no puede distinguir** esos dos créditos: `recipes.user_id` es una cuenta real, y la única que actúa de Administrador es la tuya. Hay dos caminos: (a) crear una cuenta "Sistema" distinta en la autenticación y cargar con ella las recetas automáticas, sin cambiar el esquema; o (b) una columna nueva en `recipes` (p. ej. el tipo de crédito) con una migración aditiva. Recomiendo (a) si solo hace falta mostrar el texto, y (b) si luego querrás filtrar o borrar "todo lo automático" de una vez. Cualquiera de las dos pide tu confirmación y una entrada en el Documento 4; no he tocado nada.
1. **Documento 2 (Modelo de Datos)**: el formato final tiene campos que la base no guarda: idioma de la receta, cocina, etiquetas, autor original, sección/fase del ingrediente y opcional. Mi propuesta es **no tocar la base por ahora** y guardarlos solo en los ficheros. Pero hay dos que sí condicionan funciones: el **idioma de la receta** (para la fase de idiomas, porque datahiveai y TheMealDB están en inglés) y el **autor original** (obligación de citar en CC BY y CC BY-SA). Habría que decidir si van a columnas nuevas de `recipes` (una migración aditiva) o si basta con la cadena "Administrador (fuente)".
2. **Documento 4 (Decisiones)**: si aprobamos este formato, convendría una decisión nueva que lo fije como "formato común v1.0" y otra para lo anterior.
3. **Decisión previa a la carga**: qué hacer con recetas en inglés. Opciones: traducir los pasos al español al cargar, guardarlas en inglés y traducirlas con la tabla de traducciones, o excluirlas hasta que existan los idiomas.
4. **Raciones y dificultad inventadas**: si la fuente no las trae (TheMealDB, somosnlp), ¿las estima la IA con marca `servings_estimated` o se descartan esas recetas? Recomiendo estimar con marca y revisar en la fase de calidad.

## 5. Lo que no he podido verificar
- No tengo el crudo original de la mayoría de fuentes (solo TheMealDB lo guardó); el inventario de ellas se basa en los ficheros ya pelados y en los informes.
- No he comprobado la lista completa de unidades de la base viva, solo la semilla del repositorio más las migraciones 010 y 011 (gramo, kilogramo, mililitro, litro, unidad, cucharada, cucharadita, taza, pizca, diente, hoja). Unidades como "vaso", "rama" o "puñado" no están, así que habría que decidir si se añaden o se convierten.
- Con 5 recetas por fuente los porcentajes son orientativos, no estadísticas.
