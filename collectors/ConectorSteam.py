from datetime import datetime, timezone
from json import dumps
from re import match
from urllib.parse import urlsplit

import requests

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion


URL_RESENAS = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
URL_FICHA = "https://store.steampowered.com/api/appdetails"
LIMITE_MAXIMO = 200


class ErrorRecoleccionSteam(RuntimeError):
    pass


def recolectar_resenas(fuente: Fuente, limite: int = 20) -> ResultadoRecoleccion:
    partes = urlsplit(fuente.url)
    juego = match(r"/app/([1-9][0-9]{0,9})(?:/|$)", partes.path)
    if (
        fuente.plataforma != Plataforma.STEAM
        or partes.hostname != "store.steampowered.com"
        or juego is None
        or int(juego[1]) > 2**32 - 1
    ):
        raise ErrorRecoleccionSteam("Usa un enlace de la ficha de un juego de Steam.")
    if not 1 <= limite <= LIMITE_MAXIMO:
        raise ErrorRecoleccionSteam(f"El límite debe estar entre 1 y {LIMITE_MAXIMO}.")

    identificador = juego[1]
    opiniones = {}
    cursores = set()
    cursor = "*"

    try:
        with requests.Session() as sesion:
            respuesta = sesion.get(
                URL_FICHA, params={"appids": identificador, "l": "spanish"}, timeout=15
            )
            respuesta.raise_for_status()
            ficha = respuesta.json()[identificador]
            if not ficha["success"]:
                raise ErrorRecoleccionSteam("Steam no encontró una ficha para ese juego.")
            datos_juego = ficha["data"]

            while cursor and cursor not in cursores and len(opiniones) < limite:
                cursores.add(cursor)
                parametros = {
                    "appid": int(identificador),
                    "languages": ["spanish"],
                    "filter": 1,
                    "purchase_type": 1,
                    "num_per_page": min(20, limite - len(opiniones)),
                    "cursor": cursor,
                }
                respuesta = sesion.get(
                    URL_RESENAS, params={"input_json": dumps(parametros)}, timeout=15
                )
                respuesta.raise_for_status()
                pagina = respuesta.json()["response"]
                resenas = pagina.get("reviews", [])
                if not resenas:
                    break
                for resena in resenas:
                    texto = resena["review"].strip()
                    identificador_resena = str(resena["recommendationid"])
                    if texto and identificador_resena not in opiniones:
                        opiniones[identificador_resena] = Opinion(
                            texto=texto,
                            identificador_externo=identificador_resena,
                            fecha_publicacion=datetime.fromtimestamp(
                                resena["timestamp_created"], tz=timezone.utc
                            ),
                            recomienda=resena.get("voted_up"),
                        )
                        if len(opiniones) == limite:
                            break
                cursor = pagina.get("cursor")

        return ResultadoRecoleccion(
            fuente=fuente,
            titulo=datos_juego["name"],
            autor=", ".join(datos_juego.get("developers") or []) or None,
            opiniones=tuple(opiniones.values()),
        )
    except requests.RequestException as error:
        raise ErrorRecoleccionSteam("No se pudo completar la consulta a Steam.") from error
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ErrorRecoleccionSteam("Steam devolvió datos en un formato inesperado.") from error
