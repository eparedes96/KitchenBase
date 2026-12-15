# KitchenBase · sistema de cosecha de recetas

Todo el sistema vive **solo en esta carpeta**. Nada fuera de ella se lee ni se escribe.

| Carpeta | Para qué |
|---|---|
| `cosecha/` | El programa. `guard.py` es la guardia: bloquea cualquier ruta fuera de esta carpeta y cualquier web que no esté en la lista |
| `config/settings.json` | Modelos locales y sus huellas, webs permitidas, pausas, reintentos y máximo de 30 recetas por tanda |
| `config/fuentes.json` | Licencia y condiciones de cada fuente, con fecha de comprobación |
| `cosecha/adaptadores/` | Un lector por fuente: Recetas de la Abuela, Directo al Paladar, TheMealDB, Wikilibros (D-063, lee el wikitexto de cada receta con `?action=raw`) y recetas-cocina (D-064, solo recetas de Nestlé Colombia y My Colombian Recipes que no estén ya en Recetas de la Abuela). Desde D-074, `recetas-com` (lista por sitemap) y `recetasgratis-web` (lista del CSV de recetas-cocina) leen la página de cada receta (ficha schema.org con cada ingrediente y cada paso por separado) y ya no hace falta cortar texto pegado ni usar modelos para esas webs |
| `cosecha/duplicados.py` | Duplicados absolutos (D-076): regla permanente contra la misma receta de la misma web e informe/limpieza de las listas pendientes |
| `entrada/` | Lo descargado en bruto, tal cual llegó (sin imágenes) |
| `estado/` | El cuaderno de cada fuente: hecho, pendiente, pausa |
| `avisos/` | Avisos de fuentes en pausa |
| `bandeja/` | Recetas ya traducidas al formato final, listas para revisar |
| `dudas/` | Lo que ni las reglas ni el modelo local resuelven, ni siquiera en el segundo repaso con la receta delante (D-053); lo revisa Claude |
| `revision/` | `correcciones.json`: las respuestas de Claude a las líneas dudosas (corregir, quitar o revisión manual), con el motivo; las de Enrique llevan `"by": "enrique"`, y una receta entera con `discard` va a `descartes/` (D-058). Viene del repositorio como el código y se aplica en cada tanda y en cada reconstrucción (D-057). Las que quedan como revisión manual siguen en `dudas/` con `manual_review: true`. Cada tanda nueva se revisa igual (D-060, sexta tanda). Recetas de la Abuela se lee según el formato de cada web de origen (D-061); los pasos de yanuq.com se limpian de tiempo, raciones, créditos y enlaces (D-062) |
| `etapas/` | Qué hizo cada etapa con cada receta de cada tanda (D-070): limpieza, cómo se separaron las secciones (fuente, reglas, modelos, respuesta), propuestas de los modelos |
| `cajon/` | El cajón de secciones (D-070): recetas cuyo texto llegó pegado y que ni las reglas ni los dos modelos supieron cortar igual. Llevan todas las propuestas; las respuestas van a `revision/secciones.json` y solo pueden cortar el texto, nunca cambiarlo |
| `memoria/` | Las respuestas de los modelos guardadas con su huella (modelo, versión fijada, pregunta exacta): al rehacer se reutilizan y las lecturas ya no cambian de una vez a otra (D-070). Borrarla, o `--sin-memoria`, vuelve a preguntar todo |
| `ensayo/` | Pruebas de la cosecha por etapas sobre unas pocas recetas por fuente (`python -m cosecha.ensayo`), sin tocar `bandeja/`, `dudas/` ni `estado/` |
| `examen/` | El examen de 106 líneas, el de 10 recetas completas y sus resultados |
| `entrenamiento/` | Banco de ejemplos y examen de cortes para los modelos que solo marcan cortes (D-072, D-073): `banco/` (ejemplos fabricados), `examen_cortes/` (propuestas, respuestas confirmadas y lista congelada del examen), `exportado/`. Contiene textos de terceros: nunca va al repositorio. Se maneja con `python -m cosecha.examen_cortes` (`fabricar`, `fidelidad`, `preparar`, `exportar`, `corregir`) |
| `logs/` | Registro de cada ejecución |
| `tests/` | Comprobaciones: `python -m unittest tests.test_guard tests.test_cosecha tests.test_descarga` |

Capas de protección:
1. **Guardia en el código** (`cosecha/guard.py`): rutas y webs.
2. **Modelo local sin herramientas**: solo recibe texto y devuelve un formulario; Ollama escucha solo en este PC (127.0.0.1).
3. **Usuario de Windows propio** (pendiente): una cuenta sin permisos de administrador que solo puede escribir en esta carpeta; es la que ejecutará las tandas (a mano, sin horario).

Etapas (D-070; modos de extracción «actual» y «jueces» en D-071, con `--modo`, resultados de «jueces» en `modos/jueces/`): descarga → limpieza común del texto (acentos conservados) → secciones (ingredientes, encabezados, pasos, ruido; el texto pegado lo cortan las reglas y los dos modelos contestan sí o no en cada corte posible, sin escribir texto, o va al cajón) → líneas de ingredientes → pasos → receta entera. Código de las etapas: `cosecha/etapas.py`, `normalizar.py`, `secciones.py`, `memoria.py`.

No carga nada en la base de datos de la app.

Uso diario y qué hacer si algo falla: `docs/recetas/guia_mantenimiento_cosecha.md` del repositorio.
