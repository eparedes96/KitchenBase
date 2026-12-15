# Sistema de cosecha de recetas (D-042, ajustado por D-043 y D-044)

Estado a 2026-12-04: **montado y probado en el PC de Enrique; no descarga nada todavía** (lista de webs vacía) y no carga nada en Supabase.

Analogía: una cocina con tres papeles. **Claude** es el jefe (planifica, mejora las reglas, revisa las dudas). Un **programa en Python** es la cinta transportadora (descarga, lee, aplica reglas, valida, escribe ficheros). Un **modelo local** es el pinche sin manos: recibe una línea de texto y devuelve un formulario; no tiene internet, ni terminal, ni acceso a archivos.

## Dónde vive

| Qué | Dónde |
|---|---|
| Copia de trabajo (la que se ejecuta) | `C:\Users\Enrique Paredes\OneDrive\PycharmProjects\KitchenBase_cosecha` |
| Código versionado | `tools/recipe_harvest/` en este repositorio |
| Datos descargados y resultados | Solo en el PC (`entrada/`, `bandeja/`, `dudas/`, `logs/`); nunca en git |

La carpeta está dentro de OneDrive y se sincroniza con la nube: aceptado por Enrique (D-043).

Requisitos del PC: Ollama (solo escucha en `127.0.0.1:11434`), modelos `qwen3.5:9b` (principal) y `qwen3.5:4b` (segunda opinión), con su versión fijada por huella (`python -m cosecha.modelos --fijar`; si cambia, la tanda se para), Python de Anaconda **por ruta completa** `C:\ProgramData\anaconda3\python.exe` (el `python` por defecto del PC es otro, 3.14).

## Cómo trocea cada línea de ingrediente

1. **Reglas** (`cosecha/reglas.py`): si la línea empieza por un número y trae una unidad escrita reconocida ("250 g de harina"), la resuelven solas.
2. **Modelo local** (`cosecha/pinche.py`): el resto. Responde con un formulario fijo (cantidad, unidad de una lista cerrada, nombre en el idioma original, nota, opcional). Temperatura 0; instrucciones con ejemplos inventados (no del examen).
3. **Red de seguridad en código**: si la línea no tiene números ni palabras de cantidad, queda "sin cantidad"; corrige errores de coma decimal ×1000.
4. **Validador**: rangos razonables, unidad válida. Lo que no pasa va a `dudas/`.
5. **Segunda opinión** (`cosecha/troceo.py`): la misma línea la contesta también el modelo pequeño (4B). Si no coinciden en cantidad, unidad y nombre, la línea va a `dudas/`. Es como pedir a dos pinches que lean la misma comanda: si dicen cosas distintas, decide el jefe.

## Las tres capas de aislamiento

1. **Guardia en el código** (`cosecha/guard.py`): toda lectura/escritura pasa por `safe_path()`, que bloquea cualquier ruta fuera de la carpeta (incluidos `..`, unidades `C:` y flujos alternativos); toda petición de red pasa por `check_url()`, que solo permite `https` a dominios de `config/settings.json → allowed_domains` y `http` a Ollama local. Tests: `python -m unittest discover tests`.
2. **Modelo sin herramientas**: solo texto entra, JSON sale. El texto de las webs se trata como dato, nunca como instrucción.
3. **Usuario de Windows restringido** `kb_cosecha` (script `aislamiento/crear_usuario_cosecha.ps1`, a ejecutar por Enrique como administrador): sin privilegios, escritura solo en la carpeta. Crea una tarea **sin horario**, que solo se lanza a mano (`schtasks /run /tn KitchenBase_cosecha`). **Pendiente de ejecutar; hasta entonces no se crea ninguna tarea automática.**

Límites conocidos: el modelo solo está disponible con la sesión de Enrique iniciada (Ollama corre como su usuario); sin él, las líneas dudosas van a `dudas/`. El usuario restringido puede leer carpetas del sistema de Windows; el acceso a webs lo limita la guardia del código.

