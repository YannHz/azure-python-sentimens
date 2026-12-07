# Investigación de comentarios sin claves de API

Pruebas locales del 4 y 5 de diciembre de 2026. TikTok queda para el final por decisión del usuario. No se guardó ninguna recolección durante estas pruebas: los conteos de elementos de una página no demuestran que sean comentarios.

| Red | Herramienta | Resultado de la prueba | Estado |
|---|---|---|---|
| YouTube | [`youtube-comment-downloader`](https://github.com/egbertbouman/youtube-comment-downloader) | Devolvió cinco comentarios reales del video público `jNQXAC9IVRw`, con ID, texto, autor y fecha procesada. No pidió clave ni inicio de sesión. | Alternativa verificada al conector Playwright que ya funciona. Aún no está integrada. |
| Facebook | [`facebook-scraper`](https://github.com/kevinzg/facebook-scraper) y extensión local | La librería no obtuvo comentarios del grupo; un Chrome nuevo de Playwright quedó en una verificación de Meta. En el navegador habitual, la extensión local extrajo 70 comentarios reales, todos con ID y fecha, y `main.py` los guardó en SQLite como recolección #8. El contador visible del post indica 170, pero puede incluir respuestas o variar con el filtro. | Recolección real sin token verificada en navegador habitual para este post público. Falta comprobar otras publicaciones y respuestas anidadas. |
| Instagram | [`Instaloader`](https://instaloader.github.io/) y extensión local | Instaloader exigió iniciar sesión para leer comentarios. La extensión local obtuvo 12 comentarios reales visibles de un reel con ID, autor, texto y fecha UTC; `main.py` los importó como recolección #9 y `--ver 9` los reabrió. | Recolección real sin token verificada para este reel; falta carga por desplazamiento y prueba de otras publicaciones. |
| X | [`twscrape`](https://github.com/vladkens/twscrape) y extensión local | `twscrape` requiere cuentas configuradas y Playwright falló en la sesión pública. Desde el navegador habitual, la extensión extrajo seis respuestas reales con ID, autor y texto; `main.py` las importó como recolección #10 y `--ver 10` las reabrió. La vista no mostró fechas exactas. | Recolección real sin API de pago verificada para una publicación; falta desplazamiento y prueba de otros posts. |

## Siguiente prueba

El primer diagnóstico de `browser_extension/facebook/` devolvió diez elementos con `role="article"` y etiquetas «Comentario de …», incluyendo el comentario visible de Color Bot, su texto y fecha. La extracción posterior obtuvo 70 comentarios con ID y fecha; el importador los reabrió desde el historial. Usa `activeTab` y `scripting` al pulsar el botón, sin leer cookies ni enviar datos por red. Para Instagram y X, probar primero el acceso con una sesión propia en el navegador. Comprobar en pantalla que las respuestas pertenecen a la publicación antes de convertirlas a `Opinion`. Registrar ID y fecha cuando estén disponibles. Si la página exige acceso o no muestra comentarios, devolver ese estado y evitar una recolección vacía.

El inicio de sesión en el navegador no requiere crear una aplicación ni obtener tokens de API. Sí requiere una cuenta con acceso a la publicación. No se deben guardar contraseñas en código ni compartirlas por chat. Las sesiones locales deben quedar en `data/`, que está excluido por `.gitignore`.

Las librerías se instalaron solo para las pruebas y se retiraron del entorno; las dependencias y comandos de producción siguen siendo los de `InicioRapido.md`.
