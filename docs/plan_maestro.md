# KitchenBase — Plan maestro detallado (versión 3, aprobado por Enrique el 2026-12-03)

Fecha: 2026-12-03. Plan confirmado por Enrique ("guarda el plan completo"). Guardarlo en el repositorio no cambia la base de datos ni autoriza el piloto de carga, que sigue sin autorizar.

**Decisiones de Enrique incorporadas en esta versión (2026-12-03):** (1) los idiomas se implementan ya en la web, justo después de la extracción de recetas; (2) las recetas del piloto son privadas, solo para él, y se publican cuando esté todo el flujo de publicación; (3) no aportará recetas propias, así que dejan de ser una fuente; (4) turecetario no se incluye.

**Qué cambió respecto a la versión anterior.** Tenías razón: el plan solo cubría llenar la app de recetas y dos retoques. Faltaba casi todo lo que ya habíamos definido sobre la parte "comunitaria" y sobre el móvil. Esta versión lo integra. Para cada función indico **de qué documento sale**, para que puedas comprobarlo.

Documentos revisados: el PRD (Documento 1), el Modelo de Datos (Doc. 2), el Mapa de Pantallas (Doc. 3), el Registro de Decisiones (Doc. 4), la lista de deuda técnica, la memoria del proyecto original y el chat original "PLAN_05" (agosto 2026).

---

## Primero: lo que ya definimos y qué hay hecho de verdad

| Función definida | De dónde sale | Estado hoy |
|---|---|---|
| Crear tus recetas en **privado** con un asistente de 5 pasos | PRD §4.3 y §6.2; Mapa de Pantallas (REC-001/002/003); Decisión 8 | ✅ Hecho |
| Marcar una receta como **"propuesta al catálogo"** (compartirla) | PRD §3.2; Mapa de Pantallas (REC-003); Decisión 8 | 🟡 **Solo el botón**: la receta cambia de estado a "propuesta" y ahí se queda. Nadie la ve. |
| Que el **Administrador revise y apruebe** (o devuelva con comentarios) las recetas propuestas | PRD §2.2; Decisiones 8, 9 y 20 | ❌ No existe |
| Que el Administrador revise los **ingredientes nuevos** que crean los usuarios (aprobar, fusionar con uno existente o rechazar) | PRD §2.2 y §3.1; Decisión 9 | ❌ No existe. Los ingredientes nuevos quedan en "cuarentena" para siempre. |
| **Descubrir**: catálogo comunitario con las recetas aprobadas, con tu semáforo aplicado y guardar en tu biblioteca | PRD §4.6; Mapa de Pantallas (DIS-001/002) | ❌ Solo hay un cartel "Próximamente" |
| **Editar una receta ya pública** sin romper la versión aprobada: tus cambios van a revisión y mientras tanto los demás ven la antigua | Decisión 28 | ❌ No existe |
| **Avisos** al usuario (ingrediente validado, receta aprobada o rechazada, receta que pasa a verde) | PRD §13; Decisiones 21 y 28 | ❌ Sin decidir si habrá avisos |
| **Datos nutricionales** traídos de una base de datos externa al validar un ingrediente | PRD §7; Decisión 22 | ❌ Sin decidir de dónde (Open Food Facts o USDA) |
| Mecanismo de **moderación y reporte de contenido** exigido por Apple | PRD §12.1 y §13 | ❌ No existe |
| **Pantalla de inicio** con tres estados (sin ingredientes, sin recetas, normal) | PRD §4.1; Mapa de Pantallas (HOME-001); Decisiones 12 y 13 | ❌ Cartel "Próximamente" |
| **Recuperar contraseña** | Mapa de Pantallas (AUTH-003) | ❌ No existe |
| **Idiomas español/inglés** con selector en Ajustes | PRD §9; Decisiones 16 y 17; Mapa de Pantallas (SET-001) | ❌ La app está solo en español fijo. Decidido: se hace en la fase 2. |
| **App móvil nativa** (iOS y Android) y web desde una sola base | PRD §1.3; Decisiones 1 y 2; chat PLAN_05 | ❌ Hoy es solo web |
| Publicar en **App Store y Google Play** y decidir costes (99 $/año Apple, 25 $ Google, Supabase de pago) | PRD §12; Decisión 19 | ❌ Sin decidir |
| **Escáner de código de barras** | PRD §11, Ola 3 | ❌ Futuro |
| **Dictar o pegar una receta** en lenguaje natural y que la IA la estructure | PRD §11, Ola 3 | ❌ Futuro |
| **Grupos familiares**: despensa y lista compartidas en tiempo real | PRD §2.1 y §11, Ola 3 | ❌ Futuro |
| **Conversión de unidades con IA** para medidas raras | PRD §11, Ola 3 | ❌ Futuro |
| Pruebas que **demuestren que un usuario no puede ver datos de otro** | Chat PLAN_05 (plan de agosto) | ❌ No hay ni una |
| **Ordenar el código** (que la pantalla no hable directamente con la base de datos; partir ficheros enormes) para poder pasarlo al móvil sin reescribir todo | Chat PLAN_05 | ❌ Pendiente |
| **Comprobación visual automática** (sin sombras ni degradados, colores del semáforo solo para el semáforo) | Chat PLAN_05; Guía de Estilo | ❌ Pendiente |
| Revisar conversiones de unidades de algunos ingredientes del catálogo semilla | Deuda técnica (conversiones) | 🟡 Parcial |
| Regla: qué pasa con el semáforo si un ingrediente básico se marca como agotado | PRD §13 | ❌ Sin decidir |
| Fechas de caducidad | Decisión 5: **fuera del MVP**, "se pueden considerar en fases futuras" | ❌ Descartado por ahora (no lo planifico) |