## Resultados del examen (106 líneas difíciles reales)

| Método | Líneas perfectas | Parte reservada (1 de cada 3, no usada para ajustar) | Tiempo |
|---|---|---|---|
| Reglas solas | 61 % | 63 % | instantáneo |
| **Mixto reglas + 9B** | **84 %** | **77 %** | < 1 s/línea, idéntico en dos pasadas |
| Mixto reglas + 4B | 78 % | 74 % | 0,4 s/línea |

**Con segunda opinión (D-043, 2026-12-04):** 84,9 % de líneas perfectas (cantidad 96 %, unidad 95 %); 41 por reglas, 49 por el modelo, 16 a dudas. Quedan 5 líneas con cantidad o unidad mal fuera de dudas (lonchas leídas como unidades, medidas entre paréntesis, "Cabeza de ajos" sin cantidad): por eso la muestra del 10 %.

**Examen de 10 recetas completas, umbral 0 errores graves por receta (fijado por Enrique):** primera pasada 8 de 10; tras dos arreglos generales (una cantidad escrita al principio que el modelo pierde va a dudas; "palitos" = rama) **10 de 10**, 0 errores graves en 83 líneas, 9 líneas a dudas, 74 s. Ojo: los arreglos salieron de este mismo examen, así que ya no es una prueba a ciegas; la prueba real será la primera tanda con su muestra revisada. Versiones de los modelos fijadas tras aprobar (`config/settings.json → model_digests`). Los 7 criterios del examen los aceptó Enrique.

El examen está sesgado a lo difícil; en recetas reales (70-80 % de líneas fáciles) la nota será mayor. Fallos que quedan: contexto de receta ("6count Jamón" = lonchas), adjetivos de tamaño, medidas dobles no métricas. Detalle en `tools/recipe_harvest/logs/informe_examen.md`.

## Cómo se trabaja (D-043)

- **Tandas a demanda**, no semanales: cada tanda trae como mucho 30 recetas (`python -m cosecha.ejecutar --max 20`). Antes de empezar comprueba que Ollama responde y que los modelos son los fijados; si no, se para y lo anota en `logs/`.
- **Revisión tras cada tanda**: al terminar una tanda se abre un hilo en el proyecto para revisar `dudas/`. Claude revisa además una **muestra del 10 %** de las recetas aprobadas (mínimo una; `cosecha/muestra.py`, siempre la misma muestra para la misma tanda).
- **Licencias**: `config/fuentes.json` guarda la licencia y condiciones de cada fuente (con fecha de comprobación) y cada receta lleva su fuente y licencia (`source.license` del formato final), por si un día se publica algo.
- **Examen de recetas completas** (`examen/examen_recetas.jsonl`, 10 recetas, 83 líneas): mide raciones, tiempos, gramos/ml y errores graves por receta. El umbral de aprobado lo fija Enrique.
- Guía de mantenimiento de una página: `guia_mantenimiento_cosecha.md`.

## El descargador (D-044)

Tres fuentes, una de cada tipo, cada una con su adaptador en `cosecha/adaptadores/`:

| Fuente | Cómo se listan las recetas | Cómo se trae cada una | Tamaño (2026-12-04) |
|---|---|---|---|
| RecetasDeLaAbuela | El CSV entero (44,5 MB) se baja una vez de Hugging Face (redirige a `hf.co`) | Se lee del disco | ~20.000 filas con ingredientes |
| Directo al Paladar | `/recipe/sitemap.xml` | Página a página, leyendo la ficha schema.org; sin imágenes | 10.420 recetas |
| TheMealDB | Búsqueda por letra a-z (clave gratuita «1») | `lookup.php` por receta, 1 petición por segundo | ~600 |
| Recetas.com (`recetas-com`, D-074) | `sitemap.xml` → `sitemap-recetas-N.xml` | Página a página, leyendo la ficha schema.org (ingredientes y pasos ya separados); sin imágenes | ~15.000 (3 sitemaps) |
| Recetasgratis (`recetasgratis-web`, D-074) | Las URL de recetasgratis.net del CSV de recetas-cocina que Recetas de la Abuela no tiene (la web no publica lista completa) | Página a página en recetas.elperiodico.com (recetasgratis.net redirige allí), ficha schema.org; sin imágenes | ~970 |

