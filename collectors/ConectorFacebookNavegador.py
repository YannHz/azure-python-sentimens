from datetime import datetime
from json import JSONDecodeError, loads
from pathlib import Path
from re import fullmatch, search
from urllib.parse import urlsplit

from collectors.DetectorFuentes import EnlaceInvalido, PlataformaDesconocida, detectar_fuente
from domain.Modelos import Opinion, Plataforma, ResultadoRecoleccion


MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


class ErrorImportacionFacebook(ValueError):
    pass


def interpretar_fecha(fecha: str) -> datetime | None:
    texto = fecha.replace("\u202f", " ").replace("\xa0", " ").strip().lower()
    patron = (
        r"(?:\w+,\s*)?(\d{1,2}) de (\w+) de (\d{4}) a las "
        r"(\d{1,2}):(\d{2})\s*([ap])\.?m\.?(?:\s|$)"
    )
    coincidencia = fullmatch(patron, texto)
    if coincidencia is None:
        return None
    dia, mes, anio, hora, minuto, periodo = coincidencia.groups()
    numero_mes = MESES.get(mes)
    if numero_mes is None:
        return None
    hora_24 = int(hora) % 12 + (12 if periodo == "p" else 0)
    try:
        return datetime(
            int(anio), numero_mes, int(dia), hora_24, int(minuto),
            tzinfo=datetime.now().astimezone().tzinfo,
        )
    except ValueError:
        return None


def importar_comentarios(ruta: Path) -> ResultadoRecoleccion:
    try:
        if ruta.stat().st_size > 5_000_000:
            raise ErrorImportacionFacebook("El archivo JSON supera el límite de 5 MB.")
        datos = loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, JSONDecodeError) as error:
        raise ErrorImportacionFacebook(f"No se pudo leer el JSON de Facebook: {error}") from error

    if not isinstance(datos, dict) or not isinstance(datos.get("url"), str):
        raise ErrorImportacionFacebook("El JSON no contiene una URL de publicación válida.")
    try:
        fuente = detectar_fuente(datos["url"])
    except (EnlaceInvalido, PlataformaDesconocida) as error:
        raise ErrorImportacionFacebook("La URL del JSON no pertenece a Facebook.") from error
    if fuente.plataforma != Plataforma.FACEBOOK:
        raise ErrorImportacionFacebook("La URL del JSON no pertenece a Facebook.")

    entradas = datos.get("comentarios")
    if not isinstance(entradas, list) or not entradas:
        raise ErrorImportacionFacebook("El JSON no contiene comentarios; no se guardará una recolección vacía.")
    if len(entradas) > 200:
        raise ErrorImportacionFacebook("El JSON contiene más de 200 comentarios.")

    opiniones = []
    identificadores = set()
    for numero, entrada in enumerate(entradas, start=1):
        if not isinstance(entrada, dict):
            raise ErrorImportacionFacebook(f"El comentario {numero} no tiene una estructura válida.")
        texto = entrada.get("texto")
        autor = entrada.get("autor")
        identificador = entrada.get("comment_id")
        if not isinstance(texto, str) or not texto.strip() or not isinstance(autor, str) or not autor.strip():
            raise ErrorImportacionFacebook(f"El comentario {numero} no tiene autor o texto.")
        if identificador is not None and (
            not isinstance(identificador, str) or not fullmatch(r"\d+", identificador)
        ):
            raise ErrorImportacionFacebook(f"El comentario {numero} tiene un ID inválido.")
        if identificador and identificador in identificadores:
            continue
        if identificador:
            identificadores.add(identificador)
        fecha = entrada.get("fecha")
        if fecha is not None and not isinstance(fecha, str):
            raise ErrorImportacionFacebook(f"El comentario {numero} tiene una fecha inválida.")
        opiniones.append(Opinion(texto.strip(), identificador, interpretar_fecha(fecha) if fecha else None))

    if not opiniones:
        raise ErrorImportacionFacebook("No se encontraron comentarios válidos.")
    partes = urlsplit(fuente.url)
    publicacion = search(r"/(?:permalink|posts)/(\d+)", partes.path)
    titulo = "Publicación de Facebook"
    if publicacion:
        titulo += f" {publicacion.group(1)}"
    return ResultadoRecoleccion(fuente, titulo, None, tuple(opiniones))