**Corrección a mi versión anterior:** había escrito que la pantalla de inicio mostraría "qué caduca pronto". Eso contradice la decisión de no tener caducidades, y la decisión 12 dice que el inicio solo enseña recetas listas y **no muestra alertas negativas**. Lo he corregido abajo.

---

## Cómo está organizado el plan

Cuatro bloques. Cada fase termina con algo que puedes ver o comprobar tú, y no empieza la siguiente hasta que esa funcione.

- **Bloque A, el recetario:** llenar la app de buenas recetas. Es el paso que has pedido.
- **Bloque B, terminar y proteger la app:** lo que falta para que el primer uso sea completo y seguro.
- **Bloque C, la comunidad:** que otros usuarios suban recetas, que tú las apruebes y que se descubran.
- **Bloque D, el móvil y lo avanzado:** app nativa, tiendas, idiomas y funciones de futuro.

---

# BLOQUE A — El recetario

## Fase 1. Sacar 5 recetas de cada fuente (el paso que has pedido)

**Qué implementamos.** Un "recolector" por cada fuente válida. Cada uno va a su fuente, coge 5 recetas y las guarda en ficheros, **todas con la misma forma**: nombre, raciones, ingredientes con cantidad y unidad, pasos, y de dónde vienen (fuente, enlace, licencia). Las muestras anteriores estaban cada una a su manera y no se podían comparar.

**Analogía.** Pedir una muestra de pan a ocho panaderías y ponerlas en la misma bandeja para decidir con cuáles te quedas.

**Fuentes (todas pesan igual):** recetas generadas por IA a partir de listas de platos de Wikipedia; Wikilibros; Directo al Paladar; RecetasDeLaAbuela; recetas-cocina (comparte muchas recetas con la anterior, así que elegiré recetas distintas); TheMealDB; datahiveai/recipes-with-nutrition. Tus recetas propias y turecetario quedan fuera por decisión tuya.

**Qué podrás ver.** Una carpeta con 5 recetas por fuente y un informe en lenguaje llano: qué fuente trae las cantidades más claras, cuál tiene más fallos, cuál es más fácil de usar. Todo en ficheros, **nada se sube a la base de datos**.

**Por qué primero.** Es la única forma de decidir con datos y no con suposiciones. No toca nada delicado. Se ejecuta desde tu ordenador porque desde mi entorno varias webs están bloqueadas.

## Fase 2. Idiomas español e inglés en la web (decidido por Enrique)

**Qué implementamos.** Instalamos el sistema de idiomas desde ya, en la web actual, como pedían el PRD y las decisiones originales. Primero la interfaz: todos los textos fijos (botones, menús, mensajes) pasan de estar escritos dentro de las pantallas a ficheros de traducción, con español e inglés y un selector en Ajustes. Después los contenidos de la base de datos: nombres de categorías, ingredientes y unidades, y recetas públicas, usando la tabla de traducciones que existe pero está vacía.

**Analogía.** Hoy los carteles de la tienda están pintados en la pared; los pasamos a carteles intercambiables.

**Qué podrás ver.** Cambias el idioma en Ajustes y toda la app cambia al instante. Los nombres de ingredientes salen en inglés cuando hay traducción; si falta, aparece el español sin romper nada.

