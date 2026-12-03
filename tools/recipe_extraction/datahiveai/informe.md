# datahiveai/recipes-with-nutrition: muestra de 5 recetas

Fecha: 2026-12-03. Autoría en las recetas: "Administrador (datahiveai)". Nada se ha cargado en Supabase.

## Qué se hizo
Se leyeron los primeros 40 MB del CSV (3.673 recetas de 39.447) desde el ordenador de Enrique, porque mi entorno no puede llegar a Hugging Face. Se eligieron 5 recetas de 5 cocinas distintas (americana, francesa, italiana, sudamericana, "world") con 4 a 12 ingredientes y gramos en todas las líneas. Ficheros `1_…json` a `5_…json`. El script es `extract_datahiveai.py` (solo librería estándar; la URL del CSV es `recipes-with-nutrition.csv`).

## Cobertura de campos (en las 5 recetas)
| Campo | Cobertura |
|---|---|
| Título, raciones, cocina, tipo de comida, tipo de plato | 5 de 5 |
| Ingredientes con gramos | 40 de 40 líneas (100%) |
| Ingredientes con cantidad y unidad | 37 de 40 (92,5%); las 3 restantes son "al gusto" (sal, pimienta) |
| **Pasos de preparación** | **0 de 5: el dataset no tiene ninguna columna de pasos**, solo la URL original |
| Tiempo de preparación | 0 de 5 (no existe la columna) |
| Fuente, URL y licencia | 5 de 5 |

## Problemas
1. **Sin pasos.** Para tener receta completa habría que escribirlos o ir a la web original (y respetar sus derechos). Es el mayor límite de esta fuente.
2. Unidad "<unit>" para piezas (huevos, cebollas, laurel): 5 de 40 líneas. En el formato común va como `unit` con la marca `countable_piece`.
3. Líneas "al gusto" vienen con cantidad 0 y unidad vacía, pero con gramos inventados (p. ej. sal 8,2 g). Marcadas `no_quantity`; los gramos no son fiables.
4. Ruido de la web en el texto original: en la feijoada, 10 de 11 líneas empezaban por "unchecked" (se ha quitado en la muestra).
5. Gramos dudosos: "1 slice 200 g de carne curada" da 2,8 g; "un chorrito de refresco" da 369 g.
6. Las calorías son del total de la receta, no por ración (feijoada: 6.491 kcal para 7 raciones), aunque la ficha habla de "por ración".
7. Cocina, tipo de comida y plato llegan como texto con JSON dentro; en la muestra ya son listas. El script original no lo decodifica y empareja la línea original con el ingrediente por posición (cada ingrediente trae su propio campo `text`, más seguro): mejoras pendientes si se amplía la extracción.
8. Sesgo: 4 de 5 recetas son de EE. UU. o Europa; "world" no es una cocina concreta. Una de las 5 es un cóctel con alcohol.

## Licencia
La ficha declara CC BY-NC 4.0 y se apoya en "fair use" para investigación y educación no comerciales; encaja con uso propio no comercial. La ficha no cita a Edamam. **Nota de riesgo:** la estructura coincide con la API de Edamam, cuyos términos prohíben copiar y archivar; es probable (no confirmado) que venga de ahí. Enrique ya lo revisó y validó la fuente. Las recetas originales pertenecen a webs comerciales (Food Network, etc.), así que conviene guardar siempre el enlace de origen.
