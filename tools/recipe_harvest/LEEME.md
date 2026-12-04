# KitchenBase · sistema de cosecha de recetas

Todo el sistema vive **solo en esta carpeta**. Nada fuera de ella se lee ni se escribe.

| Carpeta | Para qué |
|---|---|
| `cosecha/` | El programa. `guard.py` es la guardia: bloquea cualquier ruta fuera de esta carpeta y cualquier web que no esté en la lista |
| `config/settings.json` | Modelo local, webs permitidas (vacía hasta que apruebes fuentes), pausas y límites |
| `entrada/` | Lo descargado en bruto |
| `bandeja/` | Recetas ya traducidas al formato final, listas para revisar |
| `dudas/` | Lo que ni las reglas ni el modelo local resuelven; lo revisa Claude |
| `examen/` | El examen de 106 líneas y sus resultados |
| `logs/` | Registro de cada ejecución |
| `tests/` | Comprobaciones de la guardia: `python -m unittest discover tests` |

Capas de protección:
1. **Guardia en el código** (`cosecha/guard.py`): rutas y webs.
2. **Modelo local sin herramientas**: solo recibe texto y devuelve un formulario; Ollama escucha solo en este PC (127.0.0.1).
3. **Usuario de Windows propio** (pendiente): una cuenta sin permisos de administrador que solo puede escribir en esta carpeta; es la que ejecutará la tarea semanal.

No carga nada en la base de datos de la app.