**Por qué aquí.** Lo decidiste así: justo después de sacar las recetas y antes de traducirlas a la despensa, para que el catálogo y las recetas nazcan ya con sus dos idiomas y no haya que reescribirlo después. Los ficheros de traducción y la librería (i18next) también funcionan en la app móvil, así que no se tira el trabajo. Coste asumido: hay que traducir el catálogo de ingredientes al inglés (yo propongo, tú validas). (Origen: PRD §9; Decisiones 16 y 17; Mapa de Pantallas, ajustes.)

## Fase 3. Poder reconstruir la base de datos desde cero

**Qué implementamos.** Hoy la base de datos se construyó por partes y una parte solo existe "dentro" de Supabase, sin receta completa guardada. Escribimos esa receta completa (incluida la configuración de tiempo real que falta) y añadimos una comprobación automática: cada vez que alguien propone un cambio, un ordenador de pruebas monta la base de datos desde cero y verifica que sale igual que la real. Añadimos también dos revisores automáticos: uno de estilo de código y otro que avisa si alguien deja una clave secreta por descuido.

**Analogía.** Tener los planos completos de tu casa. Si solo existe la casa y se quema, no puedes reconstruirla igual.

**Qué podrás ver.** Un aviso verde o rojo en cada cambio propuesto que confirma que la base se puede reconstruir sin errores.

**Por qué aquí.** Antes de meter cientos de recetas conviene el seguro de que no se pierde nada. Puede hacerse a la vez que las fases 1 y 2. (Documento de origen: lista de deuda técnica, notas sobre migraciones; chat PLAN_05, "reconstruibilidad de la base de datos".)

## Fase 4. Construir el "traductor" de recetas a la despensa de KitchenBase

**Qué implementamos.** Las recetas de internet dicen "2 cucharadas de aceite" o "una pizca de sal", y el semáforo solo entiende gramos y mililitros de ingredientes de nuestro catálogo. Construimos un programa que, para cada línea de ingrediente, (1) busca el ingrediente que le corresponde en el catálogo, (2) convierte la cantidad a gramos o mililitros con la tabla de pesos estándar y (3) marca lo que no sabe resolver, en vez de inventárselo.

**Qué podrás ver.** Para cada fuente un porcentaje claro ("de cada 100 líneas, 85 se traducen bien") y la lista de ingredientes que faltan en el catálogo.

**Por qué aquí.** Necesita las recetas de la fase 1 y los idiomas de la fase 2 (así los ingredientes se emparejan también por su nombre en inglés), y es la prueba real de si una fuente sirve.

## Fase 5. Revisión de calidad y decisión sobre el piloto

**Qué implementamos.** Revisión asistida: cantidades con sentido (que no haya "5 kg de sal" en una tortilla), pasos reescritos con palabras propias cuando haga falta y atribución a la fuente correcta. La IA ayuda y tú decides.

**Qué podrás ver.** Un informe de calidad por fuente y una propuesta concreta de piloto de unas 20 recetas. **Decides tú si se autoriza.**

## Fase 6. Piloto: subir unas 20 recetas a la app

**Qué implementamos.** Un programa que sube las recetas aprobadas a la base de datos real, a nombre de tu cuenta de Administrador y con crédito de la fuente (por ejemplo "Administrador (El Cocinista)"), con tu permiso expreso y de forma que se puedan borrar todas de una vez.

**Qué podrás ver.** En la Biblioteca, esas recetas con su semáforo funcionando contra tu despensa real.

**Decidido por Enrique:** las recetas cargadas son privadas, solo para él. Se publicarán cuando exista todo el flujo de publicación (fases 10 y 11: validación de ingredientes, aprobación y Descubrir).

## Fase 7. Carga completa, fuente por fuente

**Qué implementamos.** Repetimos el piloto en grande, empezando por las fuentes que mejor resultado dieron, con un control que detecta recetas repetidas.

**Qué podrás ver.** Una Biblioteca con cientos de recetas y la respuesta real a "¿qué cocino hoy con lo que tengo?".

---

# BLOQUE B — Terminar y proteger la app

## Fase 8. Pantalla de inicio real, recuperar contraseña y pulido

