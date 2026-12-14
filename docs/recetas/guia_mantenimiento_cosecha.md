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

## Cosecha por etapas (en prueba, D-070)
- Ensayo sin tocar la cosecha real: `PY -m cosecha.ensayo` (10 recetas por fuente y 10 por cada web pegada de recetas-cocina). Resultado e informe en `ensayo/<hora>/informe.md`.
- Las respuestas de los modelos se guardan en `memoria/` y se reutilizan al rehacer. Para preguntar todo de nuevo: añade `--sin-memoria` a `ejecutar`, `rehacer` o `ensayo`.
- Recetas en `cajon/`: el texto llegó pegado y no hubo cortes seguros. Claude prepara la pantalla de revisión; tus respuestas van a `revision/secciones.json`.

## Pasar los exámenes (tras cambiar modelo, reglas o instrucciones)
- Líneas: `PY -m examen.prueba_hibrida qwen3.5:9b examen/pred_hibrido.jsonl --doble` y después `PY examen/corregir_examen.py examen/pred_hibrido.jsonl examen/examen_ingredientes.jsonl`.
- Recetas completas: `PY -m examen.prueba_recetas --umbral N` → `examen/informe_recetas.md`.
- Comprobaciones: `PY -m unittest tests.test_guard tests.test_cosecha tests.test_descarga`.

## Añadir una fuente
1. Claude comprueba licencia, condiciones y `robots.txt` y lo apunta en `config/fuentes.json`.
2. Tú das el visto bueno; entonces se añade su dominio a `allowed_domains` en `config/settings.json`.

## Actualizar el código
El código bueno vive en el repositorio (`tools/recipe_harvest/`). Claude copia los cambios a esta carpeta; no edites aquí a mano salvo `config/`.
