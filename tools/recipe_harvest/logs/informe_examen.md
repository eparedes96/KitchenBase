# Informe del examen de ingredientes (2026-12-04)

## 1. Entorno

| Dato | Valor |
|---|---|
| Ollama | 0.40.19 |
| Escucha | `127.0.0.1:11434` (solo localhost, PID 1260). `OLLAMA_HOST` no definida |
| GPU | NVIDIA GeForce RTX 3060, 12 288 MiB, driver 621.14 |
| Python usado | Anaconda base `C:\ProgramData\anaconda3\python.exe` (3.12.4), con `-X utf8` |
| Python por defecto en PATH | `C:\Python314\python.exe` (3.14.5). **No** es el de Anaconda: hay que llamar al de Anaconda por su ruta |
| Modelos | `qwen3.5:9b` (6,6 GB en disco, 5,6 GB cargado) y `qwen3.5:4b` (3,3 GB / 3,1 GB). Las etiquetas pedidas existían |
| Reparto | `ollama ps`: ambos **100 % GPU**, contexto 4096. Caben los dos a la vez en la tarjeta |

## 2. Tests de la guarda

`python -m unittest discover tests -v`: **3/3 OK** (`test_inside_is_allowed`, `test_network`, `test_parent_escape_is_blocked`). Repetidos tras el cambio en `pinche.py`: siguen 3/3 OK.

## 3. Cambio en `cosecha/pinche.py` (esquema JSON)

Con el esquema original (`"quantity": {"type": ["number", "null"]}`) el modelo respondía **cantidad vacía en líneas que sí la tienen**: "3 Dientes de ajo" daba `quantity: null, unit: diente`. 22 respuestas inválidas en el 9b y 12 en el 4b, todas por eso. Lo comprobé aislado, en memoria y con 6 líneas:

| Variante | Resultado |
|---|---|
| `["number","null"]` (original) | 6/6 null |
| `anyOf [number, null]` | 6/6 null |
| `number` + "0 si no hay cantidad" | sigue dando 0 en "3 Dientes de ajo" |
| `number` sin ninguna opción de "vacío" | correcto |

Cambio aplicado (copia del original en `logs/pinche_esquema_original.py.txt`):
- `quantity` siempre es un número; `unit` es una de las unidades o `""`; `note` es texto o `""`.
- `unit = ""` significa "sin cantidad": `_empty_to_none()` lo pasa a `None` y anula la cantidad. Una cantidad 0 con unidad real se pasa a `None` y `validate()` la rechaza.
- `validate()` y `guard.py` **no se han tocado**.
- Prompt: solo cambian las líneas de quantity, unit y note para encajar con lo anterior.

## 4. Resultados

Examen: 106 líneas (72 en español, 34 en inglés), sesgado a lo difícil a propósito.

| Método | Línea perfecta | Cantidad | Unidad | Nombre | Tiempo total | s/línea | Inválidas |
|---|---|---|---|---|---|---|---|
| **Reglas** | **65/106 (61,3 %)** | 94 (88,7 %) | 91 (85,8 %) | 71 (67,0 %) | 0,1 s | 0,001 | 0 |
| qwen3.5:9b (esquema corregido) | 53/106 (50,0 %) | 91 (85,8 %) | 90 (84,9 %) | 70 (66,0 %) | 112 s | 1,06 | 0 |
| qwen3.5:4b (esquema corregido) | 44/106 (41,5 %) | 72 (67,9 %) | 82 (77,4 %) | 69 (65,1 %) | 57 s | 0,54 | 0 |
| qwen3.5:9b (esquema original) | 48/106 (45,3 %) | 77 (72,6 %) | 94 (88,7 %) | 69 (65,1 %) | 174 s* | 1,64* | 22 |
| qwen3.5:4b (esquema original) | 35/106 (33,0 %) | 59 (55,7 %) | 84 (79,2 %) | 67 (63,2 %) | 67 s | 0,63 | 12 |

\* Incluye en torno a un minuto de carga inicial del modelo en la GPU.

### Por idioma (línea perfecta)

| Método | Español (72) | Inglés (34) |
|---|---|---|
| Reglas | 47 (65,3 %) | 18 (52,9 %) |
| 9b | **50 (69,4 %)** | 3 (8,8 %) |
| 4b | 41 (56,9 %) | 3 (8,8 %) |

