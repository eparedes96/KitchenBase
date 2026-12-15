# Diseño de la carga de recetas en KitchenBase (versión 4)

Fecha: 2026-12-15. Es solo diseño: no se ha tocado Supabase, ni migraciones, ni documentos de referencia.
Versión 2: decisiones de Enrique del 15-12 a las 13:23 (admin lo ve todo, publicación inmediata, metadatos, nombres formalizados con traducciones, sinónimos y plurales, tipos de medida por ingrediente y líneas sin cantidad).
Versión 3: respuestas de Enrique del 15-12 a las 14:08 (un nombre, un solo ingrediente; todos los ingredientes entran como ellos mismos; idioma como dato de la receta y traducciones futuras; admin todopoderoso). El rol de administrador ya está preparado como migración 015 en la PR 74, sin aplicar.
Versión 4 (15-12, 15:23): la migración 015 (rol de administrador) está aplicada y tu cuenta es admin. Correcciones tuyas: los ingredientes raros se manejan caso a caso (sustituye «todos entran como ellos mismos»); el Administrador cambia recetas entre privada y pública, Sistema publica siempre; el idioma original es un metadato obligatorio. Doc 4 (D-078 a D-084) y Doc 2 escritos en la PR de documentos.

Analogía: las 891 recetas cosechadas son cajas de compra ya desempaquetadas en la cocina de Enrique (el PC). La app es el almacén con estanterías fijas. Este documento decide **dónde va cada cosa**, qué estanterías nuevas hay que montar y qué reglas del almacén cambian.

## 1. Qué he comprobado (y qué no)

Base de datos hoy (consulta de solo lectura): 25 ingredientes, 10 categorías, 11 unidades (gramo, kilogramo, mililitro, litro, cucharada, cucharadita, taza, unidad, diente, hoja, pizca), 15 conversiones, 20 recetas, 9 ingredientes en cuarentena. La tabla de traducciones está vacía. No existe ningún concepto de «administrador» en la base: hoy tu cuenta es igual que cualquier otra.

Bandeja del PC: 891 recetas (267 TheMealDB, 265 Directo al Paladar, 178 Recetas de la Abuela, 90 recetas-cocina, 82 Wikilibros, 5 recetas.com, 4 recetasgratis).

Muestra leída a fondo: 12 recetas, 137 líneas. Sirve para ver problemas, no para dar porcentajes firmes:
- Ninguna línea está enlazada al catálogo; todas tienen `is_key` en falso.
- Nombres sin normalizar: «cebolla», «cebolla roja», «cebolla cabezona roja», «onion», «red onion». Unos 110 nombres distintos en 137 líneas.
- 22 % de líneas sin cantidad («sal», «pimienta al gusto»).
- Unidades que no existen en la base: «rama», «trozo», «libra».
- TheMealDB en inglés y sin raciones ni tiempo.

Comprobado en el código del semáforo: **hoy una línea sin cantidad rompe el cálculo**. Si el ingrediente está en la despensa, el motor intenta convertir «nada» a gramos, no puede, y marca la línea como que falta (amarillo o naranja) aunque lo tengas. Por eso permitir líneas sin cantidad exige cambiar el motor (sección 4).

## 2. Cómo se leen las recetas extraídas

Un **lector** en el PC, junto a la cosecha, recorre `bandeja/` y deja por cada receta un **paquete de carga** (un fichero), sin tocar la base. Cada receta sale en un estado:
- **lista**: todo reconocido y completo.
- **falta ingrediente**: alguna línea apunta a un ingrediente que aún no está en el catálogo.
- **falta decisión**: algo que solo tú puedes resolver.
- **apartada**: no cumple (sin pasos, pasos de otro plato…), con motivo.

Es repetible: mismas entradas, mismo resultado. Informe por tanda con los números.

## 3. Ingredientes: nombres formalizados

### 3.1 Un nombre oficial y muchos nombres de búsqueda

Cada ingrediente tiene **un nombre oficial** en español, en singular y con mayúscula inicial: «Aceituna». Es el que se ve en la app.

Y una lista de **nombres alternativos**, cada uno con su idioma y su tipo:

