from datetime import datetime
from json import JSONDecodeError, loads
from pathlib import Path
from re import fullmatch, search
from urllib.parse import urlsplit

from collectors.DetectorFuentes import EnlaceInvalido, PlataformaDesconocida, detectar_fuente
from domain.Modelos import Opinion, Plataforma, ResultadoRecoleccion


class ErrorImportacionInstagram(ValueError):
    pass


def importar_comentarios(ruta: Path) -> ResultadoRecoleccion:
    try:
        if ruta.stat().st_size > 5_000_000:
            raise ErrorImportacionInstagram("El archivo JSON supera el límite de 5 MB.")
        datos = loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, JSONDecodeError) as error:
        raise ErrorImportacionInstagram(f"No se pudo leer el JSON de Instagram: {error}") from error

    if not isinstance(datos, dict) or not isinstance(datos.get("url"), str):
        raise ErrorImportacionInstagram("El JSON no contiene una URL de publicación válida.")
    try:
        fuente = detectar_fuente(datos["url"])
    except (EnlaceInvalido, PlataformaDesconocida) as error:
        raise ErrorImportacionInstagram("La URL del JSON no pertenece a Instagram.") from error
    partes = urlsplit(fuente.url)
    publicacion = search(r"^/(?:p|reel|reels)/([A-Za-z0-9_-]+)/?", partes.path)
    if fuente.plataforma != Plataforma.INSTAGRAM or publicacion is None:
        raise ErrorImportacionInstagram("La URL del JSON no identifica una publicación de Instagram.")

    entradas = datos.get("comentarios")
    if not isinstance(entradas, list) or not entradas:
        raise ErrorImportacionInstagram("El JSON no contiene comentarios; no se guardará una recolección vacía.")
    if len(entradas) > 200:
        raise ErrorImportacionInstagram("El JSON contiene más de 200 comentarios.")

    opiniones = []
    identificadores = set()
    for numero, entrada in enumerate(entradas, start=1):
        if not isinstance(entrada, dict):
            raise ErrorImportacionInstagram(f"El comentario {numero} no tiene una estructura válida.")
        texto = entrada.get("texto")
        autor = entrada.get("autor")
        identificador = entrada.get("comment_id")
        fecha = entrada.get("fecha")
        if not isinstance(texto, str) or not texto.strip() or not isinstance(autor, str) or not autor.strip():
            raise ErrorImportacionInstagram(f"El comentario {numero} no tiene autor o texto.")
        if not isinstance(identificador, str) or not fullmatch(r"\d+", identificador):
            raise ErrorImportacionInstagram(f"El comentario {numero} no tiene un ID válido.")
        if not isinstance(fecha, str):
            raise ErrorImportacionInstagram(f"El comentario {numero} no tiene una fecha válida.")
        try:
            fecha_publicacion = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
        except ValueError as error:
            raise ErrorImportacionInstagram(f"El comentario {numero} tiene una fecha inválida.") from error
        if fecha_publicacion.tzinfo is None:
            raise ErrorImportacionInstagram(f"El comentario {numero} no indica la zona horaria.")
        if identificador in identificadores:
            continue
        identificadores.add(identificador)
        opiniones.append(Opinion(texto.strip(), identificador, fecha_publicacion))

    return ResultadoRecoleccion(
        fuente, f"Publicación de Instagram {publicacion.group(1)}", None, tuple(opiniones)
    )