**Lo más importante**: el 9b **traduce al español los nombres en inglés** ("2 onions" → "cebolla"), aunque el prompt pide el idioma original. En 23 de las 34 líneas en inglés acierta cantidad y unidad pero falla solo el nombre por traducirlo. En español ya gana a las reglas. Si se arregla la traducción (prompt, o aceptar nombres traducidos), el 9b rondaría el 70 %.

### Por categoría (línea perfecta)

| Categoría | n | Reglas | 9b | 4b |
|---|---|---|---|---|
| easy | 12 | 12 | 11 | 6 |
| household | 17 | 16 | 10 | 9 |
| count | 20 | 13 | 8 | 7 |
| double_measure | 12 | 4 | 6 | 4 |
| alternative | 7 | 0 | **5** | 3 |
| fraction | 7 | 5 | 1 | 3 |
| no_quantity | 7 | 3 | 1 | 1 |
| typo | 4 | 2 | 3 | 4 |
| count_ambiguous | 4 | 2 | 2 | 2 |
| household_tricky | 4 | 3 | 2 | 1 |
| imperial | 3 | 3 | 1 | 1 |
| words_number | 2 | 0 | 1 | 1 |
| compound | 2 | 0 | 0 | 1 |
| no_quantity_tricky | 1 | 0 | 1 | 1 |
| optional | 1 | 1 | 1 | 0 |
| range | 1 | 1 | 0 | 0 |
| regional | 1 | 0 | 0 | 0 |
| noise | 1 | 0 | 0 | 0 |

Los modelos ganan donde hace falta entender (alternativas, medidas dobles, erratas) y pierden en lo mecánico (fracciones, conteos, unidades imperiales), sobre todo por la traducción y por convertir unidades sin que se les pida.

## 5. Los 10 fallos más instructivos del mejor modelo (qwen3.5:9b)

| # | Línea | Esperado | Obtenido | Qué enseña |
|---|---|---|---|---|
| 35 | `2 onions, chopped` | 2 unidad onion | 2 unidad **cebolla** | Traduce el nombre: es la causa nº 1 de fallos (23 líneas) |
| 70 | `1 pound penne rigate` | 1 libra | **453.6 gramo** | Convierte unidades por su cuenta, aunque "libra" está en la lista |
| 4 | `1kg Carne picada`* | 1 kilogramo | 1000 gramo* | Igual: pasa kg a g sin que se le pida (*esquema original) |
| 89 | `1 botella de cava (70 cl)` | 700 mililitro | **70** mililitro | Pone la unidad ml pero no multiplica cl×10 |
| 87 | `1/3 de taza (80 ml) de nata líquida` | 80 mililitro | **0.33** mililitro | Mezcla las dos medidas: número de una, unidad de otra |
| 52 | `1 pizca de sal` | 1 pizca | **0.01** pizca | Se inventa que una pizca es "poco" |
| 31 | `1/4 de zapallo criollo` | 0.25 unidad | 0.25 **litro** | Sin unidad escrita no elige "unidad" para piezas |
| 75 | `Hojaldre` | sin cantidad | **1 unidad** | Inventa cantidad cuando no hay (también "agua muy fría" → 1 litro) |
| 103 | `Opcionales: apio, perejil, albahaca, puerro` | sin cantidad | 1 unidad | Inventa cantidad en una lista sin números |
| 37 | `2 bay leaves` | 2 hoja | 2 **rama** | Elige mal la unidad (y además traduce: "hoja de laurel") |

## 6. Conclusiones

1. Con el prompt actual, **las reglas (61 %) ganan a ambos modelos**, y además son instantáneas.
2. El 9b es claramente mejor que el 4b (+8,5 puntos) y su velocidad, ~1 s por línea, es aceptable para una cosecha nocturna.
3. Lo que falla es sobre todo **corregible con el prompt**: no traducir, no convertir unidades, cl→ml multiplicando, no inventar cantidades. En español el 9b ya supera a las reglas.
4. Un camino natural sería combinar los dos: reglas para las líneas fáciles y el modelo solo para las difíciles (alternativas, medidas dobles, erratas).

## Ficheros

- `examen/pred_reglas.jsonl`, `examen/pred_qwen3.5_9b.jsonl`, `examen/pred_qwen3.5_4b.jsonl`: predicciones finales.
- `examen/pred_qwen3.5_*_esquema_original.jsonl`: primera pasada con el esquema original.
- `logs/nota_*.txt`: notas completas con todos los fallos. `logs/run_*.txt`: salida de cada pasada.

---

# Ronda 2 (2026-12-04)

## Cambios

