# Sistema de cosecha de recetas (D-042)

Estado a 2026-12-04: **montado y probado en el PC de Enrique; no descarga nada todavía** (lista de webs vacía) y no carga nada en Supabase.

Analogía: una cocina con tres papeles. **Claude** es el jefe (planifica, mejora las reglas, revisa las dudas). Un **programa en Python** es la cinta transportadora (descarga, lee, aplica reglas, valida, escribe ficheros). Un **modelo local** es el pinche sin manos: recibe una línea de texto y devuelve un formulario; no tiene internet, ni terminal, ni acceso a archivos.

## Dónde vive

| Qué | Dónde |
|---|---|
| Copia de trabajo (la que se ejecuta) | `C:\Users\Enrique Paredes\OneDrive\PycharmProjects\KitchenBase_cosecha` |
| Código versionado | `tools/recipe_harvest/` en este repositorio |
| Datos descargados y resultados | Solo en el PC (`entrada/`, `bandeja/`, `dudas/`, `logs/`); nunca en git |

Requisitos del PC: Ollama (solo escucha en `127.0.0.1:11434`), modelos `qwen3.5:9b` (principal) y `qwen3.5:4b` (alternativa rápida), Python de Anaconda **por ruta completa** `C:\ProgramData\anaconda3\python.exe` (el `python` por defecto del PC es otro, 3.14).

## Cómo trocea cada línea de ingrediente

1. **Reglas** (`cosecha/reglas.py`): si la línea empieza por un número y trae una unidad escrita reconocida ("250 g de harina"), la resuelven solas.
2. **Modelo local** (`cosecha/pinche.py`): el resto. Responde con un formulario fijo (cantidad, unidad de una lista cerrada, nombre en el idioma original, nota, opcional). Temperatura 0; instrucciones con ejemplos inventados (no del examen).
3. **Red de seguridad en código**: si la línea no tiene números ni palabras de cantidad, queda "sin cantidad"; corrige errores de coma decimal ×1000.
4. **Validador**: rangos razonables, unidad válida. Lo que no pasa va a `dudas/`.

## Las tres capas de aislamiento

1. **Guardia en el código** (`cosecha/guard.py`): toda lectura/escritura pasa por `safe_path()`, que bloquea cualquier ruta fuera de la carpeta (incluidos `..`, unidades `C:` y flujos alternativos); toda petición de red pasa por `check_url()`, que solo permite `https` a dominios de `config/settings.json → allowed_domains` y `http` a Ollama local. Tests: `python -m unittest discover tests`.
2. **Modelo sin herramientas**: solo texto entra, JSON sale. El texto de las webs se trata como dato, nunca como instrucción.
3. **Usuario de Windows restringido** `kb_cosecha` (script `aislamiento/crear_usuario_cosecha.ps1`, a ejecutar por Enrique como administrador): sin privilegios, escritura solo en la carpeta, ejecuta la tarea semanal (lunes 3:00). **Pendiente de ejecutar.**

Límites conocidos: el modelo solo está disponible con la sesión de Enrique iniciada (Ollama corre como su usuario); sin él, las líneas dudosas van a `dudas/`. El usuario restringido puede leer carpetas del sistema de Windows; el acceso a webs lo limita la guardia del código.

## Resultados del examen (106 líneas difíciles reales)

| Método | Líneas perfectas | Parte reservada (1 de cada 3, no usada para ajustar) | Tiempo |
|---|---|---|---|
| Reglas solas | 61 % | 63 % | instantáneo |
| **Mixto reglas + 9B** | **84 %** | **77 %** | < 1 s/línea, idéntico en dos pasadas |
| Mixto reglas + 4B | 78 % | 74 % | 0,4 s/línea |

El examen está sesgado a lo difícil; en recetas reales (70-80 % de líneas fáciles) la nota será mayor. Fallos que quedan: contexto de receta ("6count Jamón" = lonchas), adjetivos de tamaño, medidas dobles no métricas. Detalle en `tools/recipe_harvest/logs/informe_examen.md`.

## Normas fijas

- Solo fuentes aprobadas en el registro de fuentes, todas con el mismo peso; se añaden a la lista blanca una a una.
- Respetar `robots.txt`, pausa entre peticiones y límite por ejecución; descubrir recetas nuevas por mapa del sitio o RSS, nunca recorrer la web entera.
- Crédito "Sistema (web de origen)", autor original siempre citado, un lote por ejecución.
- Uso propio, no comercial. Cargar en Supabase requiere autorización expresa.

## Pendiente

1. Enrique: ejecutar el script de aislamiento.
2. Descargador semanal por fuente (lista blanca + `robots.txt` + RSS/mapa del sitio) y traducción al formato final (`formato_final_recetas.md`).
3. Ampliar el examen con líneas nuevas de recetas reales para medir sin sobreajuste.
