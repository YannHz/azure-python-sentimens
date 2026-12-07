from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from re import fullmatch
from urllib.parse import urlsplit

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion
from collectors.Navegador import abrir_contexto_visible, abrir_navegador


DOMINIOS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}
SELECTOR_COMENTARIOS = '[data-e2e="comment-level-1"]'


class ErrorRecoleccionTikTok(RuntimeError):
    pass


def es_video_directo(url: str) -> bool:
    partes = urlsplit(url)
    return partes.hostname in DOMINIOS and bool(
        fullmatch(r"/@[A-Za-z0-9_.]+/video/[0-9]+/?", partes.path)
    )


def recolectar_comentarios(
    fuente: Fuente,
    limite: int = 20,
    *,
    esperar_usuario: Callable[[], None] | None = None,
) -> ResultadoRecoleccion:
    partes = urlsplit(fuente.url)
    es_corto = (
        partes.hostname in {"vm.tiktok.com", "vt.tiktok.com"}
        or partes.hostname in DOMINIOS and partes.path.startswith("/t/")
    )
    if fuente.plataforma != Plataforma.TIKTOK or not (es_corto or es_video_directo(fuente.url)):
        raise ErrorRecoleccionTikTok("Usa el enlace de un video de TikTok.")
    if not 1 <= limite <= 100:
        raise ErrorRecoleccionTikTok("El límite debe estar entre 1 y 100.")

    try:
        from playwright.sync_api import Error, TimeoutError, sync_playwright
    except ImportError as error:
        raise ErrorRecoleccionTikTok("Instala Playwright y Chromium o Chrome para leer TikTok.") from error

    try:
        with sync_playwright() as motor, ExitStack() as recursos:
            if esperar_usuario is None:
                navegador = recursos.enter_context(abrir_navegador(motor))
                pagina = navegador.new_page(locale="en-US")
            else:
                ruta_perfil = Path(__file__).resolve().parents[1] / "data" / "browser" / "tiktok"
                contexto = recursos.enter_context(abrir_contexto_visible(motor, ruta_perfil))
                pagina = contexto.pages[0] if contexto.pages else contexto.new_page()

            def filtrar_navegacion(ruta):
                peticion = ruta.request
                if peticion.is_navigation_request() and peticion.frame == pagina.main_frame:
                    destino = urlsplit(peticion.url)
                    if destino.scheme != "https" or destino.hostname not in DOMINIOS:
                        ruta.abort()
                        return
                ruta.continue_()

            pagina.route("**/*", filtrar_navegacion)
            respuesta = pagina.goto(
                partes._replace(scheme="https").geturl(),
                wait_until="domcontentloaded", timeout=25_000,
            )
            if respuesta is None or not respuesta.ok or not es_video_directo(pagina.url):
                raise ErrorRecoleccionTikTok("TikTok no abrió una página pública de video.")

            if esperar_usuario is not None:
                esperar_usuario()
                if not es_video_directo(pagina.url):
                    raise ErrorRecoleccionTikTok("Vuelve al video original antes de iniciar la lectura.")

            comentarios = pagina.locator(SELECTOR_COMENTARIOS)
            try:
                comentarios.first.wait_for(state="visible", timeout=9_000)
            except TimeoutError as error:
                raise ErrorRecoleccionTikTok(
                    "TikTok no mostró comentarios legibles en esta sesión."
                    if esperar_usuario is not None
                    else "La sesión pública de TikTok no mostró comentarios. Prueba con --tiktok-visible."
                ) from error

            opiniones = {}
            for _ in range(20):
                textos = comentarios.evaluate_all(
                    "elementos => elementos.map(elemento => elemento.innerText.trim()).filter(Boolean)"
                )
                for texto in textos:
                    opiniones.setdefault(texto, Opinion(texto))
                    if len(opiniones) == limite:
                        break
                if len(opiniones) == limite:
                    break

                cantidad = comentarios.count()
                comentarios.last.evaluate("""elemento => {
                    elemento.scrollIntoView({block: 'end'});
                    for (let contenedor = elemento.parentElement; contenedor; contenedor = contenedor.parentElement) {
                        const estilo = getComputedStyle(contenedor);
                        if (['auto', 'scroll'].includes(estilo.overflowY)
                            && contenedor.scrollHeight > contenedor.clientHeight) {
                            contenedor.scrollBy(0, contenedor.clientHeight);
                            return;
                        }
                    }
                    window.scrollBy(0, window.innerHeight);
                }""", timeout=3_000)
                try:
                    pagina.wait_for_function(
                        """([selector, cantidad, anterior]) => {
                            const nodos = document.querySelectorAll(selector);
                            return nodos.length > cantidad
                                || (nodos.length && nodos[nodos.length - 1].innerText.trim() !== anterior);
                        }""",
                        arg=[SELECTOR_COMENTARIOS, cantidad, textos[-1] if textos else ""],
                        timeout=3_500,
                    )
                except TimeoutError:
                    break

            if not opiniones:
                raise ErrorRecoleccionTikTok("TikTok no mostró comentarios con texto.")

            titulo = pagina.locator('meta[property="og:title"]').first
            autor = urlsplit(pagina.url).path.split("/")[1]
            return ResultadoRecoleccion(
                fuente,
                (titulo.get_attribute("content") if titulo.count() else None) or pagina.title(),
                autor,
                tuple(opiniones.values()),
            )
    except Error as error:
        raise ErrorRecoleccionTikTok("No se pudo completar la lectura de TikTok con el navegador.") from error