- **`cosecha/pinche.py`**: el prompt tiene reglas nuevas (no traducir, no convertir unidades salvo cl→ml ×10, no inventar cantidades, "pizca" sola = 1 pizca) y 6 ejemplos inventados que **no** están en el examen (comprobado): conteo en inglés, medida doble con gramos, alternativa "A o B", línea sin cantidad, cl→ml y libra sin convertir. El esquema solo-número se mantiene. `ask()` devuelve la respuesta tal cual; la nueva `normalize(pred)` (unit "" → sin cantidad) la llaman `prueba_modelo_local.py` y `prueba_hibrida.py` antes de `validate()`, que no cambia.
- **`cosecha/reglas.py`** (nuevo): `parse()` se ha movido aquí y devuelve `(pred, confident)`. `confident` sigue los criterios pedidos: empieza por número; hay unidad reconocida o el resto es un nombre "limpio"; no contiene " o ", " or ", "(", ",", ":", "opcional", "optional", "/" tras el primer token, ni rangos "1-2"; y no es "count" → unidad. `examen/reglas_base.py` ahora importa de ahí y su salida es **idéntica byte a byte** a la de antes.
- **`examen/prueba_hibrida.py`** (nuevo): reglas si `confident`; si no, el 9b (normalize + validate); si la respuesta del modelo no vale, se usa la de las reglas y se marca `dudas`.
- **`cosecha/ejecutar.py`** (nuevo, con el contenido exacto pedido). Ejecutado con `python -E -s -m cosecha.ejecutar`: código de salida 0 y `logs/ejecuciones.log` dice `2026-12-04T01:30:11 run skipped: no approved sources in config/settings.json`.
- Copias de la ronda 1: `examen/pred_qwen3.5_{9b,4b}_ronda1.jsonl`, `logs/nota_{9b,4b}_ronda1.txt`, `logs/run_{9b,4b}_ronda1.txt`.

Tests de la guarda tras todos los cambios: **3/3 OK**.

## Resultados

| Método | Línea perfecta | Cantidad | Unidad | Nombre | Español (72) | Inglés (34) | Tiempo | s/línea | Inválidas |
|---|---|---|---|---|---|---|---|---|---|
| Reglas | 65 (61,3 %) | 94 | 91 | 71 | 47 | 18 | 0,1 s | 0,001 | 0 |
| 9b ronda 1 | 53 (50,0 %) | 91 | 90 | 70 | 50 | 3 | 112 s | 1,06 | 0 |
| **9b ajustado** | **79 (74,5 %)** | 89 (84,0 %) | 91 (85,8 %) | 99 (93,4 %) | 53 | 26 | 99 s | 0,93 | 0 |
| 4b ajustado | 77 (72,6 %) | 93 (87,7 %) | 89 (84,0 %) | 95 (89,6 %) | 55 | 22 | 65 s | 0,61 | 0 |
| **Híbrido (reglas + 9b)** | **78 (73,6 %)** | 93 (87,7 %) | 93 (87,7 %) | 91 (85,8 %) | 54 | 24 | 45 s | 0,42 | 0 |

Híbrido: **60 líneas por reglas, 46 al modelo, 0 a dudas**. Tarda menos de la mitad que el 9b solo.

### Por categoría (línea perfecta)

| Categoría | n | Reglas | 9b ajustado | 4b ajustado | Híbrido |
|---|---|---|---|---|---|
| easy | 12 | 12 | 9 | 9 | 10 |
| household | 17 | 16 | 14 | 14 | 17 |
| count | 20 | 13 | 17 | 15 | 13 |
| double_measure | 12 | 4 | 9 | 8 | 9 |
| alternative | 7 | 0 | 7 | 7 | 6 |
| fraction | 7 | 5 | 7 | 4 | 6 |
| no_quantity | 7 | 3 | 3 | 6 | 3 |
| typo | 4 | 2 | 2 | 3 | 2 |
| count_ambiguous | 4 | 2 | 2 | 2 | 2 |
| household_tricky | 4 | 3 | 1 | 3 | 3 |
| imperial | 3 | 3 | 3 | 3 | 3 |
| words_number | 2 | 0 | 2 | 2 | 1 |
| compound | 2 | 0 | 1 | 0 | 0 |
| no_quantity_tricky | 1 | 0 | 1 | 1 | 1 |
| optional | 1 | 1 | 0 | 0 | 1 |
| noise | 1 | 0 | 1 | 0 | 1 |
| range | 1 | 1 | 0 | 0 | 0 |
| regional | 1 | 0 | 0 | 0 | 0 |