| Nombre | Idioma | Tipo |
|---|---|---|
| Aceitunas | es | plural |
| Oliva | es | sinónimo |
| Olivas | es | plural de sinónimo |
| Olive | en | traducción |
| Olives | en | plural de traducción |

Analogía: el nombre oficial es el DNI; los alternativos son los apodos con los que la gente lo llama. El lector busca por apodo y siempre anota el DNI.

Reglas:
- Se compara sin mayúsculas ni acentos y sin espacios dobles, pero se guarda bien escrito.
- **Un nombre solo puede pertenecer a un ingrediente**, en todo el catálogo y en todos los idiomas (la base lo impedirá). Si una receta dice «pimiento» a secas, «Pimiento» es su propio ingrediente, distinto de «Pimiento rojo».
- Al cargar una receta, cada línea se cruza con todos los nombres posibles: si coincide, se enlaza; si no, va a revisión para crear el ingrediente.
- La traducción preferida de cada idioma se marca, para que la app muestre «Olive» cuando haya idioma inglés.
- La preparación no forma parte del nombre: «picada finamente» va a la nota de la línea.
- La variedad que cambia el plato es otro ingrediente (cebolla roja frente a cebolla), con sus propios alternativos.

Nota de diseño: ya existe una tabla genérica de traducciones, pensada para mostrar textos traducidos. Propongo **no usarla para los nombres de ingredientes**, porque aquí se necesita buscar por el texto («olivas» → ¿qué ingrediente?) y saber el tipo (plural, sinónimo). La tabla genérica sigue sirviendo para otros textos.

### 3.2 Tipos de medida de cada ingrediente

Cada ingrediente dice **de qué formas se puede medir**:

| Ingrediente | Unidad base | Se puede medir en | Conversiones necesarias |
|---|---|---|---|
| Cebolla | g | peso y piezas | 1 unidad = X g (USDA) |
| Arroz | g | peso; tazas como medida casera | 1 taza = X g (USDA) |
| Caldo | ml | volumen | ninguna (ml, l, taza, cucharada son volumen) |
| Aceite | ml | volumen; a veces peso | 1 g = X ml (densidad USDA) |
| Ajo | g | peso, dientes, cabezas | 1 diente = X g, 1 cabeza = X g |

La unidad base sigue siendo g o ml (regla de oro del proyecto: el semáforo lo reduce todo a ella). Lo nuevo es un campo con las **formas permitidas** (peso, volumen, piezas) y la lista de medidas caseras con su conversión. Sirve para dos cosas:
1. **Validar**: «2 unidades de arroz» o «300 ml de cebolla» van a revisión.
2. **Pedir solo las conversiones que hacen falta**: una por cada pareja ingrediente-unidad que de verdad aparece en las recetas, con peso USDA. Si no hay dato USDA, se marca «sin peso» y la receta se carga igual (en el semáforo esa línea se comporta como «sin cantidad» hasta que haya peso).

Unidades nuevas: «rama», «trozo», «cabeza», «lata», «loncha», «vaso», «puñado» como unidades de conteo o caseras, con conversión por ingrediente. «Libra» y «onza» no hacen falta como unidad: se convierten a gramos al leer (constantes fijas).

### 3.3 Alta de ingredientes nuevos

1. **Censo**: todos los nombres de las 891 recetas, normalizados, con cuántas recetas los usan y con qué unidades.
2. **Agrupar**: la IA junta solo las formas del mismo ingrediente (plural, sinónimo, traducción: «aceituna», «aceitunas», «olivas», «olives») y propone una ficha: nombre oficial, alternativos con tipo e idioma, categoría, unidad base, formas de medida, si es clave por defecto.
3. **Pesos**: conversiones USDA para las parejas usadas.
4. **Revisión tuya** por lotes, de más frecuente a menos, en la pantalla de revisión.
5. Con lo aprobado se prepara la carga de datos del catálogo, que autorizas tú.

