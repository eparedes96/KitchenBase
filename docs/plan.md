# KitchenBase — Plan activo

> Planificación viva: objetivos, estado actual y próximos pasos.
> El historial detallado de fases completadas (Phase 1 – 9.E2) vive en `CHANGELOG.md`.

## 1) Objectives — status

Todos los objetivos fundacionales están **✅ Completed**: shell React mobile-first,
Supabase Auth, esquema completo (13 tablas), navegación, Despensa, Mis Recetas,
seed de catálogo, analytics (PostHog, sin PII), testing E2E. Detalle en `CHANGELOG.md`
Phases 1–5.

## 2) Estado actual

Los **5 flujos críticos del MVP están completos y el bucle cierra** (D-027):
Despensa → Mis Recetas / Biblioteca (semáforo) → Lista de la Compra → "He cocinado
esto" → Despensa. Ver `CHANGELOG.md` Phases 6–9 para el detalle de Pantry
Quarantine + Semáforo, Biblioteca, Lista de la Compra y "He cocinado esto".

El motor del semáforo recibió dos rondas de hardening (D-032, D-033, D-034) y
quedó **congelado** tras E1.1 (`CHANGELOG.md` Phases 9.E1 / 9.E1.1 / 9.E2) — no se
modifica sin una decisión registrada.

## 2b) Flujo de trabajo (D-039, diciembre 2026)

**Implantado el 2026-12-03** (primera release `v0.1.0`; `main` y `develop` protegidas, `develop` por defecto). Modelo `main` (estable) + `develop` (integración, rama por defecto), ramas temporales con squash, release con merge commit, CI de fase 1 y Supabase en solo lectura con permiso puntual por migración. **Fase 2 pendiente**: script y configuración de lint (ESLint), ejecución de migraciones sobre un Postgres de prueba, escáner de secretos y, si hace falta, un segundo proyecto Supabase de ensayo para `develop`.

## 2c) Carga de recetas en la app (diciembre 2026)

Diseño cerrado el 2026-12-16 (D-085 a D-091): `docs/recetas/plan_definitivo_ingredientes_y_carga.md`.
Orden: migración 016 (estructura) → censo de ingredientes de las recetas cosechadas →
propuesta con Open Food Facts y USDA → revisión de Enrique → migraciones 017/018 (datos) →
adaptar la app (calculadora, nutrición en el servidor) → migración 021 (motor, solo en
versión estable) → formato de cosecha 1.3 → piloto de 30 recetas → carga completa →
migración 022 (limpieza) → traducción de pasos. Cada paso sobre la base real necesita el
permiso expreso de Enrique. Estado: 016 aplicada a la base el 2026-12-16. Catálogo inicial (D-092) aplicado el 2026-12-17 con permiso expreso de Enrique: 017 (unidades y categorías), 018 (ingredientes, nombres y jerarquía) y 019 (ajustes de la segunda revisión: vinos); quedan 200 ingredientes, 28 unidades y 25 categorías. También aplicada la 020 (familias y nombres, D-093, 2026-12-17): 243 ingredientes, 1.403 nombres y tres modos de sustitución por familia. Siguen: nutrición y pesos por pieza (USDA, desde el PC), cambios en la app y migración 021 (motor con los modos y el aviso de sustituto, solo en versión estable).

## 3) Plan maestro (D-040, diciembre 2026)

Aprobado por Enrique el 2026-12-03. Texto completo en [`plan_maestro.md`](plan_maestro.md). Cuatro bloques, una fase cada vez; cada fase termina con algo que se puede ver o comprobar.

| Fase | Qué se pone en marcha | Criterio de terminado | Depende de |
|---|---|---|---|
| 1 | Extracción de 5 recetas por fuente válida, en formato común y solo en ficheros | 5 recetas por fuente + informe comparativo; cero escrituras en Supabase | Nada |
| 2 | Idiomas español/inglés en la web (interfaz y catálogo) con selector en Ajustes | Cambiar de idioma traduce toda la app; lo no traducido cae al español | Fase 1 (orden fijado por Enrique) |
| 3 | Base de datos reconstruible desde cero y Fase 2 del CI (D-039): E2, lint, Postgres de prueba, escáner de secretos | Las migraciones se aplican sobre una base vacía y el esquema coincide con `schema.sql`, en CI | Ninguna (paralelo a 1 y 2) |
| 4 | Traductor de recetas al catálogo (ingredientes, g/ml, marcado de lo no resuelto) | % de líneas resueltas por fuente + ingredientes que faltan | Fases 1 y 2 |
| 5 | Revisión de calidad y propuesta de piloto | Informe por fuente; Enrique decide si autoriza el piloto | Fases 3 y 4 |
| 6 | Piloto de carga (~20 recetas, **privadas**, como "Administrador (Fuente)") | Recetas en la Biblioteca con semáforo; reversibles en bloque | **Autorización expresa de Enrique** + fase 5 |
| 7 | Carga completa por fuente, con control de duplicados | Volumen acordado cargado | Fase 6 |
| 8 | Home real (3 estados), recuperar contraseña, estados de carga/error, conversiones del seed, caso límite de básico agotado | Cero placeholders en rutas del MVP | Ninguna técnica |
| 9 | Pruebas RLS entre usuarios, capa de datos única, ficheros partidos, comprobación visual automática | 13 de 13 tablas aisladas en CI; 0 llamadas a Supabase fuera de la capa de datos | Fase 3 |
| 10 | Panel del Administrador para ingredientes (aprobar/fusionar/rechazar) + automatismos DT-001/002/003 + decisión de fuente nutricional (D-022) | Un ingrediente validado actualiza solas recetas y despensas | Fase 9 |
| 11 | Aprobación de recetas (aprobar o devolver con comentarios), Descubrir y reporte de contenido; aquí se publican las recetas cargadas | Receta propuesta → aprobada → descubierta y guardada por otro usuario | Fases 9 y 10 |
| 12 | Editar recetas públicas con revisión (D-028) y avisos (D-021) | Edición en revisión visible solo para su autor | Fase 11 |
| 13 | App móvil + web universal (Expo) y publicación en tiendas (D-019) | App instalable en iOS y Android | Fase 9 |
| 14 | Ola 3: escáner, dictado/IA, grupos familiares, conversión con IA | Cada una con su decisión previa | Fase 13 |

