# Extracción de TheMealDB: 5 recetas de cocina variada

Fecha: 2026-12-03. Nada se ha subido a Supabase (piloto no autorizado). Autoría de cada receta: "Administrador (TheMealDB)".

## Qué se ha hecho
- Recetas (cocinas distintas, por id oficial de la API): Teriyaki Chicken Casserole (japonesa, 52772), Spicy Arrabiata Penne (italiana, 52771), Corba (turca, 52977), Escovitch Fish (jamaicana, 52944) y Cajun spiced fish tacos (etiquetada mexicana, 52819). No he repetido las 5 españolas de la prueba anterior.
- Solo endpoint oficial `lookup.php?i=ID`, con pausa de 0,3 s. Como el entorno en la nube bloquea el dominio, las llamadas se hicieron desde el navegador del ordenador de Enrique.
- Ficheros: `crudo/` (respuesta original de la API) y un JSON por receta en el formato común (esta carpeta). El script que convierte está en el repositorio: `scripts/recipes/themealdb_extract.py`.

## Formato común (borrador de esta fuente)
`source` (nombre, id, enlaces, licencia, origen original), `author_credit`, `title`, `language`, `cuisine`, `category`, `tags`, `servings`, `time_minutes`, `ingredients[]` (texto original, nombre en inglés, cantidad, unidad, tipo de medida, cantidad en g/ml cuando se puede, nota) y `steps[]`.

## Cobertura de campos
| Campo | Resultado |
|---|---|
| Título, cocina, categoría | 5 de 5 |
| Etiquetas | 5 de 5 (alguna errónea: la arrabbiata viene etiquetada "Curry") |
| Ingredientes con medida | 59 de 59 líneas |
| Pasos | 5 de 5, en texto libre en inglés |
| Raciones | 0 de 5: la API no las trae |
| Tiempo | 0 de 5: la API no lo trae |
| Enlace de origen original | 3 de 5 (findingtimeforcooking.com, africanbites.com, realfood.tesco.com); las otras 2 no indican origen |

## Calidad de las cantidades (59 líneas)
| Tipo | Líneas | Qué implica |
|---|---|---|
| Volumen (tazas, cucharas) | 29 (49%) | Pasan a ml con tabla fija. Asumí taza y cuchara de EE. UU.; para sólidos (lentejas, azúcar, arroz) hace falta además la densidad del ingrediente |
| Peso (libras) | 2 (3%) | Pasan a g directamente |
| Conteo (3 dientes, 2 pechugas) | 24 (41%) | Necesitan peso por ingrediente |
| Imprecisas ("pinch", "sprinkling") | 3 (5%) | Hay que decidir criterio |
| No interpretadas ("1 x 300ml" de salsa) | 1 (2%) | A mano |

Solo el 3% entra directo en g y el 49% pasa a ml, pero casi la mitad de ese volumen son sólidos que exigen su densidad. Ingredientes en inglés (p. ej. "tomato puree", "little gem lettuce"); hay que casarlos con el catálogo en la fase de traducción.

## Problemas detectados
- Medidas en texto libre, con adjetivos mezclados ("1 clove peeled crushed", "1 sliced"): el script los pasa a nota.
- "Water", "vegetable stock" y similares entran como volumen sin más, y en el texto aparecen pasos que mencionan ingredientes no listados (aceite en Corba).
- Etiquetas de cocina discutibles (tacos cajún como "Mexican").
- Los pasos son texto copiado de terceros: conviene reescribirlos antes de publicar.

## Licencia (verificada hoy en la prueba previa; no es asesoramiento legal)
- La clave gratuita no permite publicar en tiendas de apps; hace falta la suscripción de pago y citar a TheMealDB como fuente.
- La API permite copiar y modificar su contenido, pero los términos excluyen contenido de terceros sin permiso. 3 de las 5 recetas citan un origen de terceros; ninguna marca Creative Commons.
- Para uso privado de Enrique (piloto privado) no hay problema práctico; para publicar, pagar, citar y reescribir pasos.

## Valoración
Muy fácil de extraer y estructura estable, pero sin raciones ni tiempos, con medidas en inglés y de licencia delicada para publicar. Sirve bien como prueba del flujo y para variedad de cocinas.
