# Examen fijo de ingredientes

106 líneas reales sacadas de las 35 recetas de muestra (todas las fuentes salvo las recetas escritas por IA), con la respuesta correcta escrita a mano. Sirve para poner nota, con números, a cualquier forma de trocear ingredientes: reglas, modelo local o Claude.

**Está sesgado a lo difícil a propósito**: solo 12 líneas son "fáciles" (tipo "250 g de harina"); en una receta real son el 70-80 %. La nota de aquí no es la nota del mundo real: sirve para comparar métodos entre sí.

## Ficheros
- `examen_ingredientes.jsonl`: una línea por ingrediente: texto original, fuente, idioma, tipo de dificultad y respuesta esperada (cantidad, unidad, nombre, nota, opcional).
- `corregir_examen.py`: pone la nota. `python corregir_examen.py pred_X.jsonl -v` (el `-v` enseña los fallos).
- `reglas_base.py`: troceador por reglas, sin IA. Nota actual: **61 %** de líneas perfectas (12/12 fáciles, 0/7 alternativas, 4/12 medidas dobles).
- `prueba_modelo_local.py`: pasa el examen a un modelo de Ollama en el PC. Solo librería estándar de Python.

## Criterios de las respuestas (aceptados por Enrique el 2026-12-04)
1. **Medida doble** ("1 taza (200 g) de azúcar"): manda la medida en gramos o ml; la otra va a la nota.
2. **"Cucharada de postre"** = cucharadita.
3. **Alternativas** ("mantequilla o aceite"): el primero es el ingrediente; el segundo va a la nota.
4. **Erratas evidentes** se corrigen ("100 granos de azúcar" = 100 gramos; "cebollas medinas" = medianas).
5. **"6count Jamón de York"**: lonchas, por el contexto de la receta.
6. **Sin cantidad** ("Sal", "Hojaldre"): cantidad y unidad vacías; nunca se inventa.
7. Nombres en el idioma original, en singular cuando es natural.

Algunas unidades del examen (vaso, chorro, puñado, loncha, libra, onza…) no están en el catálogo de la app; el examen mide si se entiende la línea, no si la unidad existe. Convertirlas es el paso siguiente.

## Examen de recetas completas (D-043)
- `examen_recetas.jsonl`: 10 recetas reales completas (4 de Directo al Paladar, 3 de Wikilibros, 3 de TheMealDB; 83 líneas), con raciones, tiempo y, para cada línea, la respuesta esperada y su equivalente en gramos o ml cuando la unidad es métrica.
- `prueba_recetas.py`: `python -m examen.prueba_recetas [--simple] [--umbral N]`. Pone nota por receta: raciones, tiempo y errores graves (cantidad, unidad o gramos mal en una línea). Nombre mal es error leve. Las líneas que van a dudas no cuentan como error: las revisa una persona. Escribe `informe_recetas.md`.
- Una receta aprueba si raciones y tiempo están bien y tiene como mucho N errores graves. **Enrique fijó N = 0** (2026-12-04). Resultado con el 9B + segunda opinión: 10 de 10, 0 errores graves, 9 líneas a dudas.
- Con reglas solas (sin modelo) aprueban 9 de 10 con 0 errores graves, pero 52 de 83 líneas van a dudas: el modelo tiene que bajar ese número sin añadir errores.

## Examen de dudas y comparación de instrucciones
- `examen_dudas.jsonl`: 160 líneas de las tandas 7-9 con la respuesta que aprobó Enrique. Una cuarta parte de esas respuestas no puede salir "limpia" del modelo por diseño (decisiones como laurel → hoja o "30 Queso" → gramos): las resuelven los patrones.
- `python -m examen.comparar_prompts --exam examen/examen_dudas.jsonl --variants base fewshot hint --repeats 1`: cuenta buenas, malas-mudas (pasan los controles pero están mal) y dudas. Con `--con-codigo` aplica las correcciones de código de `troceo.fix_with_code`. Con temperatura 0, repetir no cambia nada: basta una pasada.
- Resultado del 13-12-2026 (9b): las variantes de instrucciones no mejoran en conjunto; se mantiene `base`.