**Decisiones de Enrique (2026-12-03):** idiomas en la web ya (tras la fase 1); recetas del piloto privadas hasta tener el flujo de publicación; sin recetas propias de Enrique ni turecetario como fuentes. El piloto de carga **sigue sin autorizar**.

**Sistema de cosecha (D-042, 2026-12-04):** la extracción automática se hace en el PC de Enrique con reglas + modelo local (Qwen3.5 9B en Ollama) sin herramientas, confinada a `PycharmProjects\KitchenBase_cosecha`. Montado y probado con un examen de 106 líneas (84 %, 77 % en la parte reservada). Lista de webs vacía hasta aprobar fuentes; todas las fuentes pesan igual. Código en `tools/recipe_harvest/`; descripción en `docs/recetas/sistema_cosecha.md`. Pendiente: Enrique ejecuta el script de aislamiento de Windows.

**Ajustes tras el consejo (D-043, 2026-12-04):** tandas a demanda de 30 recetas como máximo, segunda opinión del modelo 4B, versión de modelos fijada, muestra del 10 % revisada por Claude, hilo de revisión de dudas tras cada tanda, examen de 10 recetas completas y guía de mantenimiento (`docs/recetas/guia_mantenimiento_cosecha.md`). Las fases 10 a 14 se mantienen como proyecto personal de aprendizaje; se registra la licencia de cada fuente y de cada receta. Claude puede fusionar en `develop`; la base de datos real solo se toca con permiso expreso de Enrique.

**Cosecha por etapas (D-070 y D-071, 2026-12-14, en `develop`; modos de extracción «actual» y «jueces»):** limpieza común del texto, etapa de secciones en la que los modelos solo contestan sí o no en cada corte, cajón de secciones, respuestas del modelo guardadas con huella y apertura de las fuentes pegadas de recetas-cocina (recetas.com y recetasgratis). Tandas nuevas en pausa. Siguiente paso: ensayo de unas 10 recetas por fuente en el PC (`python -m cosecha.ensayo`) y decisión de Enrique antes de fusionar.

**Recetas.com y recetasgratis desde su web (D-074, 2026-12-15):** Enrique cierra la vía de los dos modelos entrenados (D-072 queda sustituida). Dos fuentes nuevas, `recetas-com` y `recetasgratis-web`, leen la ficha de cada página (ingredientes y pasos ya separados) y funcionan igual en los modos «actual» y «jueces»; recetas-cocina deja de ofrecer sus filas pegadas de esas webs.

**Relleno en recetasgratis (D-075, 2026-12-15):** los pasos de esa web traen frases que no son de la receta («cuéntanos tu opinión y envíanos una fotografía», publicidad de blogs y vídeos). Se quitan solo las seguras, guardadas aparte para auditoría; las dudosas se quedan y van a dudas. Mismo resultado en los modos «actual» y «jueces».

**Duplicados absolutos (D-076, 2026-12-15):** se quitan de las listas pendientes las copias idénticas de una misma receta de la misma web (87: 40 de yanuq y 47 de recetasgratis) y una regla permanente (`cosecha/duplicados.py`) impide que entren de nuevo; los parecidos pero no idénticos se pasan a Enrique y no se tocan. Nada se borra: `duplicados/retirados.jsonl`.

**Descargador (D-044, 2026-12-04):** RecetasDeLaAbuela, Directo al Paladar y TheMealDB en paralelo, archivo completo y luego novedades, tandas a mano de 30 por fuente, todas las versiones guardadas, pausa por fuente tras dos reintentos, muestra al 10 % y luego 5 % revisada con Haiku. Solo ficheros; nada a la base de datos.

Fuera de alcance, sin decisión explícita: fechas de caducidad (D-005).

## 4) Success Criteria (vigentes)

- Auth: signup/login/logout funciona; sesión persiste; rutas protegidas redirigen. ✅
- UI: 100% texto en español; tokens consistentes; mobile-first (375–430px) sin
  sombras/gradientes. ✅
- Navegación: TopBar + BottomTabBar en todas las pantallas protegidas. ✅
- Base de datos: `schema.sql` + migraciones 001–010 crean las 13 tablas con
  constraints, índices y políticas RLS correctas. ✅
- Despensa, Mis Recetas, Biblioteca, Lista de la Compra, "He cocinado esto":
  funcionan de punta a punta con persistencia en Supabase y analytics. ✅
- QA: testing automatizado confirmó 100% pass en las iteraciones registradas
  en `CHANGELOG.md`.
