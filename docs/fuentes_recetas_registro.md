# Registro de fuentes de recetas de KitchenBase

Fecha: 2026-12-03 · Estado: **consolidado** (todas las evaluaciones recibidas)

Enrique, este documento reúne en un solo sitio todo lo investigado sobre de dónde pueden salir las recetas de KitchenBase, cómo se extraen y qué forma tienen. Está escrito para leerse sin conocimientos técnicos: los nombres de campos y tablas van en inglés porque así están en el código; el resto, en español.

**Aviso:** no es asesoramiento legal. Las citas de licencias son extractos leídos en las páginas indicadas en cada informe. Lo que no se pudo verificar figura como "no verificado".

---

## 1. Contexto y decisiones que cambian el análisis

- **KitchenBase es de uso propio, no comercial** (decisión de Enrique, 2026-12-03). Esto relaja el riesgo legal de varias fuentes (en especial las que solo prohíben el uso comercial), pero **no** anula las que prohíben guardar datos por contrato.
- **Alcance: cocina en general, no solo española** (decisión de Enrique, 2026-12-03, posterior a la mayoría de las pruebas). Casi todas las pruebas se hicieron buscando cocina española, así que **los veredictos basados en "poca cocina española" o "idioma inglés" ya no valen por sí solos**. Sigue valiendo todo lo que depende de licencia, contrato, acceso o calidad de datos. Cada ficha indica ahora qué parte del veredicto cae por el cambio de alcance. El idioma sigue siendo un coste (traducir y casar con el catálogo en español), pero ya no un motivo de descarte.
- **Recetarios de pago descartados.** Esto cierra el recetario del MAPA (50 €).
- Si en el futuro la app se abre a otras personas, se vende o muestra publicidad, **habría que revisar de nuevo todos los veredictos de este documento**.
- Los 5 ficheros de ejemplo de cada fuente están en `/mnt/project-files/recetas/pruebas/<fuente>/`. Son pruebas internas: **no deben subirse a la base de datos ni al repositorio.**

## 2. Cómo se ha extraído (y por qué se usó tu ordenador)

El entorno cloud donde trabaja Claude **bloquea varios dominios** (huggingface.co, themealdb.com, es.wikipedia.org, es.wikibooks.org, directoalpaladar.com, mapa.gob.es y otros). Por eso, en casi todas las pruebas la lectura se hizo con **el navegador integrado de tu ordenador**, con acceso normal de lectura (sin saltarse protecciones ni pagos).

Implicación práctica: cuando toque hacer la carga de verdad, habrá que (a) ejecutarla desde tu ordenador (Claude Code local) o (b) permitir esos dominios en el entorno cloud.

Los cuatro métodos de extracción que aparecen:

| Método | Qué es, en cristiano | Fuentes que lo usan |
|---|---|---|
| **API** | La web ofrece un "grifo" oficial que devuelve datos ordenados (JSON). Es lo más limpio, pero casi siempre con clave y reglas | TheMealDB, Spoonacular, Edamam |
| **CSV / dataset** | Un fichero grande descargable con todas las recetas de golpe | somosnlp/recetas-cocina, somosnlp/RecetasDeLaAbuela |
| **recipe-scrapers** | Librería abierta (MIT) que lee los "datos de receta" que muchas webs incluyen ocultos en la página (formato schema.org) | Directo al Paladar |
| **Navegador, página a página** | Abrir las páginas normales y leerlas con un script sencillo; lento y respetuoso | Wikilibros, MAPA |

## 3. Resumen: todas las fuentes de un vistazo

Leyenda: ✅ apta · 🟡 apta con condiciones · ❌ descartada · ⏳ evaluación pendiente.

| # | Fuente | Veredicto | Motivo principal | Volumen medido (casi todo es cocina española: las pruebas se hicieron con ese foco) |
|---|---|---|---|---|
| 1 | **Directo al Paladar** (recipe-scrapers) | 🟡 **Cambia: ahora apta** | Licencia CC BY-NC (atribución, no comercial); al ser de uso propio encaja. Solo 5 de 9 páginas traen datos estructurados | Cientos (estimación sin verificar) |
| 2 | **Wikilibros ES** | 🟡 | Licencia más limpia (CC BY-SA 4.0), pero solo 31% de líneas con cantidad útil | ≈150-250 recetas españolas |
| 3 | **somosnlp/RecetasDeLaAbuela** | 🟡 | Muy cómoda técnicamente; 91% copiado de recetasgratis.net (derechos dudosos; para uso propio el riesgo baja) | ~9.200 recetas españolas |
| 4 | **somosnlp/recetas-cocina** | 🟡 (antes ❌ para publicar) | Peor estructura; 74% de recetasgratis.net. Útil como banco de pruebas y de ingredientes | ~20.900 filas de recetasgratis.net (mezcla España/Latinoamérica) |
| 5 | **TheMealDB** (API) | 🟡 | Funciona fácil; en inglés; 46 de 48 recetas españolas son copias de BBC Good Food. **Reevaluada: 472 recetas en total en 29 países; sigue siendo pequeña** | 48 españolas · 472 en total |
| 5b | **datahiveai/recipes-with-nutrition** (HF) | ✅ **válida (validada por Enrique)** · ⚠️ nota de riesgo Edamam | CC BY-NC declarada; estructura idéntica a la API de Edamam (muy probable origen Edamam, que prohíbe copiar y archivar: riesgo registrado, Enrique lo ha comprobado y la da por válida); peso en gramos en 99% de líneas; sesgada a EE. UU. | 39.447 en inglés (no es cocina española) |
| 6 | **IA desde listas de Wikipedia** | ✅ válida (una fuente más, no la principal) | Da cantidades ya en g/ml y sin dependencias de terceros, pero sin garantía de autenticidad; exige validación | ~500 platos candidatos |
| 7 | Spoonacular (API) | ❌ | Prohíbe guardar datos (solo id, título, imagen) y solo funciona en inglés | — |
| 8 | Edamam (API) | ❌ | Prohíbe guardar datos; las recetas web no traen pasos | — |
| 9 | Recetarios MAPA "Entre mares y fogones" | ❌ | De pago (50 €) → descartado por decisión | ~2.500 (solo pescado y marisco) |
| 10 | RecipeNLG | ❌ (límites de licencia/acceso; no reprobada) | Licencia solo investigación no comercial (contrato personal), descarga manual de ~2 GB; 2,2 M de recetas en inglés. El motivo "sin cocina española" ya no aplica | 2,2 M en inglés (cocina anglosajona sobre todo) |
| 11 | Recipe1M+ / Food.com / Kaggle | ❌ (límites de licencia/acceso; no reprobada) | Licencia de datos dudosa, texto libre con unidades imperiales, acceso con formulario o cuenta. El motivo "sin cocina española" ya no aplica; 0 de 5 extraídas | Sin medir |
| 12 | Open Food Facts | ❌ como recetas (⚠️ nutrición sin probar) | No tiene recetas; robots.txt veta `/api` y a ClaudeBot; licencia ODbL (compartir igual) | — |
| 13 | Recetas propias de Enrique | ✅ (no probada) | Cero riesgo legal y mejor calidad; poco volumen | Las que aportes |

**Ojo con el solapamiento:** `RecetasDeLaAbuela` y `recetas-cocina` vienen en gran parte de la **misma web** (recetasgratis.net: 91% y 74% respectivamente). No son fuentes independientes: sumar sus volúmenes duplicaría recetas.

---

## 4. Ficha por fuente

