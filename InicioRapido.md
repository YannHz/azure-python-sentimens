# Inicio rápido

## Requisitos

- Windows con Python 3.10 y [uv](https://docs.astral.sh/uv/getting-started/installation/).
- Conexión a Internet para instalar dependencias, descargar Chromium y usar los servicios de Azure.
- Cuentas iniciadas en el navegador de Facebook, Instagram o X si vas a consultar publicaciones visibles en esas sesiones.

## Instalación

Desde la raíz del proyecto en PowerShell o Warp:

```powershell
uv venv --python 3.10
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .env.example .env
```

Edita `.env` con los valores de tus recursos. El archivo contiene estos nombres:

```dotenv
AZURE_LANGUAGE_ENDPOINT=
AZURE_LANGUAGE_KEY=
AZURE_SQL_CONNECTIONSTRING=
```

`AZURE_LANGUAGE_ENDPOINT` y `AZURE_LANGUAGE_KEY` habilitan **Analizar con Azure**. `AZURE_SQL_CONNECTIONSTRING` permite conectar una base Azure SQL; la cadena incluye el servidor, la base, el usuario y la contraseña. Ningún valor real se guarda en Git.

## Abrir la aplicación

```powershell
.\.venv\Scripts\python.exe -B main.py
```

1. En **Ajustes**, define el límite de cada plataforma (1 a 200). Para Facebook, Instagram o X, abre su sesión y entra a tu cuenta manualmente.
2. En **Inicio**, pega una URL admitida y pulsa **Continuar**. Si aparece una verificación, complétala en Chrome.
3. La app abre **Resultados** al terminar. Allí puedes buscar comentarios, analizar con Azure, comparar el modelo local y exportar CSV, Excel o PDF.
4. Usa **Historial** para volver a abrir resultados guardados.

La app obtiene solo comentarios directos accesibles o reseñas. El contador de una plataforma puede incluir respuestas o contenido que no se cargó; una recolección vacía no se guarda.

## Azure SQL

Crea un servidor y una base Azure SQL en el [Portal de Azure](https://portal.azure.com/) y permite la IP de este equipo en las reglas de red. Guarda la cadena de conexión en `.env`. Comprueba la conexión:

```powershell
.\.venv\Scripts\python.exe -B main.py --probar-azure-sql
```

En **Ajustes**, puedes sincronizar el historial SQLite existente con Azure SQL y seleccionarlo como almacenamiento activo. La sincronización conserva los identificadores y puede repetirse sin duplicar registros. En una instalación nueva sin Azure SQL, la app usa SQLite en `data/historial.sqlite3`.

## Modelo local opcional

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-local.txt
```

La primera comparación descarga automáticamente el modelo [CardiffNLP multilingüe](https://huggingface.co/cardiffnlp/twitter-xlm-roberta-base-sentiment) desde Hugging Face. Los pesos son grandes y se conservan en la caché local; no están incluidos en Git. Para comparar, primero analiza una recolección con Azure y luego pulsa **Comparar modelo local**.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'Prueba*.py' -v
```

Los perfiles de navegador, `.env`, bases locales, exportaciones, cachés y modelos se crean en cada equipo y están excluidos de Git.
