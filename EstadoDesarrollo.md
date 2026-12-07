# Estado del desarrollo

## Preparación para GitHub (6 de diciembre de 2026)

La interfaz usa navegador para Facebook, Instagram y X; no integra las API de Meta ni la API de X. Se verificaron recolecciones y análisis guardados en Azure SQL: Steam (200 reseñas), Instagram (71 comentarios) y YouTube (200 comentarios). La suite local tiene 44 pruebas aprobadas. `README.md` e `InicioRapido.md` describen el arranque actual mediante `requirements.txt`, con el modelo local en `requirements-local.txt`. Para la entrega en Git se excluyen `.env`, datos locales, perfiles, modelos, cachés y archivos de agentes o skills; los archivos permanecen en este equipo. Las secciones posteriores documentan también etapas históricas del desarrollo.

## Azure SQL conectado (5 de diciembre de 2026)

La base `azurepy_db` está creada en el servidor `azurepydb`, región Brazil South, con autenticación SQL, suscripción Azure for Students y facturación por encima del límite deshabilitada. La IP del cliente se agregó a las reglas de red. La cadena está en `.env` sin compartir la contraseña en el chat. `main.py --probar-azure-sql` respondió correctamente con `Base: azurepy_db`.

Se sincronizaron 30 recolecciones, 1232 opiniones únicas, 1482 vínculos, 12 análisis y una comparación. Los cinco conteos coinciden con SQLite. Una segunda sincronización terminó en segundos sin duplicar filas. La vista de Resultados abrió las 30 recolecciones y las 39 opiniones de la última desde Azure SQL. Se probaron escrituras reales de recolección, análisis y comparación con transacciones reversibles; no dejaron registros adicionales. `data/configuracion.json` selecciona `azure_sql` como base activa.

## Modelo local y Azure SQL (5 de diciembre de 2026)

El modelo CardiffNLP quedó instalado y en caché. Se ejecutó sin red sobre un comentario de muestra y devolvió sentimiento positivo con 93 % de confianza. Resultados ahora muestra las predicciones locales por opinión junto a las de Azure cuando existe una comparación guardada. La suite local tiene 44 pruebas aprobadas.

`storage/SincronizadorAzureSql.py` copia el historial SQLite existente a cinco tablas `app_` de Azure SQL usando `mssql-python`. La operación es transaccional e idempotente; Ajustes la ejecuta en un hilo y muestra el estado. `RepositorioAzureSql` guarda y consulta el historial directamente en la base remota. `AZURE_SQL_CONNECTIONSTRING` se configura en `.env`, y la elección de base en `data/configuracion.json` sin secretos. SQLite permanece como copia local del historial anterior, sin recibir automáticamente los nuevos datos guardados en Azure SQL. La suite tiene 44 pruebas locales aprobadas y la integración se probó con el recurso real.

## Reanudación actual (5 de diciembre de 2026)

La interfaz aprobada ya tiene inicio con URL, Ajustes para límites y sesiones, Historial, recolección en segundo plano de las seis fuentes, apertura automática del resultado, botones de Azure y comparación local, y exportación desde Resultados. SQLite conserva el historial existente. Facebook, Instagram y X tienen un conector Playwright con perfil persistente y lectura de DOM, pero faltan pruebas reales desde estos perfiles antes de declarar que cumplen el requisito de una URL sin extensión. El navegador aparece cuando la lectura oculta no encuentra comentarios; el usuario puede resolver allí la verificación. Los resultados vacíos no se guardan. La suite actual tiene 35 pruebas aprobadas, entre ellas el enrutamiento de URLs a las tres redes y la prevención de guardado vacío. Los apartados históricos siguientes describen hitos anteriores y pueden mencionar estados ya superados.


## Prueba de Facebook con enlace compartido

El enlace `https://web.facebook.com/share/p/1CTAUxnH2z/` redirige a una publicación de grupo. La versión anterior leía solo 10 comentarios directos porque desplazaba la página y no el contenedor interno del diálogo. Tras corregir el desplazamiento, la prueba real sin escritura en SQLite obtuvo 39 comentarios directos únicos con ID. El contador del post mostraba 98, pero no se verificó que los 59 restantes fueran exclusivamente respuestas: podrían incluir contenido filtrado o aún no cargado. El conector sigue respetando la regla de excluir respuestas anidadas.

## Validación de sesiones (5 de diciembre de 2026)

