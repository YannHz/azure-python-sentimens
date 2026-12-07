from datetime import datetime
from os import getenv
from pathlib import Path
from re import sub

import requests
from dotenv import load_dotenv

from domain.Modelos import Opinion


def obtener_token(nombre: str, error: type[RuntimeError]) -> str:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    token = getenv(nombre, "").strip()
    if not token:
        raise error(f"Configura {nombre} en .env para consultar esta fuente.")
    return token


def consultar_json(
    sesion: requests.Session, url: str, token: str, parametros: dict,
    error: type[RuntimeError], plataforma: str,
) -> dict:
    try:
        respuesta = sesion.get(
            url, params=parametros,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            timeout=20, allow_redirects=False,
        )
        if 300 <= respuesta.status_code < 400:
            raise error(f"{plataforma} redirigió la consulta de API; revisa el enlace o los permisos.")
        respuesta.raise_for_status()
        datos = respuesta.json()
    except requests.RequestException as causa:
        estado = getattr(getattr(causa, "response", None), "status_code", None)
        detalle = f" (HTTP {estado})" if estado else ""
        raise error(f"No se pudo consultar la API de {plataforma}{detalle}. Revisa el token y sus permisos.") from causa
    except ValueError as causa:
        raise error(f"La API de {plataforma} no devolvió JSON válido.") from causa
    if not isinstance(datos, dict) or "error" in datos or "errors" in datos:
        raise error(f"La API de {plataforma} rechazó la consulta. Revisa el token y sus permisos.")
    return datos


def paginas_meta(
    sesion: requests.Session, url: str, token: str, parametros: dict,
    error: type[RuntimeError], plataforma: str, max_paginas: int = 20,
):
    vistos = set()
    for _ in range(max_paginas):
        datos = consultar_json(sesion, url, token, parametros, error, plataforma)
        elementos = datos.get("data")
        if not isinstance(elementos, list):
            raise error(f"La API de {plataforma} devolvió una página inesperada.")
        yield elementos
        paginacion = datos.get("paging") or {}
        cursores = paginacion.get("cursors") or {}
        siguiente = cursores.get("after") if paginacion.get("next") else None
        if not siguiente or siguiente in vistos:
            break
        vistos.add(siguiente)
        parametros = {**parametros, "after": siguiente}


def crear_opinion(datos: dict, campo: str, fecha: str) -> Opinion | None:
    texto = datos.get(campo)
    if not isinstance(texto, str) or not texto.strip():
        return None
    valor_fecha = datos.get(fecha)
    try:
        fecha_publicacion = (
            datetime.fromisoformat(sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", valor_fecha.replace("Z", "+00:00")))
            if isinstance(valor_fecha, str) and valor_fecha else None
        )
    except ValueError:
        fecha_publicacion = None
    identificador = datos.get("id")
    return Opinion(
        texto.strip(), str(identificador) if identificador is not None else None,
        fecha_publicacion,
    )
