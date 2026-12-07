from datetime import datetime
from json import JSONDecodeError, loads
from pathlib import Path
from re import fullmatch, search
from urllib.parse import urlsplit

from collectors.DetectorFuentes import EnlaceInvalido, PlataformaDesconocida, detectar_fuente
from domain.Modelos import Opinion, Plataforma, ResultadoRecoleccion


class ErrorImportacionX(ValueError):
    pass


def importar_respuestas(ruta: Path) -> ResultadoRecoleccion:
    try:
        if ruta.stat().st_size > 5_000_000:
            raise ErrorImportacionX("El archivo JSON supera el límite de 5 MB.")
        datos = loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, JSONDecodeError) as error:
        raise ErrorImportacionX(f"No se pudo leer el JSON de X: {error}") from error

    if not isinstance(datos, dict) or not isinstance(datos.get("url"), str):
        raise ErrorImportacionX("El JSON no contiene una URL válida.")
    try:
        fuente = detectar_fuente(datos["url"])
    except (EnlaceInvalido, PlataformaDesconocida) as error:
        raise ErrorImportacionX("La URL del JSON no pertenece a X.") from error
    publicacion = search(r"^/[^/]+/status/(\d+)", urlsplit(fuente.url).path)
    if fuente.plataforma != Plataforma.X or publicacion is None:
        raise ErrorImportacionX("La URL del JSON no identifica una publicación de X.")

    entradas = datos.get("comentarios")
    if not isinstance(entradas, list) or not entradas:
        raise ErrorImportacionX("El JSON no contiene respuestas; no se guardará una recolección vacía.")
    if len(entradas) > 200:
        raise ErrorImportacionX("El JSON contiene más de 200 respuestas.")

    opiniones = []
    identificadores = set()
    for numero, entrada in enumerate(entradas, start=1):
        if not isinstance(entrada, dict):
            raise ErrorImportacionX(f"La respuesta {numero} no tiene una estructura válida.")
        texto = entrada.get("texto")
        autor = entrada.get("autor")
        identificador = entrada.get("comment_id")
        fecha = entrada.get("fecha")
        if not isinstance(texto, str) or not texto.strip() or not isinstance(autor, str) or not autor.strip():
            raise ErrorImportacionX(f"La respuesta {numero} no tiene autor o texto.")
        if not isinstance(identificador, str) or not fullmatch(r"\d+", identificador):
            raise ErrorImportacionX(f"La respuesta {numero} no tiene un ID válido.")
        if identificador == publicacion.group(1):
            raise ErrorImportacionX("El JSON incluye la publicación original como respuesta.")
        fecha_publicacion = None
        if fecha is not None:
            if not isinstance(fecha, str):
                raise ErrorImportacionX(f"La respuesta {numero} tiene una fecha inválida.")
            try:
                fecha_publicacion = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
            except ValueError as error:
                raise ErrorImportacionX(f"La respuesta {numero} tiene una fecha inválida.") from error
            if fecha_publicacion.tzinfo is None:
                raise ErrorImportacionX(f"La respuesta {numero} no indica la zona horaria.")
        if identificador in identificadores:
            continue
        identificadores.add(identificador)
        opiniones.append(Opinion(texto.strip(), identificador, fecha_publicacion))

    return ResultadoRecoleccion(
        fuente, f"Publicación de X {publicacion.group(1)}", None, tuple(opiniones)
    )