Instagram: con la sesión iniciada en Ajustes, el enlace de prueba abrió el reel pero dejó el panel de comentarios cerrado. El conector ahora abre ese panel. En la prueba real leyó 28 comentarios con ID y fecha; los primeros IDs coinciden con el JSON anterior de 12. No se ha demostrado todavía que los 28 sean todos los comentarios directos ni que no haya respuestas entre ellos.

Facebook: el enlace de grupo cargó en el perfil de Ajustes y el conector leyó 10 comentarios directos con ID. Se corrigió la limpieza de la fecha relativa en el texto y se probó el filtro «Todos los comentarios». La página sigue mostrando solo 10 directos en la prueba automatizada; la captura anterior de 70 de la extensión podía incluir respuestas. Falta resolver la paginación y verificar el número de comentarios directos. Ninguna de estas pruebas escribió en SQLite.

La verificación de TikTok conserva la apertura de Chrome como respaldo. Cuando se detecta el texto del puzzle conocido, se intenta centrar una ventana compacta de hasta 960 × 820 píxeles con CDP; la persona resuelve el desafío directamente en Chrome. Tras desaparecer el puzzle, Chrome se minimiza mientras la recolección continúa y se cierra al terminar; el navegador de TikTok se inicia silenciado. No se reenvían movimientos ni capturas a la interfaz. Si CDP falla, Chrome permanece usable a tamaño normal. El cambio pasó pruebas automatizadas, pero queda pendiente una verificación real del puzzle.

## Inicio actual

La portada usa el nombre «Analizador de sentimientos», presenta seis logos SVG locales de las fuentes y muestra el logo detectado dentro del campo URL. El estado de éxito se redujo a la cantidad de comentarios o reseñas extraídos. La altura mínima evita que la lista de plataformas se comprima en ventanas pequeñas.

## Exportación actual

Resultados pide nombre y ubicación para CSV, Excel o PDF. Tras guardar, muestra una confirmación propia con contraste claro, la ruta seleccionable y botones para copiarla, abrir la carpeta o cerrar. Excel usa una tabla de detalle con filas alternadas y filtros; las líneas de cuadrícula están activadas en Resumen y Detalle. La hoja Resumen incluye gráficos de columnas de un solo color, con valores legibles, para sentimientos y temas cuando hay frases clave. Los archivos existentes no se sobrescriben automáticamente.

## Límites y resultados actuales

Todas las fuentes tienen máximo 200 y valor inicial 200. Ajustes guarda cada cambio inmediatamente en `data/configuracion.json`; la ausencia de ese archivo antes hacía que YouTube volviera a 20. Un límite es un máximo solicitado, no una garantía de disponibilidad de comentarios directos. La tendencia temporal se retiró de la interfaz, la consola y los informes; el historial y los análisis previos siguen siendo compatibles. Resultados separa navegación y acciones en filas y cambia los paneles a disposición vertical cuando la ventana es estrecha.

## Navegación unificada

Inicio, Ajustes y Resultados se muestran en un solo QStackedWidget. Tras recolectar, Resultados se selecciona automáticamente; su historial está oculto hasta pulsar el botón correspondiente. Inicio vuelve a la entrada de URL. La tendencia temporal divide los días ordenados en dos grupos equilibrados por cantidad de opiniones clasificadas, con al menos cinco en cada grupo, y muestra cambios en puntos porcentuales. Si todas las opiniones tienen la misma fecha, no se calcula.

## Arquitectura actual

La aplicación se ejecuta localmente. La consola coordina el detector de URLs, los conectores, SQLite, el SDK de Azure AI Language y los exportadores. El almacenamiento y el análisis ya están en módulos independientes. La vista PySide6 consulta los resultados persistidos; la coordinación de recolección y análisis se podrá mover a un servicio compartido cuando se construya la pantalla principal.

| Ruta | Responsabilidad |
|---|---|
| `main.py`, `ui/VentanaPrincipal.py`, `ui/ConsolaTemporal.py`, `ui/VistaResultados.py` | Pantalla principal PySide6 de URL y detección, comandos de consola y vista de resultados guardados. |
| `domain/Modelos.py` | Modelos de plataforma, fuente, opinión, recolección y análisis. |
| `collectors/` | Detección por dominio para las fuentes del plan y conectores de Steam, YouTube, TikTok, Facebook e Instagram. X solo tiene detección por URL. |
| `storage/RepositorioSqlite.py` | Persistencia de recolecciones, opiniones y ejecuciones de análisis. |
| `analysis/AnalizadorAzure.py`, `analysis/ComparadorLocal.py` | Clasificación con Azure y comparación opcional con CardiffNLP. |
| `analysis/ResumenOpiniones.py` | Frecuencia de temas y comparación temporal. |
| `exports/` | Salidas CSV, Excel y PDF a partir de análisis guardados. |
| `tests/` | Pruebas automatizadas del detector. |