## Lectura

1. **El prompt era el problema principal**: el 9b pasa del 50 % al 74,5 % y el 4b del 41,5 % al 72,6 %. La traducción de nombres casi ha desaparecido: en inglés el 9b pasa de 3/34 a 26/34.
2. **El híbrido no gana al 9b solo (73,6 % frente a 74,5 %)** porque el criterio de "línea limpia" deja pasar 14 líneas en las que las reglas fallan. Casi todas son conteos con adjetivos o plurales ("2 large eggs", "5 huevos enteros", "2 bay leaves", "100 granos de azúcar"). Las reglas solo pueden quitar plurales o adjetivos con listas de palabras, y el modelo lo hace bien.
3. **Simulación sin llamadas nuevas** (reutilizando las respuestas del 9b ajustado): si las reglas solo se usan cuando reconocen una **unidad** escrita (los conteos sin unidad van al modelo), el híbrido daría **83/106 (78,3 %)**, con 42 líneas por reglas. Es la mejor cifra de todas, pero es una estimación: no lo he cambiado en `reglas.py`, porque los criterios eran los pedidos.
4. Entre pasadas del mismo modelo hay pequeñas diferencias aunque la temperatura sea 0 (2 de las 46 líneas del modelo cambiaron entre la pasada del 9b solo y la híbrida).
5. El 4b ajustado queda a solo 2 líneas del 9b, con un tercio menos de tiempo. Va mejor en "sin cantidad" (6/7 frente a 3/7) y peor en fracciones.

## Los 10 fallos más instructivos que quedan en el híbrido

