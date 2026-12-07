"""Perfiles persistentes que el usuario abre desde Ajustes."""

from pathlib import Path

from domain.Modelos import Plataforma
from collectors.Navegador import abrir_contexto_perfil


RUTA_PERFILES = Path(__file__).resolve().parents[1] / "data" / "browser"
SITIOS = {
    Plataforma.FACEBOOK: "https://www.facebook.com/",
    Plataforma.INSTAGRAM: "https://www.instagram.com/",
    Plataforma.X: "https://x.com/",
    Plataforma.TIKTOK: "https://www.tiktok.com/",
}


def ruta_perfil(plataforma: Plataforma) -> Path:
    if plataforma == Plataforma.TIKTOK:
        return RUTA_PERFILES / "tiktok_prototipo"
    if plataforma not in SITIOS:
        raise ValueError("Esta fuente no necesita iniciar sesión en el navegador.")
    return RUTA_PERFILES / plataforma.value.casefold()


def abrir_sesion_manual(plataforma: Plataforma) -> None:
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as motor:
        with abrir_contexto_perfil(motor, ruta_perfil(plataforma), visible=True) as contexto:
            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
            try:
                pagina.goto(SITIOS[plataforma], wait_until="domcontentloaded", timeout=30_000)
            except Error:
                pass
            try:
                while contexto.pages:
                    pagina.wait_for_timeout(1000)
            except Error:
                pass