**Ingredientes raros, caso a caso** (decisión tuya, sustituye a «todos entran como ellos mismos»): «chorizo colombiano» no es un ingrediente distinto de «chorizo» (no hay diferencia objetiva) y no merece ficha propia. No hay regla automática ni umbral: cada caso dudoso va a revisión con una propuesta de la IA (unirlo a un ingrediente existente como nombre alternativo, ponerlo como nota de la línea o crearlo), y decides tú.

**Categorías**: faltan al menos frutos secos y semillas, bebidas y alcoholes, harinas y repostería, conservas y salsas, azúcares y dulces. Propuesta: añadirlas.

**Ingrediente clave**: hereda del ingrediente; sal, pimienta, aceites, especias, agua y opcionales, no; el resto, sí, con revisión.

## 4. Líneas sin cantidad

Decidido por ti: tiene que poder no haber cantidad. Lo que implica:

- **Base**: la cantidad y la unidad de cada línea de receta pasan a ser opcionales (hoy son obligatorias). Regla: o van las dos o ninguna.
- **Semáforo**: una línea sin cantidad cuenta como cubierta **si el ingrediente está en tu despensa, en cualquier cantidad**; si no está, falta (igual que hoy). Es el mismo trato que ya tienen los básicos.
- **Lista de la compra**: un ingrediente sin cantidad se añade a la lista sin cantidad («Sal»). La cantidad necesaria de la lista también pasa a ser opcional.
- **Pantallas**: la ficha de receta muestra «al gusto» o solo el nombre; la lista de la compra, solo el nombre. Hay que tocar el código de la ficha y de la lista.

**Choca con una regla del proyecto**: el motor del semáforo está congelado y solo se cambia con una decisión registrada. Tu mensaje es esa decisión; la registro como entrada nueva del Doc 4. Además, por las normas de trabajo, un cambio que toca el motor solo se aplica en una versión estable y con tu permiso expreso para esa migración.

## 5. Quién ve qué

Decidido por ti:
- **Sistema publica**: sus recetas entran con estado «pública» y fecha de publicación. **El Administrador puede pasar cualquier receta de privada a pública y al revés.** Las recetas de los usuarios siguen privadas hasta que exista el flujo de publicación.
- **El administrador es todopoderoso**: ve y cambia cualquier fila de cualquier tabla (recetas privadas de cualquiera, cuarentena, despensas, listas de la compra, historial y catálogo). Preparado en la migración 015 (PR 74): lista de administradores, comprobación «¿es admin?» y una regla extra en cada tabla. Los usuarios normales no notan nada. Probado en una base de pruebas local. Al aplicarla se añade tu cuenta a la lista.

Aviso: al ser públicas, los textos con todos los derechos reservados quedan visibles para cualquier usuario que invites. Para uso propio no cambia nada; antes de abrir la app a otros convendrá usar el filtro por licencia que ya llevan.

## 6. Dónde se archiva cada cosa

| Dato | Dónde | ¿Existe? |
|---|---|---|
| Título, raciones, tiempo, dificultad | `recipes` | sí |
| Fuente, URL, licencia (texto) | `recipes.source_*` | sí |
| Origen, lote, fecha de carga | `recipes.origin`, `import_batch`, `imported_at` | sí |
| Idioma de la receta | **Columna nueva** en `recipes` (hace falta para filtrar por idioma y para las versiones traducidas) | no |
| Autor original, cocina, etiquetas, clase de licencia, crédito, avisos de calidad (raciones estimadas, dificultad supuesta…), versión del formato, identificador en la fuente, URL original | **Tabla nueva de procedencia**, una fila por receta | no |
| Texto original de cada línea y sección (masa, relleno) | **Columnas nuevas** en las líneas de receta | no |
| Ingredientes y pasos | `recipe_ingredients`, `recipe_steps` | sí |
| Nombres alternativos de ingredientes | **Tabla nueva** | no |
| Formas de medida del ingrediente | **Columna nueva** en `ingredients` | no |
| Lista de administradores | **Tabla nueva** | no |
| Kcal por ración | `recipes.kcal_*` | sí, vacío por ahora |

La procedencia lleva una clave única (fuente + identificador) para que repetir la carga no duplique. Pasos: directos a `recipe_steps`, en su idioma original, texto tal cual.