## Recolección

- **Steam.** Extrae el ID del juego de su URL, consulta los metadatos y pagina reseñas recientes en español con `GetAppReviews`. Guarda texto, ID externo, fecha en UTC y recomendación del jugador cuando está disponible. Steam se presenta como fuente adicional de reseñas.
- **YouTube.** `youtube-comment-downloader` recorre las páginas de comentarios públicos sin clave manual; el conector excluye entradas marcadas como respuestas, deduplica por ID y conserva la fecha UTC cuando está disponible. oEmbed proporciona título y canal; Playwright queda como alternativa si falla el descargador. El límite de la interfaz es 1 a 100 (20 por defecto). En `UP2g330Nj14`, el navegador encontró 30 comentarios principales; el descargador obtuvo 51 entradas, 32 principales y 19 respuestas, y una prueba real de la ventana guardó las 32 principales en una base temporal al solicitar 60. La diferencia demuestra que la ruta anterior perdía dos comentarios principales. No se promete exhaustividad si YouTube filtra u oculta contenido. La recolección desde la ventana evita modificar el historial si la fuente no devuelve comentarios.
- **TikTok.** El conector actual de `main.py` acepta URLs directas y enlaces cortos, pero su lectura del DOM solo se validó con una página simulada. No se guardó una recolección vacía cuando una prueba real no mostró el panel. El prototipo aislado de intercepción de respuestas sí obtuvo comentarios reales; falta integrarlo al flujo principal.
- **TikTok desde la interfaz.** La pantalla principal llama a `collectors.ConectorTikTokRed` en un hilo, con Playwright oculto y el perfil persistente `data/browser/tiktok_prototipo/`. Abre el panel, escucha solo `/api/comment/list/`, deduplica por `cid`, muestra progreso y guarda comentarios principales con ID y fecha. Excluye las respuestas incluidas en `reply_comment` y las respuestas de `/api/comment/list/reply/`, según la regla aclarada por el usuario. El límite es configurable de 1 a 1000 (200 por defecto); la espera tolera ocho desplazamientos sin novedades y hasta diez minutos, según el límite. En el video `@angello2207/video/7715590799186054420`, TikTok mostró 87, la app guardó 36 principales y la primera carga anunció 45 respuestas a los 17 principales recibidos. La prueba que abrió hilos llegó a 48 mezclando principales y respuestas; ese comportamiento se retiró y no representa el criterio actual. El conector reabre Chrome visible si la sesión oculta recibe un desafío para que el usuario lo resuelva. No guarda una recolección vacía.
- **Facebook.** El conector Graph API consulta publicaciones de Página con token, pero sigue sin validación real. La vía sin token usa una extensión local en Chrome/Brave para extraer comentarios visibles y `main.py --importar-facebook-json ARCHIVO` para guardarlos. Se verificaron 70 comentarios reales de una publicación de grupo, todos con ID y fecha, guardados como recolección #8 y reabiertos desde el historial. La extensión no ejecuta Azure ni escribe en SQLite. El enlace corto compartido por el usuario resolvió a ese post de grupo.
- **Instagram.** El conector Graph API busca el enlace entre los medios de la cuenta profesional autorizada y consulta sus comentarios principales; no se ha validado con datos reales. La extensión local versión 0.4.0 obtuvo 12 comentarios visibles de un reel con ID, autor, texto y fecha UTC. `main.py --importar-instagram-json` los guardó como recolección #9 y `--ver 9` los reabrió. Aún falta desplazamiento para cargar más comentarios y probar otras publicaciones.
- **X.** La actividad lo exige. La extensión versión 0.6.0 extrajo seis respuestas reales con ID, autor y texto, sin API de pago. La vista no mostró fechas exactas. `main.py --importar-x-json` las guardó como recolección #10 y `--ver 10` las reabrió. Falta desplazamiento para cargar más respuestas y probar otras publicaciones.

### Investigación sin claves de API

