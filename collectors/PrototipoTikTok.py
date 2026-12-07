"""Prueba aislada de comentarios de TikTok; no usa SQLite, Azure ni la interfaz."""

from argparse import ArgumentParser
from collections.abc import Callable
from datetime import datetime, timezone
from json import dumps
from pathlib import Path
from random import uniform
from re import fullmatch
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlsplit

from collectors.Navegador import abrir_contexto_perfil


RUTA_PROYECTO = Path(__file__).resolve().parents[1]
RUTA_PERFIL = RUTA_PROYECTO / "data" / "browser" / "tiktok_prototipo"
RUTA_DEPURACION = RUTA_PROYECTO / "data" / "debug" / "tiktok_primera_respuesta.json"
DOMINIOS = {"tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}


class ErrorPrototipoTikTok(RuntimeError):
    pass


class VerificacionTikTok(ErrorPrototipoTikTok):
    pass


def mostrar_verificacion_compacta(contexto, pagina) -> bool:
    """Trae al frente una ventana pequeña para resolver el desafío manualmente."""
    try:
        pantalla = pagina.evaluate("""() => ({ancho: screen.availWidth, alto: screen.availHeight})""")
        try:
            from ctypes import windll
            pantalla = {"ancho": windll.user32.GetSystemMetrics(0),
                        "alto": windll.user32.GetSystemMetrics(1)}
        except (ImportError, AttributeError, OSError):
            pass
        ancho = min(960, pantalla["ancho"])
        alto = min(820, pantalla["alto"])
        sesion = contexto.new_cdp_session(pagina)
        ventana = sesion.send("Browser.getWindowForTarget")
        sesion.send("Browser.setWindowBounds", {
            "windowId": ventana["windowId"],
            "bounds": {
                "windowState": "normal",
                "left": max(0, (pantalla["ancho"] - ancho) // 2),
                "top": max(0, (pantalla["alto"] - alto) // 2),
                "width": ancho,
                "height": alto,
            },
        })
        pagina.bring_to_front()
        return True
    except Exception:
        # La verificación sigue disponible en la ventana normal si CDP no responde.
        try:
            pagina.bring_to_front()
        except Exception:
            pass
        return False


def ocultar_verificacion(contexto, pagina) -> None:
    """Minimiza Chrome cuando la persona terminó el desafío."""
    try:
        sesion = contexto.new_cdp_session(pagina)
        ventana = sesion.send("Browser.getWindowForTarget")
        sesion.send("Browser.setWindowBounds", {
            "windowId": ventana["windowId"], "bounds": {"windowState": "minimized"},
        })
    except Exception:
        pass


def silenciar_medios(contexto) -> None:
    contexto.add_init_script("""(() => {
        const silenciar = () => document.querySelectorAll('video,audio').forEach(n => { n.muted = true; });
        document.addEventListener('DOMContentLoaded', () => {
            silenciar();
            new MutationObserver(silenciar).observe(document.documentElement, {childList: true, subtree: true});
        });
    })();""")


def transformar_comentario(entrada: dict) -> dict | None:
    identificador = entrada.get("cid")
    texto = entrada.get("text")
    if identificador is None or not isinstance(texto, str) or not texto.strip():
        return None
    usuario = entrada.get("user") or {}
    if not isinstance(usuario, dict):
        usuario = {}
    fecha_original = entrada.get("create_time")
    fecha = None
    if isinstance(fecha_original, (int, float)) and fecha_original > 0:
        try:
            fecha = datetime.fromtimestamp(fecha_original, timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            pass
    return {
        "comment_id": str(identificador),
        "autor": str(usuario.get("nickname") or usuario.get("unique_id") or "Sin autor"),
        "texto": texto.strip(),
        "likes": entrada.get("digg_count") if isinstance(entrada.get("digg_count"), int) else 0,
        "fecha": fecha,
    }


def extraer_comentarios(entradas: list) -> list[dict]:
    """Lee solo las entradas principales de comment/list, sin sus respuestas."""
    return [comentario for entrada in entradas if isinstance(entrada, dict)
            if (comentario := transformar_comentario(entrada)) is not None]


def obtener_comentarios(
    url: str, limite: int = 200, *, interactivo: bool = True,
    progreso: Callable[[str, int], None] | None = None,
    visible: bool = True,
) -> list[dict]:
    partes = urlsplit(url.strip())
    if partes.scheme != "https" or partes.hostname not in DOMINIOS:
        raise ErrorPrototipoTikTok("Usa una URL HTTPS de un video de TikTok.")
    es_directo = fullmatch(r"/@[A-Za-z0-9_.]+/video/\d+/?", partes.path)
    es_corto = partes.hostname in {"vm.tiktok.com", "vt.tiktok.com"} or partes.path.startswith("/t/")
    if not (es_directo or es_corto):
        raise ErrorPrototipoTikTok("Usa el enlace de un video de TikTok.")
    if not 1 <= limite <= 200:
        raise ErrorPrototipoTikTok("El límite debe estar entre 1 y 200.")

    from playwright.sync_api import Error, TimeoutError, sync_playwright

    encontrados: dict[str, dict] = {}
    respuestas = 0
    rutas_comentarios: set[str] = set()
    RUTA_DEPURACION.parent.mkdir(parents=True, exist_ok=True)

    def avisar(mensaje: str) -> None:
        if progreso is not None:
            progreso(mensaje, min(len(encontrados), limite))
        elif interactivo:
            print(mensaje, flush=True)

    with sync_playwright() as motor:
        with abrir_contexto_perfil(motor, RUTA_PERFIL, visible=visible, silenciar=True) as contexto:
            silenciar_medios(contexto)
            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()

            def capturar_respuesta(respuesta):
                nonlocal respuestas
                ruta = urlsplit(respuesta.url)
                if ruta.hostname in DOMINIOS and "comment" in ruta.path:
                    rutas_comentarios.add(ruta.path)
                if ruta.hostname not in DOMINIOS or ruta.path.rstrip("/") != "/api/comment/list" or respuesta.status != 200:
                    return
                try:
                    datos = respuesta.json()
                except (Error, ValueError):
                    return
                if not isinstance(datos, dict):
                    return
                respuestas += 1
                if respuestas == 1:
                    RUTA_DEPURACION.write_text(dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
                anidados = datos.get("data")
                entradas = datos.get("comments") or (anidados.get("comments", []) if isinstance(anidados, dict) else [])
                if not isinstance(entradas, list):
                    return
                for comentario in extraer_comentarios(entradas):
                    encontrados.setdefault(comentario["comment_id"], comentario)
                avisar("Recibiendo comentarios de TikTok…")

            contexto.on("response", capturar_respuesta)
            avisar("Abriendo el video de TikTok…")
            for intento in range(2):
                try:
                    pagina.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    break
                except TimeoutError as error:
                    if intento:
                        raise ErrorPrototipoTikTok("TikTok no terminó de abrir el video tras dos intentos.") from error
                    avisar("La página tardó demasiado. Reintentando una vez…")
                except Error as error:
                    if not visible:
                        raise VerificacionTikTok("TikTok rechazó la carga oculta del video.") from error
                    raise ErrorPrototipoTikTok(
                        "TikTok rechazó la carga del video en Chrome. Espera un momento y vuelve a intentar."
                    ) from error

            pagina.wait_for_timeout(4000)
            avisar("Abriendo el panel de comentarios…")
            for selector in ('[data-e2e="comment-icon"]', 'button[aria-label*="comentario" i]', 'button[aria-label*="comment" i]'):
                boton = pagina.locator(selector).first
                if boton.count() and boton.is_visible():
                    try:
                        boton.click(timeout=3000)
                        break
                    except Error:
                        pass

            if interactivo and not encontrados:
                print("Si se solicita inicio de sesión o verificación, complétalo en Chrome.", flush=True)
                print("Abre el panel de comentarios y vuelve a esta terminal.", flush=True)
                try:
                    input("Pulsa Enter cuando los comentarios estén visibles: ")
                except EOFError:
                    print("Continuando sin confirmación interactiva.", flush=True)

            inicio = monotonic()
            sin_nuevos = 0
            selector_comentarios = '[data-e2e="comment-level-1"]'
            if interactivo:
                print(f"Comentarios visibles en DOM: {pagina.locator(selector_comentarios).count()}.", flush=True)
            tiempo_maximo = max(120, min(600, limite * 2))
            ventana_compacta = False
            while len(encontrados) < limite and sin_nuevos < 8 and monotonic() - inicio < tiempo_maximo:
                antes = len(encontrados)
                puzzle = pagina.get_by_text("Drag the slider to fit the puzzle").first
                if puzzle.is_visible():
                    if not visible:
                        raise VerificacionTikTok("TikTok solicitó una verificación en Chrome.")
                    if not ventana_compacta:
                        mostrar_verificacion_compacta(contexto, pagina)
                        ventana_compacta = True
                    avisar("Resuelve la verificación en la ventana de Chrome; la captura continuará automáticamente…")
                    espera = monotonic()
                    while puzzle.is_visible() and monotonic() - espera < 180:
                        pagina.wait_for_timeout(1000)
                    if puzzle.is_visible():
                        raise ErrorPrototipoTikTok("TikTok requiere completar la verificación en Chrome.")
                    ocultar_verificacion(contexto, pagina)
                    ventana_compacta = False
                try:
                    destino = pagina.evaluate("""() => {
                        const comentarios = [...document.querySelectorAll('[data-e2e="comment-level-1"]')];
                        const ultimo = comentarios.at(-1);
                        const candidatos = [];
                        for (let nodo = ultimo; nodo; nodo = nodo.parentElement) {
                            const estilo = getComputedStyle(nodo);
                            if (/(auto|scroll)/.test(estilo.overflowY)
                                && nodo.scrollHeight > nodo.clientHeight + 50) candidatos.push(nodo);
                        }
                        if (!candidatos.length) {
                            for (const nodo of document.querySelectorAll('*')) {
                                const estilo = getComputedStyle(nodo);
                                const rect = nodo.getBoundingClientRect();
                                if (/(auto|scroll)/.test(estilo.overflowY)
                                    && nodo.scrollHeight > nodo.clientHeight + 100
                                    && rect.width > 200 && rect.height > 200) candidatos.push(nodo);
                            }
                        }
                        const nodo = candidatos[0];
                        if (!nodo) return null;
                        const rect = nodo.getBoundingClientRect();
                        nodo.scrollBy(0, Math.max(500, nodo.clientHeight * 0.9));
                        return {x: rect.x + rect.width / 2, y: rect.y + rect.height * 0.75,
                            top: nodo.scrollTop, alto: nodo.scrollHeight};
                    }""")
                    if destino:
                        pagina.mouse.move(destino["x"], destino["y"])
                        pagina.mouse.wheel(0, 650)
                except Error:
                    pass
                pagina.wait_for_timeout(int(uniform(1500, 3000)))
                if len(encontrados) > antes:
                    avisar("Recibiendo comentarios de TikTok…")
                if not respuestas and monotonic() - inicio < 30:
                    sin_nuevos = 0
                else:
                    sin_nuevos = 0 if len(encontrados) > antes else sin_nuevos + 1

            if not respuestas:
                avisar("No se recibieron respuestas de comentarios. Revisa el acceso al video y el panel.")
                if rutas_comentarios:
                    print(f"Rutas de comentarios observadas: {', '.join(sorted(rutas_comentarios))}")
            elif len(encontrados) >= limite:
                avisar(f"Se alcanzó el límite solicitado de {limite} comentarios.")
            elif monotonic() - inicio >= tiempo_maximo:
                avisar("Se agotó el tiempo de recolección; TikTok puede tener más comentarios.")
            else:
                avisar("TikTok dejó de entregar comentarios; puede haber más en la publicación.")
            if interactivo:
                print(f"Respuestas capturadas: {respuestas}. Comentarios únicos: {len(encontrados)}.")
            return list(encontrados.values())[:limite]


def iniciar() -> int:
    argumentos = ArgumentParser(description="Prueba aislada de comentarios de TikTok.")
    argumentos.add_argument("url", help="URL HTTPS de un video público de TikTok")
    argumentos.add_argument("--limite", type=int, default=200)
    argumentos.add_argument("--probar-ventana", action="store_true",
                            help="Abre una ventana compacta temporal, sin recolectar comentarios")
    opciones = argumentos.parse_args()
    if opciones.probar_ventana:
        from playwright.sync_api import sync_playwright
        try:
            with TemporaryDirectory(prefix="prueba_tiktok_") as temporal:
                with sync_playwright() as motor:
                    with abrir_contexto_perfil(motor, Path(temporal), visible=True, silenciar=True) as contexto:
                        silenciar_medios(contexto)
                        pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
                        try:
                            pagina.goto(opciones.url, wait_until="domcontentloaded", timeout=30_000)
                        except Exception as error:
                            print(f"La página tardó en cargar: {error}", flush=True)
                        aplicada = mostrar_verificacion_compacta(contexto, pagina)
                        print("Ventana compacta aplicada." if aplicada else
                              "No se pudo ajustar la ventana; Chrome permanece visible.", flush=True)
                        print("Comprueba el tamaño y la posición. No se recolectan ni guardan comentarios.", flush=True)
                        try:
                            input("Cierra Chrome o pulsa Enter aquí para terminar: ")
                        except EOFError:
                            pass
        except Exception as error:
            print(f"No se pudo abrir la prueba de ventana: {error}", flush=True)
            return 1
        return 0
    try:
        comentarios = obtener_comentarios(opciones.url, opciones.limite)
    except (ErrorPrototipoTikTok, KeyboardInterrupt) as error:
        print(f"No se completó la prueba: {error}")
        return 1
    for comentario in comentarios:
        print(f"{comentario['autor']} | {comentario['likes']} | {comentario['texto']}")
    if comentarios:
        print(f"Primera respuesta JSON guardada en {RUTA_DEPURACION}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(iniciar())
