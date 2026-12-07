# Analizador de sentimientos

Aplicación de escritorio en Python 3.10 y PySide6. Recibe la URL de una publicación o juego, recopila comentarios directos o reseñas accesibles y permite analizar sentimientos con Azure AI Language. Guarda recolecciones y análisis en Azure SQL o SQLite, compara opcionalmente con un modelo local y exporta CSV, Excel y PDF.

**Fuentes:** YouTube, TikTok, Steam, Facebook, Instagram y X. Facebook, Instagram y X usan sesiones de navegador, sin claves de sus API. La cantidad extraída depende de lo que cada plataforma cargue y permita consultar.

![Arquitectura de la aplicación](docs/figures/arquitectura-aplicacion.svg)

## Iniciar en Windows

1. Instala Python 3.10 y [uv](https://docs.astral.sh/uv/getting-started/installation/). Sitúate en la carpeta del proyecto.
2. Crea el entorno e instala las dependencias:

```powershell
uv venv --python 3.10
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

3. Copia `.env.example` como `.env` y completa las variables de los servicios de Azure que vayas a usar. No subas `.env` al repositorio.
4. Abre la aplicación:

```powershell
.\.venv\Scripts\python.exe -B main.py
```

En **Ajustes** puedes establecer el límite por plataforma y abrir las sesiones de Facebook, Instagram o X para iniciar sesión manualmente. Después, pega una URL en Inicio y pulsa **Continuar**. La app abre Resultados al terminar; el análisis de Azure se ejecuta solo al pulsar **Analizar con Azure**.

## Azure SQL y modelo local

- **Azure SQL:** configura `AZURE_SQL_CONNECTIONSTRING` en `.env`, permite la IP del equipo en el servidor y prueba la conexión con `main.py --probar-azure-sql`. Desde Ajustes puedes sincronizar el historial SQLite y seleccionar Azure SQL como base activa. Sin esa configuración, usa SQLite.
- **Azure AI Language:** configura `AZURE_LANGUAGE_ENDPOINT` y `AZURE_LANGUAGE_KEY` en `.env` para habilitar el análisis de sentimientos.
- **Modelo local opcional:** instala `requirements-local.txt` con `uv pip install --python .venv\Scripts\python.exe -r requirements-local.txt`. La primera comparación descarga el modelo `cardiffnlp/twitter-xlm-roberta-base-sentiment` desde Hugging Face; no se incluye en Git.

Los perfiles de navegador, el historial local, las exportaciones y las credenciales se crean en cada equipo y están excluidos de Git. La app no guarda recolecciones vacías cuando una fuente no muestra opiniones accesibles.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'Prueba*.py' -v
```

Para más detalles de instalación y uso, consulta [InicioRapido.md](InicioRapido.md).