Se probaron herramientas gratuitas para YouTube, Facebook, Instagram y X. [`docs/InvestigacionScrapingSinClaves.md`](docs/InvestigacionScrapingSinClaves.md) registra herramientas, publicaciones de prueba, resultados y límites. `youtube-comment-downloader` obtuvo cinco comentarios reales sin clave. `facebook-scraper` no obtuvo comentarios verificables del grupo compartido ni de una publicación de ejemplo. El usuario confirmó que el post de grupo y sus comentarios son visibles en su navegador habitual aunque no pertenece al grupo; el Chrome nuevo de Playwright quedó en una verificación de Meta. `browser_extension/facebook/` obtuvo 70 comentarios reales con ID y fecha de ese post; `main.py --importar-facebook-json` los guardó y `--ver 8` los recuperó. La misma extensión ahora puede diagnosticar el DOM de reels de Instagram en el navegador habitual; todavía no se ha probado ese diagnóstico real. Instaloader leyó metadatos de un reel, pero exigió iniciar sesión para leer comentarios. La prueba pública de X con Playwright no cargó las respuestas; `twscrape` requiere una cuenta configurada. El siguiente paso es probar el acceso desde sesiones propias de navegador para Instagram y X. TikTok queda para el final.

### Opciones verificadas para TikTok