Cada tanda es de una fuente y como mucho 30 recetas. El cuaderno de cada fuente (`estado/<fuente>.json`) guarda lo hecho y lo pendiente: mientras queda archivo se sigue por él; al acabar, solo entran recetas nuevas. Se guardan todas las versiones aunque se repitan entre fuentes. Un fallo de red se reintenta dos veces (30 s y 2 min); si sigue, la fuente queda en pausa con un aviso en `avisos/` y solo se reanuda a mano (`python -m cosecha.estado reanudar <fuente>`). La muestra de revisión es del 10 % las 10 primeras tandas de cada fuente y del 5 % después (vuelve al 10 % con `reiniciar-muestra` si aparece un error grave); la revisa Claude con Haiku.

Solo se buscan recetas: las páginas que son artículos con una ficha mínima (título tipo «9 trucos», «en qué se diferencian», o menos de 2 ingredientes) se apartan en `descartes/` con su motivo; no se borran, para poder revisarlas.

Ritmo: con 5 s entre páginas, Directo al Paladar entero son unas 14-15 horas solo de descarga, unas 350 tandas.

## Normas fijas

- Solo fuentes aprobadas en el registro de fuentes, todas con el mismo peso; se añaden a la lista blanca una a una.
- Respetar `robots.txt`, pausa entre peticiones y límite por ejecución; descubrir recetas nuevas por mapa del sitio o RSS, nunca recorrer la web entera.
- Crédito "Sistema (web de origen)", autor original siempre citado, un lote por ejecución.
- Uso propio, no comercial. **Cualquier cosa que toque la base de datos real (cargar recetas, migraciones) requiere el permiso expreso de Enrique para esa acción** (D-043).

## Cosecha por etapas (D-070) y modos de extracción (D-071)
Hay dos modos de cortar el texto pegado: **actual** (reglas y dos Qwen; si no coinciden, cajón) y **jueces** (además el código evalúa cada ingrediente con dos controles y un modelo de otra familia decide solo los puntos discutidos). Cada modo guarda sus resultados aparte (`modos/<modo>/`) y cada receta anota con qué modo se hizo.
Entre la descarga y el troceo de líneas hay dos etapas nuevas, comunes a todas las fuentes:
1. **Limpieza** (`normalizar.py`): entidades HTML, texto mal codificado, espacios e invisibles, barra de fracción, guiones especiales y viñetas. Los acentos y las mayúsculas se conservan; la copia sin acentos solo se usa para comparar.
2. **Secciones** (`secciones.py`): ingredientes, encabezados de grupo («Para la salsa», que pasa al campo `section`), pasos y ruido. Las listas que ya da la fuente se usan tal cual. El texto pegado (recetas.com, recetasgratis en recetas-cocina) lo cortan las reglas y los dos modelos contestan sí o no en cada corte posible, sin escribir texto; se acepta si los dos coinciden y no quitan un corte seguro de las reglas. Si no, la receta va a `cajon/`.

Las respuestas de los modelos se guardan con su huella en `memoria/` (`memoria.py`) y se reutilizan al rehacer. `python -m cosecha.ensayo` prueba todo en unas pocas recetas por fuente sin tocar la cosecha real.

## Pendiente

1. Enrique: ejecutar el script de aislamiento; fijar el umbral de error y los minutos por semana de revisión; validar los 7 criterios del examen.
2. Descargador por fuente (lista blanca + `robots.txt` + RSS/mapa del sitio) y traducción al formato final (`formato_final_recetas.md`).
3. Ampliar el examen con líneas nuevas de recetas reales para medir sin sobreajuste.