### 4.1 Directo al Paladar (con recipe-scrapers)
- **Veredicto:** 🟡 apta. Revisado respecto al informe original ("solo si es no comercial"): **al ser KitchenBase de uso propio, encaja.**
- **Licencia/términos:** Creative Commons con atribución y **sin uso comercial** (https://weblogs.webedia.es/condiciones-uso.html). Hay que enlazar cada receta original. Se considera "comercial" publicarla en una página con publicidad o que sirva de soporte a otro negocio. Fotos y vídeos excluidos: no usarlos. No se leyó el texto completo de la licencia CC ni los términos completos de Webedia.
- **Método:** librería `recipe-scrapers` 15.14 (MIT). Desde el cloud la web está bloqueada: se descargaron ~15 páginas con el navegador de tu ordenador (pausa de 3 s). robots.txt permite las páginas de receta.
- **Estructura:** el JSON-LD (schema.org) da `title`, `author`, `yields`, `total_time_min`, `cuisine`, `category`, `ingredients` (lista de texto) y pasos (un solo bloque de texto).
  - Ingredientes de recetas modernas ya vienen con prefijo estructurado: `200g Morcillo`, `1count Patata`, `1.5l Caldo`. Las antiguas, sin prefijo.
- **Líneas estandarizables (62 líneas, 5 recetas):** 34% en g/ml directo · 29% conteo (`1count`) · 5% sin unidad · **32% sin cantidad** (12 son sal/aceite/pimienta). Aprovechable sin trabajo: ~63%; con reglas sencillas, ~68%.
- **Fallo conocido:** solo 5 de 9 páginas probadas traían datos de receta; las demás (salmorejo, gazpacho…) solo datos de "artículo" y se pierden con este método.
- **Volumen:** no medido con rigor; unas ~1.000 URLs en 4 categorías mezcladas con cocina internacional. Estimación: cientos.
- **Ejemplos:** `pruebas/recipe-scrapers/`.

### 4.2 Wikilibros ES (es.wikibooks.org)
- **Veredicto:** 🟡 apta como fuente **complementaria**.
- **Licencia:** CC BY-SA 4.0 (verificado en el pie de página). Exige atribuir y, si se copian los pasos literales, compartir igual. Cuidado con "condiciones adicionales": algunas páginas son texto copiado de recetarios locales por colaboradores.
- **Método:** páginas normales `/wiki/...` leídas a ritmo lento (1 cada 2 s). **robots.txt prohíbe `/w/` y `/api/`**, así que **no se usó la API de MediaWiki**. Para escala, lo correcto es el **volcado oficial** (dumps.wikimedia.org).
- **Estructura:** plantilla con `servings`, `time_text`, `categories`, `ingredients_raw` (texto libre, a veces con grupos tipo "Para la salsa") y `steps_raw`. Algunas raciones aparecen como "?" y los tiempos a veces se leen mal.
- **Líneas estandarizables (39 líneas, solo 5 recetas, muestra pequeña):** 31% cantidad directa (g/ml/conteo) · 13% unidad imprecisa (vaso, pizca) · **56% sin cantidad**. Las recetas regionales tradicionales suelen venir sin cantidades.
- **Volumen:** `Categoría:Recetas` 1.064 páginas (no todas son recetas); `Gastronomía de España` ~157 páginas directas. Orden de magnitud útil: **150-250 recetas**. Recomendación: quedarse solo con las de ≥80% de líneas con cantidad (~30-40%).
- **Ejemplos:** `pruebas/wikilibros/`.

### 4.3 somosnlp/RecetasDeLaAbuela (dataset Hugging Face)
- **Veredicto:** 🟡 apta con condiciones.
- **Corrección importante frente a la clasificación inicial:** tiene ~20.000 recetas (no 40k), **9.486 son de España** (47%) y **91% viene de recetasgratis.net**. Otras fuentes: Cookpad, yanuq.com (Perú), directoalpaladar.com (92 filas), elmueble.com, vitonica.com.
- **Licencia:** etiqueta `openrail` puesta por quien subió el dataset (texto no leído). Esa persona no puede licenciar lo que raspó de otras webs. Términos de recetasgratis.net **verificados el 2026-12-04** (ver sección de condiciones comprobadas al final). Para uso propio el riesgo práctico baja; para publicar, no.
- **Método:** CSV descargable sin clave ni API (huggingface.co permite todo en robots.txt). Descargado desde el navegador de tu ordenador (84 MB, no guardado). **Usar `recetasdelaabuela.csv`** (ingredientes uno por línea); `main.csv` los trae en una sola cadena ambigua.
- **Estructura:** `title`, país, duración (texto, ej. "45m"), raciones (texto, ej. "4 comensales"), dificultad (texto, ej. "Dificultad baja"), ingredientes **como lista de texto** ("700 gramos de pollo troceado"), pasos. Tiempo vacío en 24% de españolas y raciones en 28%; el campo "Calorías" vacío y "Porciones" mal rellenado. Muchas variantes de nicho (Thermomix, Mycook, freidora de aire).
- **Líneas estandarizables (77.805 líneas, 9.244 recetas españolas, clasificación automática aproximada):**
  | Tipo | % |
  |---|---|
  | g/kg o ml/l (directo) | 22,6 |
  | Conteo ("6 huevos") | 24,1 |
  | Medida casera (cucharada, diente, pizca, taza…) | 40,8 |
  | Sin cantidad (sal, "al gusto") | 12,5 |

  Lo útil sin trabajo extra es ~23%; el resto depende de `unit_conversions` (D-034).
- **Volumen útil:** ~9.200 recetas con ingredientes; clásicas limpias: algunos cientos o pocos miles (no medido).
- **Uso recomendado:** banco de pruebas del estandarizador y lista de qué ingredientes salen en la cocina española para poblar el catálogo.
- **Ejemplos:** `pruebas/recetas-de-la-abuela/recetas_extraidas.json` (pasos no copiados).

### 4.4 somosnlp/recetas-cocina (dataset Hugging Face)
- **Veredicto:** 🟡 solo como banco de pruebas interno (el informe original decía no apta para publicar; con uso propio no cambia el consejo de no publicar sus textos).
- **Corrección frente a la clasificación inicial:** no es colombiano (solo 1,6%). Origen real: recetasgratis.net **74%** (20.909 filas), recetas.com 20% (5.597, todas con título vacío), recetasnestle.com.co 4,6% (1.286), mycolombianrecipes.com 1,6% (446). ~3.200 URLs repetidas (25.015 únicas).
- **Licencia:** etiqueta `mit` sin README ni declaración de origen; no cubre los textos de terceros. Términos de recetasgratis.net: verificados el 2026-12-04 (ver sección de condiciones comprobadas al final).
- **Método:** un único CSV de 40 MB (28.238 filas), descarga directa desde el navegador de tu ordenador.
- **Estructura (mala):** columnas `title`, `url`, `ingredients`, `steps`, `uuid`. Los **ingredientes vienen en una sola cadena sin separadores** ("250 gr de garbanzos 1 pie de Cerdo salado…"); los ingredientes sin cantidad ("Sal", "Aceite") se pegan al anterior (pasó en 2 de las 5 pruebas). Pasos numerados dentro de un texto largo. Español mezclado de España y Latinoamérica.
- **Líneas estandarizables (~154.000 líneas de recetasgratis.net, parser propio aproximado):** 23,8% g/ml directo · 20,9% medida casera · 41,9% conteo · 12,2% imprecisa · 1,1% sin cantidad. Cerca del 6% parecen ingredientes fusionados.
- **Volumen:** coincidencias de título (sin verificar que sean españolas): paella 71, gazpacho 52, tortilla de patata 49, lentejas 162, cocido 69, croquetas 308, albóndigas 154, flan 234, bacalao 180.
- **Ejemplos:** `pruebas/somosnlp-recetas-cocina/` (5 recetas + `estadisticas.json`). No subir al repo ni a la BD.

### 4.5 TheMealDB (API)
- **Veredicto:** 🟡 con condiciones fuertes. Sirve como prueba del flujo. **Reevaluación con alcance general (2026-12-03):** catálogo completo medido con la API oficial: **472 recetas en total, solo 29 de 192 áreas con recetas** (British 60, Spanish 48, Turkish 30, Chinese/Jamaican/Polish/Thai/Vietnamese 27, Canadian 22, Italian 21…). Sigue siendo una fuente pequeña. Detalle: `pruebas/reevaluacion-alcance-general/informe.md`.
- **Licencia/términos** (https://www.themealdb.com/terms_of_use.php, 01/07/2025): la clave gratuita `1` es para desarrollo; para publicar en una tienda de apps hay que pagar una suscripción única (£10 según informe anterior, **precio actual no verificado**). Permite copiar y modificar lo devuelto por la API, con atribución. Pero prohíbe contenido de terceros sin permiso, y **46 de las 48 recetas españolas citan bbcgoodfood.com** como origen. Con uso propio y sin publicar, el problema práctico es pequeño.
- **Método:** API oficial (listar por área "Spanish" + buscar por id), pausa de 0,3 s. Cloud bloqueado → llamadas desde el navegador de tu ordenador.
- **Estructura:** hasta 20 pares `strIngredient1..20` / `strMeasure1..20` con la **medida en texto libre** ("100 ml ", "1 chopped", "Pinch"), `strInstructions` (un bloque con "step 1…"), `strCategory`, `strArea`, `strMealThumb`. Inglés (britano: "courgette", "aubergine"). **No hay campo de raciones.**
- **Líneas estandarizables (457 líneas, 48 recetas):** 35% g/ml directo · 19% cucharas/tazas · 30% conteo · 10% imprecisas · 6% ambiguas. 163 nombres de ingrediente distintos en inglés.
- **Volumen:** 48 recetas (13 marisco, 10 cerdo, 7 pollo…), mezcla de clásicos y platos "a la inglesa".
- **Ejemplos:** `pruebas/themealdb/` (5 recetas).

### 4.6 Spoonacular (API)
- **Veredicto:** ❌ descartada (confirmado, y **no depende de que sea comercial**).
- **Términos** (https://spoonacular.com/food-api/terms, 16-abr-2026): "You may not scrape the spoonacular API or in any way attempt to copy or store the information it provides, including any derived, hashed, or transformed data". Solo se puede guardar id, título y URL de imagen. Si dejas de pagar hay que borrar todo.
- **Método:** API REST con clave; **no se hizo ninguna extracción** (ni se creó clave).
- **Estructura (según documentación, sin probar):** cantidad y unidad estructuradas; la API "works only in English".
- **Coste:** gratis 50 puntos/día; de pago desde $29/mes. Pagar no cambia la prohibición.
- **Ejemplos:** solo `pruebas/spoonacular/resultado_prueba.json` (estado, sin recetas).

### 4.7 Edamam (API)
- **Veredicto:** ❌ descartada.
- **Términos (texto completo leído el 2026-12-03 en https://www.edamam.com/terms/api/; antes no se pudo):** prohíben copiar o archivar el contenido o recopilar datos sin consentimiento escrito. En la evaluación original: prohíben recopilar o guardar datos; sin caché salvo mínimos y solo en la cuenta del usuario final. Planes desde $9/mes. Las >2 millones de recetas web **no traen instrucciones**, solo enlace. **No se pudo leer el texto legal completo** (la página devolvió solo metadatos), ni el fichero OpenAPI.
- **Método:** no se creó clave ni se hizo ninguna llamada.
- **Estructura (según su página de producto):** ingredientes con cantidad, medida, alimento y peso en gramos (según plan). Sería lo mejor técnicamente, pero no se puede guardar.
- **Ejemplos:** `pruebas/edamam/` (solo el intento sin datos).

### 4.8 Recetarios institucionales (MAPA, "Entre mares y fogones")
- **Veredicto:** ❌ descartada (de pago).
- **Hechos:** colección de 30 libros de pescado y marisco, >2.500 recetas, **50 €** en la tienda del MAPA. Existe un PDF de muestra público ("Hojear", 706 KB) cuyo texto no se pudo leer. El aviso legal general permite reutilizar citando fuente salvo derechos de terceros, pero un libro de venta con autor (Felipe Luzón) probablemente no queda cubierto.
- **Extracción:** 0 recetas. Nada que registrar en estructura.

### 4.9 Recetas propias de Enrique
- Mejor calidad y cero riesgo legal. No probada. Sirve de línea base para ver cómo se estandariza texto humano real. Si decides aportarlas, el formato más simple es el de la sección 6.2.

### 4.10 Recipe1M+ / Food.com / Kaggle "Food Ingredients and Recipe Dataset"
- **Veredicto:** ❌ descartada las tres **por licencia y calidad**, no por idioma (0 de 5 recetas españolas extraídas). Con el alcance general, el motivo "sin cocina española" cae; queda por reevaluar si el volumen compensa el coste de traducir y estandarizar.
- **Recipe1M+:** datos scrapeados de webs de recetas; acceso por formulario (no rellenado); sin licencia de datos publicada (el MIT del repo cubre solo el código). **Food.com (Kaggle/Majumder):** 270k recetas y 1,4 M reseñas scrapeadas; descarga con cuenta de Kaggle (no accesible desde el entorno); licencia no verificada. **Kaggle "Food Ingredients…":** descarga libre y copia en Hugging Face (CSV 26,6 MB); CC BY-SA 3.0 declarada por quien lo subió, sin acreditar el origen.
- **Estructura (solo se leyeron 3 filas de la copia HF):** columnas `Title`, `Ingredients`, `Instructions`, `Image_Name`, `Cleaned_Ingredients`. Ingredientes en texto libre, en inglés y con unidades imperiales y fracciones (`'2¾ tsp. kosher salt, divided, plus more'`). Sin cantidad/unidad separadas. % estandarizable: no medido (3 filas no son muestra).
- **Motivo:** cadena de derechos dudosa y texto libre con unidades imperiales (cup, tsp, lb). Antes también pesaba "sin cocina española", que ya no cuenta. Habría que traducir cada ingrediente. **Ejemplo:** `pruebas/recipe1m-foodcom-kaggle/muestra_kaggle_hf.json`.

### 4.11 Open Food Facts
- **Veredicto:** ❌ como fuente de **recetas** (es una base de productos envasados). Posible utilidad para **nutrición**, **no probada**.
- **Términos:** ODbL (atribución y compartir igual de las obras derivadas), Database Contents License, imágenes CC BY-SA; datos "as-is", no para uso médico. **robots.txt:** `Disallow: /api` para todos y `Disallow: /` para ClaudeBot, anthropic-ai y Claude-Web; el cloud además bloquea el dominio. No se extrajo nada ni se eludió ninguna barrera. Vía admisible: el volcado de datos descargable (GB), descargado por ti.
- **Idea de futuro:** los datos son de marcas concretas y ruidosos; para valores nutricionales "genéricos" (`kcal_per_100`…) parece mejor candidata **BEDCA** (AESAN, española). Licencia y disponibilidad en bloque: no verificadas.
- **Ejemplo:** `pruebas/open-food-facts/resultado.json` (solo estado, sin datos).

### 4.12 RecipeNLG
- **Veredicto:** ❌ descartada; tampoco se recomienda para entrenar el parser de ingredientes.
- **Qué es:** 2.231.142 recetas **en inglés**, derivadas de Recipe1M+ más recetas raspadas de webs (p. ej. cookbooks.com). Ingredientes como lista de líneas ("1/2 tsp. vanilla"), pasos como lista y un campo `ner` con el ingrediente sin cantidad; cantidades en texto libre, medidas anglosajonas.
- **Licencia:** la ficha (https://huggingface.co/datasets/mbien/recipe_nlg) reproduce un acuerdo: uso "only for non-commercial research and educational purposes", con responsabilidad del investigador por textos con copyright. Es un contrato personal con la universidad; no autoriza redistribuir ni, con claridad, publicar contenido derivado.
- **Método/acceso:** el visor de Hugging Face está desactivado; la descarga real es manual desde la Universidad de Poznań (no accesible). 0 recetas extraídas; no se descargó nada.
- **Motivo:** licencia personal de investigación, descarga manual (~2 GB) y contenido anglosajón en inglés. Con el alcance general, el volumen internacional podría interesar: **reconsiderar si se quiere una carga masiva** (descarga manual por Enrique, uso local, sin publicar). Para banco de pruebas del parser sigue siendo mejor `recetas-cocina`.
- **Ejemplo:** `pruebas/recipenlg/extraccion_intento.json` (solo estado).

### 4.13 datahiveai/recipes-with-nutrition (reevaluada con alcance general)
- **Veredicto final: ✅ válida** (decisión de Enrique, 2026-12-03: "he comprobado, datahiveai es válida"). **Nota de riesgo Edamam** (ver verificación abajo): su procedencia probable es Edamam, cuyos términos prohíben copiar y archivar; el riesgo queda registrado y **Enrique lo ha revisado y validado**. Historial: primera lectura = candidata principal en inglés; tras la verificación de Edamam, yo la había rebajado a ❌ como contenido; Enrique lo revoca. Detalle y cifras en `pruebas/reevaluacion-alcance-general/informe.md`.
- **Licencia:** CC BY-NC 4.0 declarada en la ficha (encaja con uso propio). La ficha dice que se curó de datos "publicly available" para "investigación no comercial y fines educativos". Las recetas proceden de webs comerciales (Allrecipes, food.com, Food Network, Food52, BigOven…): cadena de derechos dudosa, como los datasets de recetasgratis.net.
- **Método:** descarga directa del CSV (450 MB, sin clave); el visor de filas de Hugging Face falla con este fichero. Leída una muestra de 525 recetas / 4.585 líneas en 5 tramos de 6 MB desde el navegador de tu ordenador.
- **Estructura:** `recipe_name`, `source`, `url`, `servings`, `calories`, `total_weight_g`, `cuisine_type`, `meal_type`, `dish_type`, `diet_labels`, `health_labels`, `ingredient_lines` (texto) e `ingredients` estructurado (`food`, `quantity`, `measure`, `weight` en gramos), más nutrientes.
- **% estandarizable:** **99,1% de las líneas con `weight` en gramos**; ~8,6% sin cantidad. Medidas: cup, teaspoon, tablespoon, unit, ounce, pound, clove…
- **Cocinas (muestra):** 43% american, luego italian, mediterranean, french, mexican, asian…; muy sesgada a EE. UU.
- **Uso más valioso y de menor riesgo:** extraer pesos medios por ingrediente y unidad para la **tabla única de pesos estándar**, y usar el dataset como referencia de plausibilidad para validar recetas de IA, sin copiar recetas.
- **Verificación de Edamam (2026-12-03):** la documentación de Edamam usa la misma estructura (`foodId`, `quantity`, `measure`, `weight`, `food`, `totalNutrients`, `totalDaily`, `cuisineType` con valores como `american`) y sus términos, leídos completos, dicen que está prohibido *"copying or archiving any of Edamam Content and/or collecting any data from Edamam Content, without Edamam's prior written consent"*. **Muy probable (no confirmado) que el dataset sea una descarga masiva de Edamam.** Riesgo anotado, no bloqueante por decisión de Enrique. La **tabla de pesos estándar** se construye desde **fuentes abiertas** de composición (BEDCA, USDA; licencias sin verificar), también por decisión suya. Detalle: `pruebas/reevaluacion-alcance-general/informe.md`, sección 5.

---

## 5. Comparativa de estructura y "estandarizabilidad"

**Estandarizable** = la línea de ingrediente se puede traducir a una cantidad en gramos o mililitros (la base del semáforo, regla de oro g/ml, D-032 a D-034). Las cifras vienen de clasificaciones automáticas aproximadas con muestras de distinto tamaño: **orientan, pero no son comparables al decimal**.

| Fuente | Formato de ingredientes | Raciones | Tiempo | g/ml directo | Conteo / medida casera | Sin cantidad o impreciso |
|---|---|---|---|---|---|---|
| Directo al Paladar | Lista, con prefijo `200g` / `1count` en las modernas | Sí (`yields`) | Sí | 34% | 29% conteo | 32% sin cantidad + 5% sin unidad |
| Wikilibros | Lista de texto libre | Sí (a veces "?") | Sí (texto) | 31% (incl. conteo) | — | 13% imprecisa + 56% sin cantidad |
| RecetasDeLaAbuela | Una línea por ingrediente, texto libre | 72% | 76% | 22,6% | 24,1% conteo + 40,8% casera | 12,5% |
| recetas-cocina | **Una sola cadena** sin separadores | No fiable | No | 23,8% | 41,9% conteo + 20,9% casera | 12,2% + 1,1% |
| TheMealDB | Pares ingrediente/medida (texto libre), inglés | **No existe** | No | 35% | 30% conteo + 19% cucharas | 10% + 6% |
| IA (prueba de 5) | JSON ya estructurado | Sí | Sí | **64%** | 29% unidad/diente con peso estimado | 7% |

Conclusión útil: **ninguna fuente real supera el ~35% de líneas directas en g/ml**. El resto depende de la tabla `unit_conversions` (peso de un diente de ajo, de un huevo, de una cucharada de harina…). Por eso ese catálogo de conversiones es el cuello de botella de toda la carga, vengan las recetas de donde vengan.

---

## 6. Recetas generadas con IA

Solo se documentan dos cosas, como se pidió: **dónde localizar nombres** de platos tradicionales y **qué estructura** se usará para generarlos "cuando toque". **No se genera ninguna receta aquí.**

### 6.1 Dónde localizar nombres de recetas tradicionales

| Fuente | Qué da | Tamaño (medido 2026-12-03) | Licencia |
|---|---|---|---|
| **Wikipedia ES**, categoría "Platos de España" y sus 20 subcategorías (arroces, cocidos, pescados, sopas, postres…) | Nombres + categoría + definición del plato | 595 páginas (≈500 platos reales tras quitar "Anexo:", festivales y genéricos) | Texto CC BY-SA 4.0 (dato conocido, no releído hoy). Solo se usaría el **nombre** |
| **Wikidata** (plato + país = España) | Lista con identificadores | 150 platos (muy incompleta) | CC0 (dominio público) |
| **Wikilibros ES** (`Gastronomía de España`) | Nombres de platos que ya tienen receta abierta con la que contrastar | ~157 páginas directas | CC BY-SA 4.0 |
| **Listas propias o pedidas al modelo** | Completar lo que falta: croquetas, patatas bravas, gazpacho, lentejas guisadas no están en la categoría "de España" | A demanda | Sin copyright de terceros |
| **Wikipedia (varios idiomas), "Anexo:Platos por país" y categorías "Cocina de …"** (p. ej. Italia, Francia, México, Japón, India, Marruecos…) | Nombres de platos de **cocina internacional** + definición | **No medido**; hay que consultar por país | Texto CC BY-SA 4.0; solo se usaría el nombre |
| **Wikidata, platos en general** (`instance of` plato / receta, con país de origen) | Lista con identificadores y país | **No medido**: España dio 150, así que se espera mucho más con todos los países | CC0 |
| **TheMealDB** (áreas: Italian, Mexican, Japanese, Indian…) | Nombres + área + categoría; ya listados por API | **No medido** (solo se contó el área Spanish: 48) | Atribución; uso en app publicada exige pago (ver 4.5) |
| **Wikilibros ES** (`Categoría:Recetas`, 1.064 páginas, no solo España) | Nombres de recetas con receta abierta con la que contrastar | 1.064 páginas (incluye no recetas) | CC BY-SA 4.0 |
| Títulos de los datasets (RecetasDeLaAbuela, recetas-cocina) | Solo como **lista de frecuencia** de qué platos se cocinan (título, nada más) | Miles | Aplican las dudas de 4.3/4.4: no copiar texto |

**Cambio de alcance:** las pruebas de IA se hicieron solo con Wikipedia ES "Platos de España". Las filas internacionales de arriba son las ubicaciones a explorar; **su tamaño y calidad no se han medido** y faltan reglas por cocina (p. ej. unidades y ingredientes que no existen en el catálogo actual, nombres originales vs. traducidos).

Notas de calidad ya medidas: ~40% de la lista de Wikipedia es repostería local ultra-específica (p. ej. "Rosquillas de San Froilán"), donde el riesgo de que la IA invente es mayor. Recomendación de la prueba: empezar por **~150 platos cotidianos** (arroces, cocidos, legumbres, huevos, pescados, sopas, ensaladas) y dejar la repostería rara para el final.
Muestra de 50 nombres: `pruebas/ia-desde-listas/lista_platos_wikipedia_es.txt`. La lista completa se regenera con la consulta de categorías de es.wikipedia (profundidad 3).

### 6.2 Estructura JSON propuesta para generar recetas

Objetivo: que cada receta generada **se pueda cargar sin reescribirla** en las tablas `recipes`, `recipe_ingredients` y `recipe_steps` (Doc 2), y que el semáforo calcule bien. Idea clave: **el modelo escribe nombres y unidades en texto; un script determinista los traduce a identificadores (UUID) del catálogo** (se trata como en la propuesta de carga: coincide / dudoso / no existe).

```json
{
  "title": "Lentejas con chorizo",
  "wikipedia_title": "Lentejas con chorizo",
  "difficulty": "easy",
  "prep_time_minutes": 60,
  "servings": 4,
  "ingredients": [
    {
      "name": "lenteja pardina",
      "quantity": 320,
      "unit": "g",
      "is_key": true,
      "notes": "peso en seco",
      "sort_order": 1
    },
    {
      "name": "ajo",
      "quantity": 2,
      "unit": "diente",
      "grams_estimate": 10,
      "is_key": false,
      "sort_order": 4
    },
    {
      "name": "sal",
      "quantity": null,
      "unit": "al gusto",
      "is_key": false,
      "sort_order": 9
    }
  ],
  "steps": [
    "Pon las lentejas en remojo...",
    "Sofríe la cebolla..."
  ],
  "source": {
    "origin": "ia_generated",
    "dish_list_source": "es.wikipedia.org (solo el nombre)",
    "reference_urls": [],
    "status": "draft",
    "confidence": "high"
  }
}
```

**Cómo encaja cada campo con la base de datos**

| Campo del JSON | Va a… | Observaciones |
|---|---|---|
| `title` | `recipes.title` | En español |
| `difficulty` | `recipes.difficulty` | Solo `easy` / `medium` / `hard` (enum) |
| `prep_time_minutes` | `recipes.prep_time_minutes` | Total estimado (la prueba separaba prep y cook; en BD solo hay un campo) |
| `servings` | `recipes.servings` | Obligatorio; las cantidades se calculan para estas raciones |
| `ingredients[].name` | `recipe_ingredients.ingredient_id` | Nombre simple y canónico ("ajo", "aceite de oliva"). El script lo casa con `ingredients.name`; si no existe, se propone ficha nueva (ver abajo) |
| `ingredients[].quantity` + `unit` | `recipe_ingredients.quantity` + `unit_id` | Unidad **del catálogo** `units` (g, ml, unidad, diente…). Preferir g/ml |
| `ingredients[].grams_estimate` | no se guarda; alimenta `unit_conversions` | Solo para unidades de conteo. **Decidido:** existe una tabla única de pesos estándar por ingrediente (`unit_conversions`); manda sobre la estimación de cada receta, que solo sirve para proponer filas nuevas |
| `ingredients[].is_key` | `recipe_ingredients.is_key` | Por defecto, `ingredients.is_key_default` |
| `ingredients[].notes` | `recipe_ingredients.notes` | "picado fino", "peso en seco" |
| `sort_order` | `recipe_ingredients.sort_order` | |
| `steps[]` | `recipe_steps` (`step_number`, `instruction`) | Redactados con palabras propias, uno por paso |
| `source.*` | **No existe columna hoy** | Ver propuesta en sección 9 (migración 011: `source_name`, `source_url`) |

**No se genera** (lo calcula el sistema): `kcal_per_serving` y demás nutrición (trigger previsto, DT-003), `status`, `user_id`, `is_draft`, `has_pending_ingredients`.

**Ficha de ingrediente nuevo** (cuando el nombre no exista en el catálogo), para `ingredients` + `unit_conversions`:

```json
{
  "name": "lenteja pardina",
  "category": "Legumbres",
  "base_unit": "g",
  "is_key_default": true,
  "default_unit": "g",
  "kcal_per_100": 0, "protein_per_100": 0, "carbs_per_100": 0, "fat_per_100": 0, "fiber_per_100": 0,
  "conversions": [ { "unit": "cucharada", "to_base_factor": 0, "notes": "" } ]
}
```
(Los ceros son marcadores; los valores reales los propone el modelo y los revisa una persona.)

**Reglas ya identificadas para que el JSON sea válido**
1. Cantidad siempre en g o ml cuando sea posible; conteo solo si es natural (huevo, diente).
2. **Peso comestible (sin hueso ni piel no comestible)** — decidido por Enrique el 2026-12-03. La prueba mostró el problema: el pollo al ajillo salía con ~860 kcal por contar el hueso. Los pesos se expresan siempre como peso neto utilizable; si la compra es con hueso, eso se indica en `notes`.
3. Líneas "al gusto" (`quantity: null`): el motor las trata como no condicionantes si el ingrediente es básico (D-034).
4. **Se añade la unidad "hoja"** (laurel, decidido por Enrique el 2026-12-03). Hasta que exista en `units` (altera el catálogo mínimo de D-034), los JSON pueden usar `unit: "hoja"` y el script de carga la marcará como "unidad nueva pendiente".
5. Marcar `confidence: low` si la página de Wikipedia es corta (más riesgo de inventar) y mantener siempre `status: draft` hasta validar.

**Resultados de la prueba de 5 recetas** (tortilla, salmorejo, lentejas con chorizo, pollo al ajillo, torrijas; 42 líneas): 64% en g/ml; 29% en unidad/diente con peso estimado; 7% imprecisas; **93% convertibles** si se aceptan las estimaciones. Calorías por ración plausibles (320-570 kcal, salvo el caso del hueso). **No se verificó autenticidad contra recetarios ni el encaje de nombres con tu catálogo real** (no se leyó la BD).

**Decisiones de Enrique (2026-12-03):** (1) tabla única de pesos estándar por ingrediente, (2) peso comestible sin hueso, (3) añadir la unidad "hoja".

**Validación propuesta (pendiente de tu aprobación):** reglas automáticas (ratios, kcal/ración, sal ≤ 1,5% del peso…) → contraste con 2-3 recetas abiertas (Wikilibros) → revisión por tu parte de una muestra del 10% → piloto de 30 recetas antes de escalar.

---

## 7. Recomendación (resumen)

Decisión de Enrique (2026-12-03): **no hay una vía principal; todas las fuentes válidas pesan igual**. Fuentes válidas hoy: IA desde listas de platos, Wikilibros, Directo al Paladar, datasets de recetasgratis.net (RecetasDeLaAbuela/recetas-cocina, con las reservas de 4.3/4.4), TheMealDB (472 recetas), datahiveai/recipes-with-nutrition (con nota de riesgo Edamam), recetas propias. La lista siguiente ya **no es un orden de prioridad**: solo recoge el papel que mejor encaja con cada fuente.

1. **IA desde listas de platos (Wikipedia/Wikidata, también cocina internacional):** cantidades ya estructuradas y sin dependencias; sin garantía de autenticidad.
2. **Wikilibros** y **Directo al Paladar** para contrastar y para platos con licencia clara; son pocas pero limpias.
3. **Datasets de recetasgratis.net** (RecetasDeLaAbuela, recetas-cocina) solo como **banco de pruebas** del estandarizador y como inventario de ingredientes/unidades, no como contenido publicado.
4. TheMealDB solo para probar el flujo con una API.
5. Spoonacular, Edamam y MAPA, fuera (por contrato o pago, no por foco).
6. **`datahiveai/recipes-with-nutrition`:** válida por decisión de Enrique; 39.447 recetas, peso en gramos por línea. **Nota de riesgo:** su estructura coincide con la de Edamam (probable origen, que prohíbe copiar y archivar); Enrique lo ha revisado y la valida. TheMealDB completo son solo 472 recetas. RecipeNLG y Recipe1M/Food.com/Kaggle no se han vuelto a probar: sus límites son de licencia, acceso y calidad, no de idioma.

Esto es una lectura de la evidencia, no una decisión. Hay una contrapartida a decidir: más fuentes reales = más contenido "humano" pero estandarizable solo en un 25-65%; más IA = cantidades limpias pero sin garantía de autenticidad.

## 7b. Fuentes de la extracción de 5 recetas (decisión de Enrique, 2026-12-03, D-040)

Fase 1 del plan maestro: 5 recetas por fuente, en formato común y solo a ficheros. Fuentes: IA desde listas de Wikipedia, Wikilibros, Directo al Paladar, RecetasDeLaAbuela, recetas-cocina, TheMealDB y datahiveai/recipes-with-nutrition. **Quedan fuera:** las recetas propias de Enrique (no aportará recetas) y turecetario (no se incluye). Las recetas cargadas serán privadas hasta que exista el flujo de publicación.

## 8. Evaluaciones pendientes

Ninguna. Las tres que estaban en curso ya tienen informe y están incorporadas: Recipe1M+/Food.com/Kaggle (4.10, descartadas), Open Food Facts (4.11, descartada como recetas) y RecipeNLG (4.12, descartada).

---

## 9. Propuestas de actualización de documentos (para que Enrique confirme)

**Estado (2026-12-03, tras confirmar Enrique):** la decisión se registró como **D-038** en el Doc 4 v1.10 (D-036 y D-037 ya estaban ocupadas por la identidad de marca), con una nota en D-034 por la unidad "hoja". El Doc 2 pasa a v1.8 con los campos `source_*` y la unidad "hoja". La migración 011 está escrita en el repositorio (por PR) y **no aplicada** a la base viva. El piloto de carga **no** está autorizado. La tabla de abajo es el plan original; lo ya hecho figura aquí.

Plan original de actualización de documentos (ya ejecutado en lo indicado arriba):

| Doc | Cambio propuesto |
|---|---|
| **Doc 4 (Registro de Decisiones)** | **D-038 (nueva):** carga inicial del catálogo de recetas: alcance (adelanta parte de la Ola 2), fuentes admitidas (IA desde listas de Wikipedia + Wikilibros + Directo al Paladar) y descartadas (Spoonacular, Edamam, MAPA), y condición de uso propio no comercial. |
| **Doc 4** | **D-038 (nueva, con decisiones ya tomadas por Enrique el 2026-12-03):** validación asistida por IA; tabla única de pesos estándar por ingrediente; peso comestible (sin hueso); incorporar la unidad "hoja". Revisión de **D-009** (hoy valida el admin a mano). **Nota:** "hoja" modifica el catálogo mínimo de unidades fijado en D-034 (solo 'unidad' y 'diente'), así que conviene citarlo en D-037 o en una revisión de D-034. |
| **Doc 4** | Registrar la decisión "KitchenBase es de uso propio / no comercial", porque condiciona licencias (CC BY-NC) y la Ola 2 (catálogo comunitario). |
| **Doc 2 (Modelo de Datos)** | Campos de trazabilidad en `recipes` (`source_name`, `source_url`, `license`) → migración 011; cuenta "sistema" como autora (`recipes.user_id` es obligatorio). Alta de la unidad "hoja" en `units` y su dato de conversión (toca D-034; decidido, falta migración y tu permiso para esquema/datos). |
| **Doc 1 (PRD)** | Solo si se añade un flujo de importación o se confirma formalmente el alcance de uso propio. |
| **Deuda técnica** | Nota de que DT-001 y DT-002 bloquean el flujo "usuario propone → admin valida", pero **no** la carga inicial directa. |

**Nota de proceso (CLAUDE.md):** la migración 011 es un cambio de esquema de BD, por lo que requiere tu permiso explícito antes de escribirla.

## 10. Limitaciones de este documento
- Es consolidación de informes ya hechos; **no se repitieron pruebas ni se volvió a abrir ninguna web**.
- Cifras de "líneas estandarizables" proceden de clasificadores automáticos aproximados con muestras muy distintas (de 39 a 154.000 líneas).
- No verificados: términos de recetasgratis.net, texto completo de Edamam, texto de licencia `openrail`, precio actual de TheMealDB, volumen real de Directo al Paladar.
- Informes fuente: `fuentes_recetas_clasificacion.md`, `propuesta_carga_inicial_recetas.md` y `pruebas/*/informe.md`.

---

## 11. Exploración de los listados de Hugging Face y Kaggle (2026-12-03)

Enrique pidió recorrer `huggingface.co/datasets?search=recipe` y `kaggle.com/datasets?search=recipe`. Se leyó con el navegador de su ordenador, solo lectura (sin login en Kaggle). Se excluyen los ya evaluados (somosnlp/recetas-cocina, RecetasDeLaAbuela, RecipeNLG, Recipe1M+, Food.com, Kaggle "Food Ingredients and Recipe Dataset"). Búsquedas HF: `recipe`, `receta(s)`, `cocina`. Kaggle: `recipe`, `recetas española`, `spanish recipes`.

### 11.1 Veredictos

| Dataset | Idioma / volumen | Licencia declarada | Estructura | Veredicto |
|---|---|---|---|---|
| **turecetario/turecetario-recetas** (HF) | Español; 37 recetas completas (14 españolas, resto internacionales) + catálogo de 194 | CC BY-SA 4.0 | **Muy buena**: `cantidad`, `unidad`, `ingrediente`, `nota` por línea; raciones; kcal | 🟡 **Mejor encontrada, pero muy pequeña.** Ver 11.2 |
| **ID3/wikilibros_artesculinarias_recetas** (HF) | Español; 837 filas (753+84) | CC BY-SA 3.0 | Texto libre por línea (`* 125 g de tomate…`); a veces campos vacíos ("Tiempo de preparación (min)") | 🟡 Es Wikilibros ya descargado: **no aporta nada nuevo** frente a 4.2 salvo ahorrar el raspado |
| **belenarbizu/recetas-espanolas** (HF) | Español; 109 recetas tradicionales | Texto "CC-BY-4.0" en el README, sin etiqueta formal | Ingredientes **solo nombres, 0 cantidades** (0 de 578 líneas con número) | ❌ Inútil para el semáforo. Origen de los textos no declarado (parece generada con IA). Sirve como lista de nombres de platos |
| **somosnlp/recetasdelaabuela_it / _genstruct_it** (HF) | Español; >10K | openrail / apache-2.0 | Derivados del mismo RecetasDeLaAbuela, reformateados para entrenar modelos | ❌ Duplican 4.3 (misma procedencia recetasgratis.net) |
| **Frorozcol/ J555/ recetas-cocina**, **iXrst/RecetasSomosNLP**, copias "recetasdelaabuela_it" de otros usuarios (HF) | Español | mit / apache | Copias o forks de los somosnlp | ❌ Duplicados |
| **OSCARcr/recetas_rag_es_v2** y `_chunks_` (HF) | Español; 20.236 filas | Sin licencia ni README | Una sola cadena de texto ("Nombre… Ingredientes… Instrucciones…"); el ejemplo leído es mexicano ("tacos dorados"); origen no declarado | ❌ Peor estructura y sin trazabilidad |
| **datahiveai/recipes-with-nutrition** (HF) | **Inglés**; 39.447 recetas | CC BY-NC 4.0 | Muy estructurado (peso total en g, nutrición, `cuisine_type`), procede de webs (Food Network, etc.) | 🟡 **Reevaluada**: ver 4.13 (candidata principal en inglés) |
| **incrediblecrab/llmmm-recipe-ingredients** (HF) | Multilingüe (incluye `es`); 4,65 M registros | CC BY-NC 4.0 | **Sin cantidades ni pasos**: solo conjuntos de ingredientes canónicos (1.790 nombres) y enlace de origen | ❌ Sin cantidades. Curiosidad: su vocabulario de 1.790 ingredientes podría contrastarse con el catálogo, pero está en inglés |
| Resto de HF (cócteles, rusas, turcas, indonesias, rumanas, alemanas, coreanas, imágenes, RecipeNLG y derivados) | Otros idiomas / inglés | Varias | — | ❌ Fuera del alcance anterior (solo español); **a reevaluar con cocina general** |
| **Kaggle** (692 resultados para `recipe`) | Todo inglés u otros idiomas (Epicurious, Food.com, RecipeNLG, Indian/Indonesian/German, 64k Dishes, "Multi-Cuisine"…) | No leídas (Kaggle mostró solo la lista) | — | ❌ Ninguno en español (criterio anterior; **a reevaluar con cocina general**). Búsquedas `recetas española` = 0 resultados; `spanish recipes` = 5, ninguno es un recetario (hay uno de **productos de Mercadona**, ver abajo) |

### 11.2 turecetario/turecetario-recetas: lo único que merece atención

- **Qué es:** subconjunto abierto de la web turecetario.es. La propia ficha dice que las recetas están **"redactadas en español con ayuda de IA"** y que las 37 publicables son **adaptadas de Wikilibros/Wikibooks** (es decir, su base es la fuente 4.2 que ya tenemos, más reescritura con IA).
- **Muestra leída (las 37):** 357 líneas de ingrediente. Con cantidad y unidad directas g/ml/kg/l/dl: **~22%** (62 g + 7 ml + 4 kg + 5 l/L + 2 dl); conteo (`ud`, `diente`, `hoja`…): **~25%**; medidas caseras (`cda`, `cdta`, `taza`, `pizca`, `puñado`…): **~20%**; sin cantidad (sal, "al gusto"): **22%**; el resto, envases (lata, frasco, botella…) y unidades imperiales (oz, lb, galón) sin convertir.
- **Ventaja real:** ya viene **separado en campos** (cantidad / unidad / ingrediente / nota), así que no hace falta parsear texto. Es el único dataset público con esta forma en español.
- **Problemas:** (1) solo **14 de 37** son españolas; (2) **37 recetas no sirven de base**, el catálogo de 194 trae solo título/enlace/kcal, no ingredientes; (3) CC BY-SA 4.0 exige **compartir igual** si se redistribuye; para uso propio es manejable; (4) las cantidades son estimaciones de IA y mezclan medidas (tazas, onzas), hay que validarlas igual que las generadas por nosotros.
- **Uso razonable:** banco de pruebas del estandarizador en español **y modelo de formato** (su JSON es casi idéntico a la estructura propuesta en 6.2). No cambia la ruta principal.
- **No verificado:** el texto legal completo de CC BY-SA aplicado a obras derivadas de Wikilibros; si la web turecetario.es permite otros usos.

### 11.3 Hallazgos secundarios

- **Mercadona (Kaggle, `FJavierMorales00`, 130 descargas, 292 kB):** productos con precios y categorías, **no recetas**. Posible utilidad futura para el catálogo de ingredientes/compra; origen y licencia no revisados. Fuera del alcance actual.
- **Conclusión global (alcance solo España; ver 11.5 para el alcance ampliado a cocina en general):** HF y Kaggle **no aportan un dataset español con cantidades estandarizadas** que mejore la propuesta actual. Lo disponible en español son copias de recetasgratis.net (ya evaluado), copias de Wikilibros (ya evaluado) y datasets pequeños o sin cantidades. Se refuerza la recomendación de la sección 7: columna vertebral = IA desde listas de Wikipedia + Wikilibros + Directo al Paladar.

### 11.4 Limitaciones de esta exploración
- La búsqueda de HF se hizo con su API pública de listado (desde el navegador de Enrique) además de la página; se miraron ~100 resultados por descargas, no los 503 de `recipe`. Kaggle: solo las primeras 20 de 692 de `recipe`.
- Estadísticas de turecetario calculadas sobre las 37 recetas completas, clasificando por texto de unidad (aproximado). Para belenarbizu se miraron las 109 filas.
- No se descargó nada a disco ni se subió a la BD o al repo.

### 11.5 Revisión: alcance ampliado a cocina en general (2026-12-03)

Enrique amplió el alcance: ya no solo cocina española, sino cocina en general y en cualquier idioma (el español sigue siendo un plus). Se repite el cribado sin filtro de idioma, mirando licencia, origen, volumen y **si las cantidades vienen estructuradas** (cantidad + unidad + ingrediente). Se leyó una fila real de cada dataset desde el navegador de Enrique (solo lectura).

| Dataset | Idioma / volumen | Licencia declarada | Cantidades | Veredicto |
|---|---|---|---|---|
| **turecetario/turecetario-recetas** | es; 37 completas (+194 en catálogo) | CC BY-SA 4.0 | **Estructuradas** (cantidad/unidad/ingrediente/nota) | 🟡 Mejor formato, volumen mínimo (ver 11.2). Subconjunto internacional: 23 de 37 no son españolas (albanesa, belga, sueca…) |
| **AkashPS11/recipes_data_food.com** (copia HF de Food.com) | en; **1.048.543 filas** | `mit` (etiqueta de quien lo subió; origen: scraping de Food.com, ya descartado en 4.10) | Cantidades **separadas de los nombres pero sin unidad** (`"1 1/2"`, `"1/4"`) y listas **desalineadas** en la fila leída (Biryani: 26 cantidades, 25 ingredientes) | ❌ Sin unidad no se puede pasar a g/ml; derechos dudosos |
| **Hieu-Pham/kaggle_food_recipes** | en; ~13K | CC BY-SA 3.0 (declarada, sin origen acreditado) | Texto libre en unidades imperiales (`2¾ tsp.`, `3½–4-lb.`) | 🟡 Es el Kaggle "Food Ingredients" ya visto en 4.10 |
| **corbt/all-recipes** | en; >1 M | sin etiqueta | Una cadena de texto por receta (`Ingredients: - 1 c. firmly packed brown sugar`) | ❌ Sin estructura ni licencia |
| **rahul7star/food-recipes, tiptoghosh/food-recipes-15k** | en; ~15K | apache-2.0 | **Sin cantidades**: solo pasos y `n_ingredients` (derivados de Food.com) | ❌ |
| **amitbenavraham/fitfuel-recipes** | en; 10K-100K | **CC BY 4.0** | Lista de nombres de ingredientes **sin cantidades**; generadas por un modelo (`llama-3.1-8b`); el propio dataset marca discrepancias de calorías | ❌ Sin cantidades |
| **datahiveai/recipes-with-nutrition** | en; 39.447 | CC BY-NC 4.0 (uso propio encaja) | **La mejor estructura técnica**: líneas de ingrediente + ingredientes con peso, peso total en g, nutrición y cocina. Origen: webs comerciales (Food Network…) | 🟡 Candidata técnica; la licencia NC cubre uso propio, pero **no verificada la cadena de derechos** de los textos copiados. Muestra de formato: pendiente de leer ingredientes con peso |
| **mmkocak/turkish-recipes-175K** | tr; 100K-1M | apache-2.0 | Texto libre por línea (`1 su bardağı yulaf`), con nutrición | ❌ Idioma y unidades caseras turcas; origen no leído |
| **d0rj/povarenok_recipes_detail** | ru; 100K-1M | apache-2.0 | Parcial: `{count, name}` con `count` texto (`1 бан.`) o vacío | ❌ Scraping de povarenok.ru sin permiso evidente; unidades vagas |
| **xzm1999/XiaChuFang_Recipe_Corpus** | zh; 1M-10M | mit | Texto libre (`适量`, `半根`) | ❌ Idioma, scraping |
| Otros (RecipeGen, VDR_Cooking_Recipes, qda-recipe-inputs, feyninc/recipes) | varios | varias | Imágenes/vídeo, consultas o configuración, **no recetas con cantidades** | ❌ No aplica |
| **Kaggle** (Food.com, RecipeNLG, Epicurious, "Recipe Dataset over 2M"…) | en | no leída ficha por ficha | Texto libre inglés | ❌ Los grandes son los ya descartados (4.10, 4.12); el resto, mismo patrón |

**Lectura global.** Ampliar el alcance **no cambia la conclusión**: lo que escasea no es volumen de recetas (hay millones), sino **cantidades con unidad estructuradas y derechos claros**. Los datasets grandes en inglés vienen de webs raspadas y con unidades imperiales en texto libre, o directamente sin unidad. El único con estructura buena y licencia abierta clara es turecetario (pequeño); el único grande con estructura técnica buena es datahive (NC, origen web). Para uso propio, **datahiveai/recipes-with-nutrition** es la candidata a revisar con más detalle si Enrique quiere ampliar fuentes en inglés (habría que traducir nombres a los ingredientes del catálogo español).

**No verificado en esta revisión:** fichas de licencia de Kaggle (el listado no las muestra); ingredientes con peso de datahive (se leyó la ficha y las columnas, no una fila completa); licencia real de cada copia en HF (las etiquetas las pone quien sube el dataset).

## 12. Licencias de las fuentes abiertas para la tabla de pesos (comprobadas el 2026-12-03)

Enrique pidió comprobar BEDCA y USDA antes de construir la tabla única de pesos. Solo lectura, desde el navegador de su ordenador.

| Fuente | Resultado | Fuente de la comprobación |
|---|---|---|
| **USDA FoodData Central** | **Verificado:** "USDA FoodData Central data are in the public domain and they are not copyrighted. They are published under CC0 1.0 Universal (CC0 1.0). No permission is needed for their use, but we request that users list FoodData Central as the source". Apta para uso propio y también comercial; pide citar la fuente. | Texto de la página de inicio https://fdc.nal.usda.gov/ |
| **BEDCA** (AESAN) | **Derechos reservados:** la portada de https://www.bedca.net/bdpub/ dice "Copyright © 2007 [Consorcio BEDCA y Agencia Española de Seguridad Alimentaria y Nutrición], todos los derechos reservados". Sus condiciones de uso están en `UsoBD.pdf`, **que no pude leer** (el PDF no tiene texto extraíble). La página de datos abiertos de la AESAN lista BEDCA sin licencia. | https://www.bedca.net/bdpub/ y https://www.aesan.gob.es/en/datos-abiertos/alimentos-y-bebidas |

**Conclusión:** la base segura para la tabla de pesos es **USDA FoodData Central (CC0)**. BEDCA **no se usa** hasta que Enrique o yo leamos `UsoBD.pdf` y confirmemos qué permite. **Comprobación de pesos por pieza (2026-12-03, API de FoodData Central, conjunto SR Legacy):** sí hay pesos por pieza. Huevo entero crudo: large 50 g (medium 44, extra large 56). Ajo: 1 diente = 3 g. Cebolla: media 110 g, grande 150 g. **Laurel: sin peso por hoja** (solo 1,8 g por cucharada desmenuzada). Zanahoria, pimiento verde y piel de limón no aparecieron con la búsqueda usada; hay que repetirla con otros nombres.

**Regla de Enrique (2026-12-03): ante discrepancias, prevalece siempre la fuente externa más fiable y formal.** Aplicada: huevo = 50 g (USDA), no los 60 g sembrados en la migración 010 ni los 55 g de un borrador; ajo = 3 g frente a los 5 g de la 010. Alinear los valores sembrados requiere una migración de datos posterior, no aplicada sin su confirmación.

**Pesos por pieza completados (2026-12-03, a petición de Enrique: lo que USDA no da, búsqueda online).** La API de FoodData Central devolvió 429 (límite de la clave DEMO_KEY), así que se leyeron las porciones USDA SR Legacy a través del espejo tools.myfooddata.com (mismos datos USDA, intermediario no oficial; conviene reverificar con clave propia de api.data.gov):

| Ingrediente (FDC id) | Porción USDA | Gramos | Estado |
|---|---|---|---|
| Zanahoria cruda (170393) | 1 mediana | 61 | Válido para `unidad` (grande 72, pequeña 50) |
| Pimiento verde crudo (170427) | 1 mediano | 119 | Válido para `unidad` (grande 164, pequeño 74) |
| Piel de limón (167749) | 1 cucharada 6 g; 1 cucharadita 2 g | 6 / 2 | Solo por volumen; **sin peso por fruta**, no sirve para `unidad` |
| Laurel seco (170917) | 1 cucharadita desmenuzada 1 g | n/d | **Sin peso por hoja** en USDA; búsqueda online solo da cifras de sitios no oficiales (~0,2-0,6 g), sin fuente formal |

**Aviso:** ninguno de estos ingredientes existía en el catálogo vivo (23 ingredientes; solo hay "Pimiento rojo"), así que no se puede añadir su fila en `unit_conversions` sin dar antes de alta el ingrediente (categoría y unidad base obligatorias). Pendiente de decisión de Enrique. Cuenta Administrador: es la cuenta de Enrique en `auth.users` (se registra en memoria del proyecto; no hay tabla de roles que migrar).

**Regla de prioridad (Enrique, 2026-12-03):** fuente externa > fuente propia; fuente oficial > extraoficial; se aplica cuando faltan datos o hay varios. Corrección de pesos preparada como migración 012 (huevo 50 g, ajo 3 g; cebolla pasa a 110 g (mediana USDA; regla: unidad genérica = tamaño mediano USDA); "hoja" sin peso porque USDA no lo da). No aplicada.

**Autoría:** las recetas cargadas La cuenta Administrador es la cuenta actual de Enrique. llevan como autor la cuenta "Administrador"; el crédito se muestra como "Administrador (Fuente)", p. ej. "Administrador (El Cocinista)".

**Actualización (2026-12-03, decisión de Enrique):** se dan de alta solo Zanahoria (61 g) y Pimiento verde (119 g) mediante la migración 013, con nutrición sin rellenar. Laurel y piel de limón esperan a tener fuente formal.

## Condiciones comprobadas (2026-12-04, D-043)

El registro de licencias que usa el programa está en `tools/recipe_harvest/config/fuentes.json` (licencia, condiciones y fecha por fuente). Cada receta guarda además su fuente y licencia (`source.license`).

- **Directo al Paladar (Webedia)**: CC BY-NC 3.0 ES ([condiciones](https://weblogs.webedia.es/condiciones-uso.html)). "Comercial" incluye cualquier página con publicidad. La atribución exige enlace directo. Algunas fotos y vídeos están excluidos: no se copian imágenes. Su robots.txt permite las páginas de recetas y publica mapas del sitio.
- **recetasgratis.net**: hoy redirige a recetas.elperiodico.com (STREET PRESS S.L.). Todos los derechos reservados. La cláusula 7.5 permite copias personales y privadas; la 7.8 se reserva expresamente la minería de textos y datos. **Decisión de Enrique (2026-12-04):** sus recetas se cargan con normalidad, para todo, con la fuente y la licencia registradas, para poder cambiarlo si hace falta. Riesgo aceptado (D-043).