- **Página pública con Playwright.** El conector actual lee el DOM de comentarios visibles y permite abrir el panel manualmente. La prueba con el [video de ejemplo de TikTok](https://www.tiktok.com/@scout2015/video/6718335390845095173) encontró un contador de comentarios en los metadatos, pero la sesión de Chrome no renderizó el contenido. Esa prueba no valida la extracción real. Hará falta una sesión que muestre comentarios o un video accesible desde el navegador local.
- **Research API oficial.** [Query Video Comments](https://developers.tiktok.com/docs/en/research-api-specs-query-video-comments) devuelve texto, ID y fecha, hasta 100 comentarios por solicitud. Requiere un proyecto aprobado y el permiso `research.data.basic`. La [elegibilidad publicada](https://developers.tiktok.com/products/research-api/) está limitada a ciertas regiones e instituciones; no se debe asumir acceso desde Perú.
- **Display API y oEmbed.** La [Display API](https://developers.tiktok.com/docs/en/display-api-overview) expone perfiles y videos, y [oEmbed](https://developers.tiktok.com/docs/en/embed-videos) devuelve datos para incrustarlos. Ninguna de esas interfaces documenta la lectura de comentarios.

## Historial, análisis y exportaciones

La extensión local versión 0.4.0 incluye una primera extracción de comentarios visibles de Instagram basada en el enlace de cada fecha (`/c/ID/`) y el texto cercano. Aún necesita validación real; no se importa ni guarda en SQLite.

- **Historial.** Cada recolección y cada ejecución de análisis tienen su propio ID en SQLite. Las opiniones idénticas se reutilizan. Si cambia una reseña, la recolección anterior conserva su versión. `--ver ID` recupera el último análisis de esa recolección sin volver a llamar a Azure.
- **NLP.** El SDK procesa en lotes de hasta diez documentos, en español en el flujo actual. Se guardan los sentimientos positivo, negativo, neutral o mixto, los aspectos y las frases clave. Los errores por documento quedan registrados. Un análisis guardado antes de incorporar frases clave puede volver a generarse para incluirlas.
- **Temas y tendencias.** La consola cuenta cuántas opiniones contienen cada frase clave, agrupando variantes de mayúsculas y espacios. Cuando hay dos periodos distintos con al menos cinco opiniones fechadas y clasificadas por periodo, compara los porcentajes de sentimiento en puntos porcentuales.
- **CSV.** Una fila por opinión, con fecha, texto, sentimiento, aspectos y error de análisis. Usa UTF-8 con BOM y punto y coma.
- **Excel y PDF.** Excel contiene las hojas Resumen y Detalle. El PDF incluye conteos, porcentajes, un gráfico en gris y una conclusión. Ambos usan texto negro. Los dos informes muestran hasta cinco temas frecuentes y, cuando hay suficientes opiniones fechadas, la tendencia de sentimientos entre dos periodos. Los análisis antiguos sin frases clave muestran ese estado sin perder compatibilidad.
- **Pantalla principal.** `main.py` sin argumentos abre una ventana PySide6 para pegar la URL y detectar la plataforma. YouTube y TikTok recolectan en segundo plano con barra de progreso y guardado; las demás fuentes muestran su estado. Da acceso a los resultados guardados. El análisis Azure aún no se ejecuta desde esta ventana.
- **Vista de resultados.** `main.py --resultados` abre una ventana PySide6 basada en el boceto combinado. Lee el historial y el último análisis de cada recolección, filtra opiniones por texto y sentimiento, muestra conteos, barras de distribución, una nube simple de frases clave y la tendencia, y permite exportar el análisis seleccionado.
- **Comparación local.** `--comparar-local ID` ejecuta el modelo multilingüe de CardiffNLP sobre las mismas opiniones del último análisis Azure de esa recolección. SQLite guarda la comparación vinculada a la ejecución Azure sin modificarla. Las etiquetas positivo, negativo y neutral se comparan directamente; mixto y sin clasificar no tienen correspondencia directa. La consola y la vista de resultados muestran la última comparación guardada.

## Verificación y trabajo pendiente

Se verificó la recolección real de *Portal 2* y de comentarios de *Me at the zoo*, el guardado y reapertura del historial, y las tres exportaciones. En Windows se recreó `.venv` con Python 3.10.22 y se obtuvo otra recolección real de YouTube desde `main.py` usando Chrome instalado. El análisis de sentimiento con Azure fue confirmado por el usuario con su recurso. La extracción por lotes de frases clave, el cálculo de tendencias y la compatibilidad con análisis anteriores se comprobaron con respuestas simuladas. La comparación real de cinco opiniones de *Portal 2* con CardiffNLP coincidió con Azure en tres; el resultado se guardó y se volvió a abrir desde `main.py`.

1. Integrar la intercepción real de TikTok y los resultados reales de Facebook, Instagram y X en conectores reutilizables que funcionen desde la interfaz sin la extensión de diagnóstico. Ampliar desplazamiento y probar más publicaciones.
2. Revisar el diseño del CSV cuando se defina su presentación final.
3. Crear el recurso Azure SQL, configurar la conexión local y comprobar la sincronización real desde Ajustes o `main.py`.
4. Construir la ventana principal en PySide6 con detección automática de la fuente cuando el usuario comparta su propuesta. Refinar las visualizaciones de resultados y sustituir la consola temporal cuando la ventana cubra el flujo validado.
5. Revisar la calidad de la comparación local con más muestras y plataformas; la primera ejecución real utilizó cinco opiniones.

## Punto de reanudación en otra PC

La prueba visible de TikTok quedó en pausa porque la página seguía cargando en Chrome sin mostrar comentarios. El enlace corto de la prueba, `https://vt.tiktok.com/ZSsXUxvut/`, resolvió a un video, pero todavía no hay una recolección real verificada. No se guardó una recolección vacía. Después se añadieron los conectores de Facebook e Instagram, los resúmenes de los informes, la vista PySide6 de resultados y la comparación local con CardiffNLP. Threads se retiró por decisión previa del usuario y SoundCloud se retiró para evitar su requisito de pago. La API de X de pago se retiró, pero X permanece en el plan porque la actividad lo exige; sus enlaces se detectan y falta la recolección mediante navegador. Se conservan los valores históricos en el modelo de datos. Los conectores de Facebook e Instagram solo se han probado con respuestas simuladas; ahora se investigan alternativas de navegador sin tokens de API, con los resultados en `docs/InvestigacionScrapingSinClaves.md`. La última comparación real y sus cinco opiniones están guardadas en el historial local. Azure SQL sigue pendiente: el usuario aún no ha creado el servidor ni la base de datos.

El [boceto combinado](docs/mockups/panel-explorador.svg) se eligió para **la pantalla de resultados**, que ya se abre con `main.py --resultados`. La pantalla principal se diseñará cuando el usuario comparta su propuesta. Su flujo acordado es pegar la URL y detectar la plataforma automáticamente. Los bocetos previos también están disponibles en [docs/mockups](docs/mockups/). La recolección y el análisis todavía se ejecutan desde la consola temporal.

Para retomar con Codex, abre la carpeta del proyecto en la PC de destino e inicia un chat allí. Mensaje sugerido:

> Lee AGENTS.md, README.md, EstadoDesarrollo.md e InicioRapido.md. Revisa los archivos actuales y continúa desde el punto de reanudación. Primero trabajaremos la recolección, una red a la vez. La propuesta para la pantalla principal se compartirá aparte.