**Qué implementamos.**
1. **Pantalla de inicio** con sus tres estados (Documento 3, HOME-001): si no tienes ingredientes, te invita a añadir el primero; si tienes ingredientes pero no recetas, te lleva a crear una receta o explorar; y en el estado normal te enseña **"Listo para cocinar"**, con tus recetas verdes, y un contador discreto de "X listas · Y casi listas". Si hoy no tienes ninguna verde, un mensaje amable que te lleva a la lista de la compra. **Sin alertas negativas** (Decisión 12).
2. **Recuperar contraseña**: el enlace "¿Olvidaste tu contraseña?" que hoy no hace nada, y la pantalla para fijar una nueva.
3. **Pulido**: pantallas de "cargando" y de error cuando falla la conexión en los cinco flujos principales, y revisar las conversiones de unidades de los ingredientes del catálogo inicial que quedaron a medias.
4. **Decidir un caso límite**: qué hace el semáforo si marcas un ingrediente básico (sal, aceite) como agotado. Te propongo opciones con ejemplos cuando lleguemos.

**Qué podrás ver.** Una app que se siente completa al abrirla, y que no te deja fuera si pierdes la contraseña.

**Por qué aquí.** Con la Biblioteca llena, el inicio tiene contenido real que mostrar. Si prefieres, puede adelantarse: no depende técnicamente de las fases anteriores.

## Fase 9. Demostrar que la app es segura y dejar el código ordenado

**Qué implementamos.**
1. **Pruebas de aislamiento entre usuarios.** Hoy la app habla directamente con la base de datos y lo único que impide que un usuario vea datos de otro son las reglas de acceso. Nunca se ha probado. Creamos dos usuarios de prueba y, para cada tabla, intentamos leer y escribir datos del otro; todos los intentos deben fallar. Se ejecuta solo en cada cambio.
2. **Ordenar el código.** Ahora hay 77 puntos repartidos por 15 ficheros donde las pantallas hablan directamente con la base de datos, y algunos ficheros tienen 900 líneas. Movemos todo ese acceso a un único sitio y partimos los ficheros gigantes, sin cambiar lo que ve el usuario.
3. **Comprobación visual automática**: sin sombras ni degradados, colores del semáforo solo para el semáforo, tipografías correctas.

**Analogía.** Es cambiar la instalación eléctrica antes de ampliar la casa. No se ve, pero con la ampliación (comunidad y móvil) sería mucho más caro y arriesgado hacerlo después.

**Qué podrás ver.** Un informe "13 de 13 tablas aisladas" y avisos automáticos si alguien rompe la guía de estilo.

**Por qué aquí.** Antes de abrir la app a otros usuarios (bloque C) la seguridad debe estar demostrada, y el orden del código es requisito para pasar al móvil (bloque D). (Origen: chat PLAN_05, partes sobre capa de datos, seguridad y consistencia visual.)

---

# BLOQUE C — La comunidad

## Fase 10. Panel del Administrador: revisar ingredientes nuevos

**Qué implementamos.** Una zona solo para ti donde ves los ingredientes que crean los usuarios y los **apruebas, fusionas con uno que ya existe, o rechazas**. Al aprobar uno, la app trae sus datos nutricionales de una base de datos externa. Y construimos las automatizaciones que hoy faltan: al validar o fusionar un ingrediente, todas las recetas y despensas que lo usaban se actualizan solas, y la nutrición de las recetas se recalcula sola.

**Decisión previa tuya:** de dónde sacamos la nutrición (Open Food Facts o USDA). Ya usamos USDA para los pesos; mi recomendación es seguir con USDA. Te lo planteo con evidencia cuando toque.

**Qué podrás ver.** Una lista de ingredientes pendientes con botones Aprobar / Fusionar / Rechazar, y la receta de un usuario que usaba ese ingrediente quedando lista para compartir.

**Por qué aquí.** Es la pieza que desbloquea todo lo demás de la comunidad: una receta solo se puede hacer pública si todos sus ingredientes están validados. (Origen: PRD §2.2 y §3.1; Decisiones 9, 20 y 22; deuda técnica sobre los tres automatismos.)

## Fase 11. Aprobar recetas y abrir "Descubrir"

**Qué implementamos.**
1. **Revisión de recetas propuestas**: ves cada receta que un usuario propone, y la **apruebas o la devuelves con comentarios** para que la corrija.
2. **Descubrir**: la pestaña deja de ser un cartel y muestra el catálogo de recetas aprobadas, con **tu semáforo aplicado** sobre tu despensa, el nombre de quien la creó, un buscador y el botón "Guardar en mi biblioteca" (Documento 3, DIS-001/002). Al guardar una receta del catálogo, el semáforo y la lista de la compra funcionan igual que con las tuyas.
3. **Moderación**: un botón para **reportar** una receta o ingrediente inapropiado y una forma de retirarlo. Apple lo exige a las apps con contenido de usuarios.

