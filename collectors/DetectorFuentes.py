from re import fullmatch
from urllib.parse import urlsplit

from domain.Modelos import Fuente, Plataforma, TipoOpinion


DOMINIOS = {
    "youtube.com": Plataforma.YOUTUBE,
    "youtu.be": Plataforma.YOUTUBE,
    "facebook.com": Plataforma.FACEBOOK,
    "fb.watch": Plataforma.FACEBOOK,
    "x.com": Plataforma.X,
    "twitter.com": Plataforma.X,
    "tiktok.com": Plataforma.TIKTOK,
    "instagram.com": Plataforma.INSTAGRAM,
    "store.steampowered.com": Plataforma.STEAM,
}


class EnlaceInvalido(ValueError):
    pass


class PlataformaDesconocida(ValueError):
    pass


def detectar_fuente(enlace: str) -> Fuente:
    url = enlace.strip()
    if not url or any(
        caracter.isspace() or ord(caracter) < 32 or caracter == "\\"
        for caracter in url
    ):
        raise EnlaceInvalido("Introduce un enlace web válido.")

    try:
        partes = urlsplit(url)
        if not partes.scheme:
            partes = urlsplit(f"https://{url}")
        puerto = partes.port
        dominio = (partes.hostname or "").removesuffix(".")
    except ValueError as error:
        raise EnlaceInvalido("El enlace tiene un dominio o puerto inválido.") from error

    if (
        partes.scheme not in {"http", "https"}
        or partes.username is not None
        or puerto == 0
        or len(dominio) > 253
        or not fullmatch(
            r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
            r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
            dominio,
        )
    ):
        raise EnlaceInvalido("Introduce un enlace HTTP o HTTPS con un dominio válido.")

    for dominio_base, plataforma in DOMINIOS.items():
        if dominio == dominio_base or dominio.endswith(f".{dominio_base}"):
            tipo_opinion = (
                TipoOpinion.RESENA
                if plataforma == Plataforma.STEAM
                else TipoOpinion.COMENTARIO
            )
            return Fuente(partes.geturl(), plataforma, tipo_opinion)

    raise PlataformaDesconocida(f"La plataforma del dominio {dominio} no está admitida.")