| # | Línea | Esperado | Obtenido | Vía | Qué enseña |
|---|---|---|---|---|---|
| 2 | `1,5l Agua` | 1.5 litro | **1500** litro | modelo | Mezcla la coma decimal española con miles. La coma hace que la línea no sea "limpia", pero las reglas la resolvían bien |
| 10 | `1 kg. de queso crema (quark philadelphia)` | 1 kilogramo | **1000 gramo** | modelo | Sigue convirtiendo kg→g pese a la regla (también #4 y #91 en el 9b solo). Falta un ejemplo con kg |
| 34 | `2 large eggs` | 2 unidad egg | 2 unidad **large eggs** | reglas | Conteo con adjetivo marcado como limpio: las reglas no quitan "large" ni el plural |
| 97 | `100 granos de azúcar` | 100 gramo azúcar | 100 **unidad** granos de azúcar | reglas | Errata que las reglas no pueden ver; el modelo sí la corrige |
| 63 | `1 litro y medio de agua` | 1.5 litro | 1 litro "y medio de agua" | reglas | "y medio" tendría que bloquear la confianza (no está en los criterios) |
| 49 | `1 cucharada postre de harina de trigo o maicena` | 1 cucharadita | **0.5** cucharadita | modelo | Convierte "cucharada de postre" en media cucharada en vez de 1 cucharadita (también #48, #58, #102 en el 9b solo) |
| 75 | `Hojaldre` | sin cantidad | 1 unidad | modelo | Sigue inventando cantidad en líneas sin número (también #76, #78, #103) |
| 93 | `1 (12 oz.) stir-fry vegetables` | 12 onza | 1 unidad | modelo | En una medida doble no métrica elige la cifra de fuera del paréntesis |
| 17 | `6count Jamón de York` | 6 loncha | 6 unidad | modelo | Caso ambiguo: sin contexto de la receta no se puede saber que son lonchas |
| 95 | `1-2 anís estrellado` | 1 unidad | **1.5** unidad | modelo | En rangos promedia en vez de tomar el mínimo: hace falta una regla explícita |

## Siguientes pasos sugeridos (no aplicados)

1. En `reglas.py`, confiar en las reglas solo cuando reconocen una unidad escrita (estimado 78 %), o bloquear también " y medio".
2. Añadir al prompt: un ejemplo con kg que se quede en kilogramo, "cucharada de postre" = 1 cucharadita, rangos = el número menor y "1,5" = 1.5.
3. Valorar el 4b para la cosecha nocturna si el 9b no mejora tras esos ajustes.

---

# Ronda 3 (2026-12-04, última ronda de ajuste)

## Cambios

- **`cosecha/reglas.py`**: las reglas solo se consideran fiables (`confident`) cuando reconocen una **unidad escrita**. Las líneas de conteo ("2 large eggs") van siempre al modelo. Resultado: 42 líneas por reglas y 64 al modelo (antes, 60 y 46). `reglas_base.py` no cambia de salida.
- **`cosecha/pinche.py`, prompt**: tres reglas más ("cucharada de postre" = 1 cucharadita con el mismo número, rango "1-2" = el menor con el rango en nota, coma decimal "1,5" = 1.5) y 6 ejemplos nuevos inventados, comprobados fuera del examen: `2 kg de boniato` (se queda en kilogramo), `1 cucharada de postre de pimentón dulce`, `2-3 hojas de salvia`, `0,75 l de nata para montar`, `Masa quebrada` y `Fresh dill` (sin cantidad). No usé "Hojaldre" porque es la línea 75 del examen.
- **`cosecha/pinche.py`, red de seguridad en código** (`safety_net(raw, pred)`, después de `normalize()` y antes de `validate()`):
  - Si la línea no tiene ningún dígito, ninguna fracción (½¼¾⅓⅔⅛) ni palabra de cantidad (pizca, pinch, chorro, splash, puñado, handful, sprinkling), se fuerza "sin cantidad".
  - Si la línea tiene un número con coma decimal y el modelo devolvió ese número multiplicado o dividido por 1000, se corrige al valor escrito ("1,5l" → 1.5 aunque el modelo diga 1500). Con otros factores no toca nada: "2,5 cl" = 25 ml se respeta.
  - Coste conocido: `Cabeza de ajos.` (#79, se espera 1 unidad) pasa a "sin cantidad".
- **`examen/prueba_hibrida.py`** acepta un segundo argumento opcional con el fichero de salida. **`examen/nota_por_partes.py`** (nuevo) pone la nota por separado a la parte reservada y al resto.
- Copias de la ronda 2: `examen/pred_hibrido_ronda2.jsonl`, `logs/nota_hibrido_ronda2.txt`, `logs/run_hibrido_ronda2.txt`.

Tests de la guarda tras todos los cambios: **3/3 OK**.

## Control de sobreajuste

El prompt y las reglas se han ajustado mirando el examen, así que la nota global es optimista. Separé como **reservada** una de cada tres líneas (`id % 3 == 0`, 35 líneas). En esta ronda no miré esas líneas una a una al elegir los ejemplos, aunque sí aparecieron en los fallos de las rondas 1 y 2, así que no son del todo "limpias". El resto son 71 líneas.

## Resultados

| Método | Total | Reservado (35) | Resto (71) | Cantidad | Unidad | Nombre | Al modelo | Dudas | Tiempo |
|---|---|---|---|---|---|---|---|---|---|
| Reglas | 61,3 % | 62,9 % | 60,6 % | 88,7 % | 85,8 % | 67,0 % | 0 | 0 | 0,1 s |
| 9b solo (ronda 2) | 74,5 % | 65,7 % | 78,9 % | 84,0 % | 85,8 % | 93,4 % | 106 | 0 | 99 s |
| 4b solo (ronda 2) | 72,6 % | 65,7 % | 76,1 % | 87,7 % | 84,0 % | 89,6 % | 106 | 0 | 65 s |
| Híbrido ronda 2 (9b) | 73,6 % | 74,3 % | 73,2 % | 87,7 % | 87,7 % | 85,8 % | 46 | 0 | 45 s |
| **Híbrido ronda 3, 9b, pasada 1** | **84,0 %** | **77,1 %** | **87,3 %** | 94,3 % | 94,3 % | 90,6 % | 64 | 0 | 68 s (0,64 s/línea) |
| Híbrido ronda 3, 9b, pasada 2 | 84,0 % | 77,1 % | 87,3 % | 94,3 % | 94,3 % | 90,6 % | 64 | 0 | 61 s (0,57 s/línea) |
| Híbrido ronda 3, 4b, pasada 1 | 78,3 % | 74,3 % | 80,3 % | 87,7 % | 85,8 % | 92,5 % | 64 | 0 | 40 s (0,38 s/línea) |
| Híbrido ronda 3, 4b, pasada 2 | 77,4 % | 71,4 % | 80,3 % | 87,7 % | 84,9 % | 91,5 % | 64 | 0 | 40 s (0,38 s/línea) |

**Variación entre pasadas**: con el 9b, las dos pasadas dan exactamente las mismas respuestas en las 106 líneas. Con el 4b cambia una línea (#39 `2 chicken breasts`: "2 unidad chicken breast" en una pasada y "2 filete chicken" en la otra).

### Por categoría (híbrido ronda 3, pasada 1)

| Categoría | n | Híbrido 9b | Híbrido 4b |
|---|---|---|---|
| easy | 12 | 12 | 12 |
| household | 17 | 17 | 17 |
| count | 20 | 17 | 15 |
| double_measure | 12 | 10 | 7 |
| alternative | 7 | 6 | 7 |
| fraction | 7 | 6 | 3 |
| no_quantity | 7 | 6 | 7 |
| typo | 4 | 3 | 4 |
| count_ambiguous | 4 | 2 | 1 |
| household_tricky | 4 | 3 | 3 |
| imperial | 3 | 3 | 3 |
| words_number | 2 | 1 | 1 |
| compound | 2 | 1 | 1 |
| range | 1 | 1 | 1 |
| noise | 1 | 1 | 0 |
| optional | 1 | 0 | 1 |
| no_quantity_tricky | 1 | 0 | 0 |
| regional | 1 | 0 | 0 |

## Lectura

1. **Mejor configuración: híbrido con el 9b, 84,0 % en total y 77,1 % en la parte reservada.** La cifra realista para lo que no se ha ajustado es la reservada, unos **77 %**. En las dos la mejora sobre las reglas (61-63 %) es clara.
2. La diferencia entre reservado (77 %) y resto (87 %) indica **algo de sobreajuste**: las mejoras de esta ronda se han notado más en las líneas que se miraron. Aun así, el reservado también sube respecto a la ronda 2 (74,3 % → 77,1 %).
3. El 9b es **estable** entre pasadas; el 4b varía en una línea. El 4b híbrido queda unos 6 puntos por debajo (78 % frente a 84 %) y tarda 40 s frente a ~65 s.
4. No hubo ninguna línea en dudas: todas las respuestas del modelo pasaron `validate()`.
5. Las líneas "fáciles" y de medida casera ya salen 12/12 y 17/17. Lo que queda son casos que piden contexto o criterio.

## Fallos que quedan (híbrido 9b, 17 líneas)

| # | Línea | Esperado | Obtenido | Vía | Causa |
|---|---|---|---|---|---|
| 17, 18 | `6count Jamón de York` / `6count Queso` | 6 loncha | 6 unidad | modelo | Hace falta el contexto de la receta |
| 22, 29, 30 | `2 cebollas medinas`, `5 huevos enteros`, `2 papas medianas` | cebolla / huevo / patata | cebolla medina / huevo entero / papa | modelo | No quita adjetivos de tamaño; "papa" frente a "patata" es regional |
| 45 | `0.5 Red Pepper` | 0.5 unidad | sin cantidad | modelo | Pone unidad "" aunque hay número. La red de seguridad no lo corrige porque solo fuerza el "sin cantidad", nunca al revés |
| 46 | `1 Scotch Bonnet` | scotch bonnet pepper | scotch bonnet | modelo | Criterio discutible del examen |
| 55 | `1 trozo de pimiento verde o rojo` | pimiento verde | pimiento verde o rojo | modelo | Alternativa a nivel de adjetivo, no de ingrediente |
| 57, 63, 73, 101 | `Hojas de lasaña`, `1 litro y medio`, `minced scallions`, `vainilla ralladura de 1 limón` | — | — | **reglas** | Las reglas confían por tener unidad, pero el nombre o la cantidad salen mal ("y medio", preparación, dos ingredientes en una línea) |
| 79 | `Cabeza de ajos.` | 1 unidad | sin cantidad | red de seguridad | Coste conocido de la red |
| 81 | `sprinkling Parmigiano-Reggiano` | sin cantidad | sin cantidad, pero nombre "parmesan-reggiano" | modelo | Corrige el nombre propio |
| 92, 93 | `1 macaron (about ½ ounce)`, `1 (12 oz.) stir-fry vegetables` | 1 unidad / 12 onza | 0.5 onza / 1 unidad | modelo | Medidas dobles no métricas: criterio del examen difícil de inferir |
| 102 | `1 cucharadita de comino en polvo (opcional)` | 1 cucharadita | **0.5** cucharadita | modelo | Sigue partiendo por la mitad las cucharaditas en algunos casos |

## Estado final

Fin de las rondas de ajuste. Configuración recomendada para la cosecha: **híbrido (reglas con unidad escrita + qwen3.5:9b + red de seguridad)**, con **~77 % esperado** en líneas difíciles nuevas y bastante más en recetas reales, donde el 70-80 % de las líneas son fáciles. El 4b queda como alternativa más rápida.