**Qué podrás ver.** El recorrido completo que me describes: un usuario crea una receta en privado, la propone, tú la apruebas y otro usuario la descubre y la guarda.

**Por qué aquí.** Necesita la fase 10 (ingredientes validados) y la 9 (seguridad demostrada, porque ahora hay datos de otras personas a la vista). (Origen: PRD §3.2, §4.6, §12.1; Documento 3; Decisiones 8 y 20.)

## Fase 12. Editar recetas ya públicas, y avisos

**Qué implementamos.**
1. **Editar sin romper el catálogo** (Decisión 28): si un usuario edita una receta que ya es pública, sus cambios pasan a revisión; mientras tanto él ve su versión como "en revisión" y los demás siguen viendo la aprobada. Antes de empezar a editar, un mensaje le explica cómo funciona. Al aprobar, la nueva sustituye a la anterior.
2. **Avisos** (si decides que los haya): cuando validas un ingrediente suyo, cuando aprobamos o rechazamos su receta, o cuando una receta de su biblioteca pasa de naranja a verde. Hay que decidir el momento y proveedor; pedir permiso de avisos demasiado pronto baja la aceptación, por eso va aquí y no antes.

**Qué podrás ver.** El usuario edita, ve "en revisión", tú apruebas y le llega el aviso.

**Por qué aquí.** Es un refinamiento del circuito de la fase 11 y no tiene sentido antes de que exista. (Origen: Decisiones 21 y 28; PRD §13.)

---

# BLOQUE D — Móvil y funciones avanzadas

## Fase 13. App móvil y web desde una sola base, y tiendas

**Qué implementamos.**
1. **Una sola app para iPhone, Android y web** con Expo (el plan de agosto: primero un esqueleto con una pantalla, luego el sistema de diseño, luego las pantallas del bucle principal una a una, y al final retirar la web actual). La web actual se congela porque aún no se ha lanzado.
2. **Publicación en App Store y Google Play**, y decidir costes antes del primer lanzamiento: Apple 99 $/año, Google 25 $ una vez, Supabase de pago desde 25 $/mes.

**Qué podrás ver.** La app instalada en tu móvil.

**Por qué aquí.** Es el destino definitivo del proyecto (PRD §1.3). Los idiomas ya se habrán hecho en la fase 2 y los ficheros de traducción se reutilizan. Necesita el código ordenado (fase 9). Los dos primeros pasos del móvil se pueden preparar en paralelo con las fases anteriores. (Origen: PRD §1.3, §9 y §12; Decisiones 1, 2 y 19; chat PLAN_05.)

## Fase 14. Productividad avanzada (futuro, cada una con su propia decisión)

Cuatro funciones definidas en el PRD (§11, "Ola 3") y que solo haríamos con decisión tuya, una a una:
- **Escáner de código de barras** para añadir productos a la despensa.
- **Dictado por voz o pegar texto** para crear una receta, con IA que la estructura.
- **Grupos familiares** con despensa y lista de la compra compartidas en tiempo real.
- **Conversión de unidades con IA** para medidas raras.

Las **fechas de caducidad** se descartaron del MVP (Decisión 5) y no las incluyo; si alguna vez las quieres, se añaden aquí.



---

## Orden y qué puede ir en paralelo

Primero la fase 1 (extracción). Justo después, la fase 2 (idiomas). La fase 3 (reconstruir la base de datos) puede ir en paralelo con las dos. Sigue la cadena 4 → 5 → 6 → 7 (traductor, revisión, piloto privado, carga completa). El bloque B (8 y 9) puede intercalarse cuando quieras. Los bloques C y D van en su orden, y cada función de la fase 14 necesita su propia decisión.

## Lo que sigue sin autorizar

El piloto de carga (fase 6) necesita tu autorización expresa cuando lleguemos, y cada migración de base de datos se aplica solo con un permiso puntual tuyo.

## Documentos que cambian al guardar este plan

`docs/plan.md` (plan activo), Documento 4 (decisión D-040), deuda técnica (nota sobre el plan), registro de fuentes de recetas (fuentes de la extracción) y `CHANGELOG.md`. El PRD y el Mapa de Pantallas cambiarían solo si decides algo nuevo (por ejemplo, la pantalla del panel del Administrador, que el Mapa aún no describe).
