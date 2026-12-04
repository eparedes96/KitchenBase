# Examen fijo de ingredientes

106 líneas reales sacadas de las 35 recetas de muestra (todas las fuentes salvo las recetas escritas por IA), con la respuesta correcta escrita a mano. Sirve para poner nota, con números, a cualquier forma de trocear ingredientes: reglas, modelo local o Claude.

**Está sesgado a lo difícil a propósito**: solo 12 líneas son "fáciles" (tipo "250 g de harina"); en una receta real son el 70-80 %. La nota de aquí no es la nota del mundo real: sirve para comparar métodos entre sí.

## Ficheros
- `examen_ingredientes.jsonl`: una línea por ingrediente: texto original, fuente, idioma, tipo de dificultad y respuesta esperada (cantidad, unidad, nombre, nota, opcional).
- `corregir_examen.py`: pone la nota. `python corregir_examen.py pred_X.jsonl -v` (el `-v` enseña los fallos).
- `reglas_base.py`: troceador por reglas, sin IA. Nota actual: **61 %** de líneas perfectas (12/12 fáciles, 0/7 alternativas, 4/12 medidas dobles).
- `prueba_modelo_local.py`: pasa el examen a un modelo de Ollama en el PC. Solo librería estándar de Python.

## Criterios que he decidido al escribir las respuestas (revísalos)
1. **Medida doble** ("1 taza (200 g) de azúcar"): manda la medida en gramos o ml; la otra va a la nota.
2. **"Cucharada de postre"** = cucharadita.
3. **Alternativas** ("mantequilla o aceite"): el primero es el ingrediente; el segundo va a la nota.
4. **Erratas evidentes** se corrigen ("100 granos de azúcar" = 100 gramos; "cebollas medinas" = medianas).
5. **"6count Jamón de York"**: lonchas, por el contexto de la receta.
6. **Sin cantidad** ("Sal", "Hojaldre"): cantidad y unidad vacías; nunca se inventa.
7. Nombres en el idioma original, en singular cuando es natural.

Algunas unidades del examen (vaso, chorro, puñado, loncha, libra, onza…) no están en el catálogo de la app; el examen mide si se entiende la línea, no si la unidad existe. Convertirlas es el paso siguiente.
