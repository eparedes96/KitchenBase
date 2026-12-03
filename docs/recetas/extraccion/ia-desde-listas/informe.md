# Extracción de 5 recetas: IA desde listas de platos de Wikipedia

Fecha: 2026-12-03. Solo ficheros: no se ha tocado Supabase. Autoría: "Administrador (IA)". Todas las recetas están marcadas BORRADOR.

## Qué se hizo
Se eligieron 5 platos de cocinas distintas, con un plato dulce y uno de caldo: pozole rojo (México), pad thai (Tailandia), musaka (Grecia), risotto a la milanesa (Italia) y tarta Tatin (Francia). La IA escribió cada receta con su conocimiento general, sin copiar texto de ninguna web. De Wikipedia solo se toma el nombre del plato.

**Limitación importante:** desde este entorno Wikipedia está bloqueada. No se pudo leer la definición de cada plato para dársela a la IA como contexto (lo que proponía la prueba anterior), ni comprobar que los enlaces existen. Por eso `source.url_verified` es `false` en las cinco.

## Formato común (v1.0)
Un fichero por receta con: `title`, `language`, `cuisine`, `servings`, `prep_min`, `cook_min`, `ingredients[]` (`name`, `raw_text`, `quantity`, `unit`, `grams_estimate` si la unidad no es g/ml, `optional`), `steps[]` y `source` (`origin`, `url`, `url_verified`, `license`, `author_credit`), más `review_status`. Unidades permitidas: g, ml, unidad, diente, hoja, pizca. Peso siempre comestible, sin hueso.

## Cobertura de campos
| Campo | Cobertura |
|---|---|
| Nombre, raciones, tiempos, pasos | 5 de 5 |
| Ingredientes con cantidad y unidad | 56 de 56 líneas |
| Líneas ya en g o ml | 41 de 56 (73 %) |
| Líneas con equivalente en gramos dado por la IA (unidad, diente, pizca) | 15 de 56 (27 %) |
| Fuente, licencia y crédito | 5 de 5; enlace sin verificar |
| Calorías y nutrientes, imagen, etiquetas | no incluidos por la fuente |

## Problemas encontrados
- **Enlaces sin verificar** por el bloqueo de Wikipedia (el de la musaka puede tener otra grafía en la Wikipedia real).
- **Pesos de unidades estimados por la IA** (cebolla 150 g, lima 60 g, chile guajillo 5 g…): no son de una tabla abierta. Habría que sustituirlos por la tabla de pesos estándar en la fase del traductor.
- **Ingredientes que probablemente no están en el catálogo** (23 ingredientes hoy): maíz pozolero, chiles secos, tamarindo, salsa de pescado, azafrán, kefalotyri, caldo de carne, entre otros. No se ha comparado con la base de datos real; es una suposición mía.
- **Autenticidad no contrastada.** Las proporciones son plausibles, pero no se han comparado con ningún recetario. Claude revisando a Claude no es una verificación independiente.
- Tres líneas son "pizca" (nuez moscada, pimienta, sal en la tarta); es la parte menos precisa.

## Cómo se verifican las cantidades
El script `scripts/recetas/verify_extracted_recipes.py` comprueba para cada receta: campos obligatorios, unidades permitidas, gramos por ración (120 a 900), sal por debajo del 1,5 % del peso total y calorías por ración (250 a 900) con una tabla aproximada por 100 g. Es un filtro de errores gordos (5 kg de sal, 3000 kcal por ración), no una validación nutricional.

| Receta | Líneas | Gramos/ración | kcal/ración | Sal | Resultado |
|---|---|---|---|---|---|
| Pozole rojo | 12 | 718 | 523 | 0,35 % | pasa |
| Pad thai | 14 | 339 | 651 | 0 % | pasa |
| Musaka | 17 | 553 | 695 | 0,48 % | pasa |
| Risotto a la milanesa | 8 | 436 | 549 | 0,29 % | pasa |
| Tarta Tatin | 5 | 185 | 384 | 0,02 % | pasa |

Que pasen el filtro no demuestra que sean correctas. Para fiarse haría falta contrastar con 2 o 3 recetas reales del mismo plato y que una persona revise una muestra.

## Lectura
Fuente rápida, barata y con cantidades casi siempre ya en g/ml (73 %), sin depender de webs de terceros. Su punto débil es que no hay nada externo que respalde la receta y que los pesos de las unidades los pone la propia IA.