## 7. Cómo se carga (cuando toque)

1. Primero el catálogo (ingredientes, nombres, conversiones) aprobado por ti.
2. Después las recetas: una transacción por receta (entra entera o no entra) y una etiqueta de lote por tanda para poder deshacerla.
3. Piloto de 30, verificación (conteos, que el semáforo responde sin errores, que se ven en la app), y luego el resto.
4. Cada ejecución contra la base real, con tu permiso para esa acción.

## 8. Idioma y traducciones

- Cada receta guarda su **idioma original como metadato obligatorio** (columna en `recipes`). Se cargan tal cual, también las 267 en inglés.
- **Objetivo (tuyo)**: traducirlas y tener varias versiones de cada receta. Pendiente de diseñar: dónde viven las versiones traducidas (tabla de traducciones de recetas o filas hermanas), quién traduce y cómo se marca una traducción automática.
- **Pendiente de decidir**: si cada usuario ve solo las recetas de su idioma, todas, o lo elige en sus ajustes.
- Los ingredientes ya quedan preparados: la traducción preferida de cada idioma está en sus nombres alternativos.

No queda nada más abierto en el diseño de la carga, salvo estos dos puntos de idioma, que no bloquean cargar.

## 9. Cambios de esquema (todos esperan tu permiso)

En este orden, cada uno en su migración:
0. **Rol de administrador**: migración 015, PR 74 (hecha, sin aplicar).
1. **Estructura** (aditiva): tabla de nombres de ingredientes (con nombre único en todo el catálogo); tabla de procedencia; idioma en `recipes`; columnas nuevas en líneas de receta y en ingredientes.
2. **Líneas sin cantidad** (toca el motor del semáforo y la lista de la compra): solo en versión estable, con la decisión citada.
3. **Datos de catálogo**: categorías, unidades, ingredientes, nombres y conversiones aprobados.

Además hay cambios en la app: ficha de receta, lista de la compra, mostrar autor y crédito.

## 10. Cambios propuestos a documentos (no regenerados; esperan tu confirmación)

Doc 4, entradas nuevas:
- D-078: rol de administrador todopoderoso (ya citado en la PR 74).
- D-079: publicación: recetas de Sistema y Administrador públicas al instante; las de usuarios, privadas hasta tener el flujo de publicación.
- D-080: nombres de ingredientes: nombre oficial más nombres alternativos con idioma y tipo (plural, sinónimo, traducción); un nombre pertenece a un solo ingrediente; lo que no casa va a revisión para crearlo; todos los ingredientes entran como ellos mismos; no se usa la tabla genérica de traducciones para ellos.
- D-081: formas de medida por ingrediente y conversiones solo para parejas usadas, con peso USDA.
- D-082: líneas sin cantidad, con el cambio del motor del semáforo y de la lista de la compra. **Levanta parcialmente la congelación del motor.**
- D-083: procedencia y metadatos de cada receta cargada; idioma como columna de la receta; traducciones en varias versiones (diseño pendiente) y visibilidad por idioma (pendiente).
- D-084: lector de recetas y estados de carga.

Doc 2 (Modelo de datos): tablas nuevas (administradores, nombres de ingredientes, procedencia), idioma en `recipes`, columnas nuevas (formas de medida, texto original y sección de la línea), cantidad y unidad opcionales en líneas de receta y lista de la compra, reglas de lectura nuevas, categorías y unidades añadidas.
Doc 3 (Mapa de pantallas): ficha de receta («al gusto», autor original, crédito) y lista de la compra sin cantidad.
Doc 1 (PRD): publicación inmediata de recetas de carga y rol de administrador.

## 11. Hilos siguientes (en espera)

**Hilo 2, gran tanda de extracción**: Haiku saca el bruto de internet, se ordena y deduplica, y pasa por los jueces locales; mide y refina fallos. No toca la base.

**Hilo 3, carga de todas las recetas**: censo, alta de ingredientes por lotes, migraciones aprobadas, piloto de 30, verificación y resto con lote y reversión. Cada paso sobre la base real con tu permiso.
