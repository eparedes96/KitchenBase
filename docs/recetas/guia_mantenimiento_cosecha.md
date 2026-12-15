# Guía de mantenimiento de la cosecha de recetas (una página)

Para Enrique. Todo se hace en `C:\Users\Enrique Paredes\OneDrive\PycharmProjects\KitchenBase_cosecha`, siempre con el Python de Anaconda por ruta completa. En los comandos, `PY` es `C:\ProgramData\anaconda3\python.exe`.

## Lanzar una tanda
1. Comprueba que Ollama está abierto (icono de la llama junto al reloj).
2. `PY -m cosecha.ejecutar` (una tanda de hasta 30 recetas por cada fuente) o `PY -m cosecha.ejecutar --fuente themealdb --max 10`. Con el usuario restringido ya creado, `schtasks /run /tn KitchenBase_cosecha`.
3. Mira el final de `logs/`: "stopped" significa que algo falló antes de descargar nada.

## Después de cada tanda (norma fija)
- Abre un hilo en el proyecto: "Revisar dudas de la tanda AAAAMMDD-HHMMSS". Claude revisa `dudas/` y una muestra del 10 % de lo aprobado.
- Nada pasa a la base de datos de la app sin que lo digas expresamente.

## Si algo falla
| Síntoma en `logs/` | Qué hacer |
|---|---|
| `Ollama not reachable` | Abre Ollama y repite |
| `model missing` | `ollama pull qwen3.5:9b` (o `:4b`) |
| `model not pinned` / `model changed` | Ollama actualizó el modelo. Pasa el examen (abajo); si la nota no baja, `PY -m cosecha.modelos --fijar` |
| `PAUSED` o un fichero en `avisos/` | Una fuente falló tras dos reintentos. Mira el motivo; cuando esté resuelto, `PY -m cosecha.estado reanudar <fuente>` |
| Error grave encontrado en la muestra | `PY -m cosecha.estado reiniciar-muestra <fuente>` (vuelve al 10 %) |
| Ver cómo va una fuente | `PY -m cosecha.estado ver <fuente>` |
| Muchas líneas a `dudas/` | Pide a Claude que mire el informe; puede ajustar reglas o ejemplos |

## Cosecha por etapas y modos de extracción (D-070, D-071)
- Dos modos: `actual` (reglas y dos Qwen; lo dudoso va al cajón) y `jueces` (más evaluador de código y modelo juez). Se elige con `--modo` en `ejecutar`, `rehacer` o `ensayo`, o por fuente en `config/settings.json` (`"extraction_modes": {"recetas-cocina": "jueces"}`, `"default_mode"`). El modo `jueces` pide `"judge_model": "gemma4:12b"` y `PY -m cosecha.modelos --fijar`. Sus resultados van a `modos/jueces/` (bandeja, dudas, cajón, etapas, estado propios) y cada receta guarda `harvest.extraction_mode`. Para rehacer una tanda de ese modo: `PY -m cosecha.rehacer <tanda> --modo jueces`.
- Ensayo sin tocar la cosecha real: `PY -m cosecha.ensayo` (10 recetas por fuente y 10 por cada web pegada de recetas-cocina). Resultado e informe en `ensayo/<hora>/informe.md`.
- Las respuestas de los modelos se guardan en `memoria/` y se reutilizan al rehacer. Para preguntar todo de nuevo: añade `--sin-memoria` a `ejecutar`, `rehacer` o `ensayo`.
- Recetas en `cajon/`: el texto llegó pegado y no hubo cortes seguros. Claude prepara la pantalla de revisión; tus respuestas van a `revision/secciones.json`.

## Pasar los exámenes (tras cambiar modelo, reglas o instrucciones)
- Líneas: `PY -m examen.prueba_hibrida qwen3.5:9b examen/pred_hibrido.jsonl --doble` y después `PY examen/corregir_examen.py examen/pred_hibrido.jsonl examen/examen_ingredientes.jsonl`.
- Recetas completas: `PY -m examen.prueba_recetas --umbral N` → `examen/informe_recetas.md`.
- Comprobaciones: `PY -m unittest tests.test_guard tests.test_cosecha tests.test_descarga`.

## Fuentes que se leen desde la web (D-074)
- `recetas-com` y `recetasgratis-web` leen la ficha de cada página; no cortan texto pegado ni usan modelos, y valen igual en los modos «actual» y «jueces»: `python -m cosecha.ejecutar --fuente recetas-com --max 5` (añade `--modo jueces` para el otro modo).
- Una página borrada (404 o 410) se anota y se salta; solo se pausa la fuente tras 25 borradas seguidas. En recetasgratis la mayoría de las direcciones del CSV ya no existe: es lo esperado, no un fallo.
- Los pasos de recetasgratis traen frases de relleno («envíanos una fotografía», publicidad de blogs…). Desde D-075 se quitan solas las que son relleno con certeza (quedan guardadas en `harvest.removed_filler`) y las dudosas se quedan en el paso y van a dudas. Para limpiar una tanda ya hecha: `python -m cosecha.rehacer`.

## Duplicados absolutos (D-076)
- Regla permanente: una receta cuya página, o cuyo título + ingredientes + pasos, coincide con otra ya cosechada va a `descartes/` con el motivo «absolute duplicate». No hay que hacer nada.
- `python -m cosecha.duplicados informe` enseña qué copias hay en las listas pendientes y los casos dudosos (`duplicados/informe.json`); `limpiar` retira las idénticas (copia de `estado/` en `duplicados/` y anotación en `duplicados/retirados.jsonl`; nada se borra); `construir` rehace el índice `estado/huellas.json` desde `bandeja/`.
- Para devolver una copia retirada: quitarla de `duplicates` en `estado/<fuente>.json` y añadirla a `pending`.

## Añadir una fuente
1. Claude comprueba licencia, condiciones y `robots.txt` y lo apunta en `config/fuentes.json`.
2. Tú das el visto bueno; entonces se añade su dominio a `allowed_domains` en `config/settings.json`.

## Actualizar el código
El código bueno vive en el repositorio (`tools/recipe_harvest/`). Claude copia los cambios a esta carpeta; no edites aquí a mano salvo `config/`.
