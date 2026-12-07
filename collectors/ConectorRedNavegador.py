"""Lectura de publicaciones visibles en sesiones propias de Facebook, Instagram y X."""

from datetime import datetime
from time import monotonic
from urllib.parse import urlsplit

from collectors.Navegador import abrir_contexto_perfil
from collectors.SesionesNavegador import ruta_perfil
from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion


class ErrorRedNavegador(RuntimeError):
    pass


EXTRACTORES = {
    Plataforma.FACEBOOK: r"""() => {
        const dialogos = [...document.querySelectorAll('[role="dialog"]')]
          .filter(n => n.getBoundingClientRect().width > 0);
        const raiz = dialogos.at(-1) || document.body;
        return [...raiz.querySelectorAll('[role="article"][aria-label]')]
          .filter(n => /^(Comentario de |Comment by )/i.test(n.getAttribute('aria-label') || ''))
          .filter(n => !n.parentElement?.closest('[role="article"][aria-label]'))
          .map(n => {
            const lineas = (n.innerText || '').split('\n').map(x => x.trim()).filter(Boolean);
            const autor = lineas[0] || '';
            const hora = lineas.findIndex(x => /^\d+\s*(min|h|d|día|días|sem|mes|meses|año|años|s|m|w|y)$/i.test(x));
            const fecha = lineas.findIndex(x => /\b(?:de|at|las)\b.*\b\d{1,2}:\d{2}\b/i.test(x));
            const responder = lineas.findIndex(x => /^(Responder|Reply)$/i.test(x));
            const texto = lineas.slice(hora >= 0 ? hora + 1 : fecha >= 0 ? fecha + 1 : 1,
              responder >= 0 ? responder : lineas.length)
              .filter(x => !/^(Seguir|Follow)$/i.test(x)).join('\n').trim();
            const enlace = [...n.querySelectorAll('a[href]')].map(a => a.href)
              .find(x => /[?&]comment_id=\d+/.test(x));
            return {id: enlace?.match(/[?&]comment_id=(\d+)/)?.[1] || null,
              autor, texto, fecha: null};
          }).filter(x => x.autor && x.texto);
    }""",
    Plataforma.INSTAGRAM: r"""() => {
        const dialogos = [...document.querySelectorAll('[role="dialog"]')]
          .filter(n => n.getBoundingClientRect().width > 0);
        const raiz = dialogos.at(-1) || document.querySelector('main') || document.body;
        const comentarios = [];
        for (const tiempo of raiz.querySelectorAll('time[datetime]')) {
            const ruta = tiempo.closest('a[href]')?.getAttribute('href') || '';
            const id = ruta.match(/\/c\/(\d+)\/?/)?.[1];
            if (!id) continue;
            let contenedor = tiempo;
            for (let i = 0; i < 4 && contenedor.parentElement; i++) contenedor = contenedor.parentElement;
            const lineas = (contenedor.innerText || '').split('\n').map(x => x.trim()).filter(Boolean);
            const indice = lineas.findIndex(x => x.includes((tiempo.innerText || '').trim()));
            const autor = lineas[0] || '';
            const texto = lineas.slice(indice + 1).join('\n').trim();
            if (autor && texto && indice >= 0) comentarios.push({id, autor, texto,
              fecha: tiempo.getAttribute('datetime')});
        }
        return comentarios;
    }""",
    Plataforma.X: r"""() => {
        const origen = location.pathname.match(/\/status\/(\d+)/)?.[1];
        const autor_origen = location.pathname.split('/')[1]?.toLowerCase();
        if (!origen) return [];
        const raiz = document.querySelector('main') || document.body;
        const comentarios = [];
        for (const articulo of raiz.querySelectorAll('article')) {
            const enlace = [...articulo.querySelectorAll('a[href]')]
              .map(a => a.getAttribute('href') || '')
              .find(x => /^\/[^/]+\/status\/\d+(?:\/|$)/.test(x));
            const id = enlace?.match(/\/status\/(\d+)/)?.[1];
            if (!id || id === origen) continue;
            const lineas = (articulo.innerText || '').split('\n').map(x => x.trim()).filter(Boolean);
            const destino = lineas.find(x => /^(Replying to|Respondiendo a)\s+@/i.test(x));
            const usuario_destino = destino?.match(/@([A-Za-z0-9_]+)/)?.[1]?.toLowerCase();
            if (!usuario_destino || usuario_destino !== autor_origen) continue;
            const indice = lineas.findIndex(x => /^@[A-Za-z0-9_]+$/.test(x));
            if (indice < 0) continue;
            let inicio = indice + 1;
            if (/^\d+\s*(s|m|h|d|sem|w)$/i.test(lineas[inicio] || '')) inicio++;
            if (destino && lineas[inicio] === destino) inicio++;
            const contenido = lineas.slice(inicio);
            while (contenido.length && /^\d+(?:[.,]\d+)*$/.test(contenido.at(-1))) contenido.pop();
            const texto = contenido.join('\n').trim();
            const fecha = articulo.querySelector('time[datetime]')?.getAttribute('datetime') || null;
            if (texto) comentarios.push({id, autor: lineas[indice], texto, fecha});
        }
        return comentarios;
    }""",
}


def recolectar_comentarios(fuente: Fuente, limite: int = 200, *, progreso=None) -> ResultadoRecoleccion:
    if fuente.plataforma not in EXTRACTORES:
        raise ErrorRedNavegador("Esta fuente no admite recolección mediante el navegador.")
    if not 1 <= limite <= 200:
        raise ErrorRedNavegador("El límite debe estar entre 1 y 200.")
    try:
        return _recolectar(fuente, limite, progreso, visible=False)
    except ErrorRedNavegador as error:
        if "sesión o verificación" not in str(error):
            raise
        if progreso:
            progreso("Abre la verificación en Chrome; la captura continuará al resolverla…", 0)
        return _recolectar(fuente, limite, progreso, visible=True)


def _recolectar(fuente: Fuente, limite: int, progreso, *, visible: bool) -> ResultadoRecoleccion:
    from playwright.sync_api import Error, TimeoutError, sync_playwright

    encontrados: dict[str, dict] = {}
    try:
        with sync_playwright() as motor:
            with abrir_contexto_perfil(motor, ruta_perfil(fuente.plataforma), visible=visible) as contexto:
                pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
                if progreso:
                    progreso(f"Abriendo {fuente.plataforma.value}…", 0)
                try:
                    pagina.goto(fuente.url, wait_until="domcontentloaded", timeout=30_000)
                except TimeoutError:
                    pagina.goto(fuente.url, wait_until="domcontentloaded", timeout=30_000)
                pagina.wait_for_timeout(3500)
                if fuente.plataforma == Plataforma.INSTAGRAM and not pagina.locator("time[datetime]").count():
                    boton_comentarios = pagina.locator('svg[aria-label="Comment"], svg[aria-label="Comentar"]').first
                    if boton_comentarios.count():
                        boton_comentarios.click(timeout=5000)
                        pagina.wait_for_timeout(2500)
                if fuente.plataforma == Plataforma.FACEBOOK:
                    try:
                        opciones = pagina.get_by_text("Más relevantes", exact=True)
                        if opciones.count():
                            opciones.first.click(timeout=3000)
                            pagina.get_by_text("Todos los comentarios", exact=True).click(timeout=3000)
                            pagina.wait_for_timeout(1200)
                    except Error:
                        pass
                if visible and progreso:
                    progreso("Si aparece inicio de sesión o verificación, complétalo en Chrome…", 0)
                inicio = monotonic()
                sin_nuevos = 0
                desplazamiento_anterior = None
                while len(encontrados) < limite and sin_nuevos < 6 and monotonic() - inicio < 180:
                    datos = pagina.evaluate(EXTRACTORES[fuente.plataforma])
                    antes = len(encontrados)
                    for dato in datos:
                        clave = str(dato.get("id") or f"{dato.get('autor')}\0{dato.get('texto')}")
                        encontrados.setdefault(clave, dato)
                    if progreso:
                        progreso(f"Leyendo {fuente.plataforma.value}…", min(len(encontrados), limite))
                    if len(encontrados) >= limite:
                        break
                    desplazamiento = pagina.evaluate("""(plataforma) => {
                        if (plataforma === 'Facebook') {
                            const contenedores = [...document.querySelectorAll('*')].filter(e =>
                                e.clientHeight > 250 && e.scrollHeight > e.clientHeight + 80
                                && /(auto|scroll)/.test(getComputedStyle(e).overflowY)
                                && e.querySelector('[role="article"][aria-label^="Comentario de"], [role="article"][aria-label^="Comment by"]'));
                            const lista = contenedores.at(-1);
                            if (lista) {
                                lista.scrollBy(0, Math.max(500, lista.clientHeight * .8));
                                return {top: lista.scrollTop, alto: lista.scrollHeight};
                            }
                        }
                        const selector = plataforma === 'Facebook'
                          ? '[role="article"][aria-label^="Comentario de"], [role="article"][aria-label^="Comment by"]'
                          : plataforma === 'Instagram' ? 'time[datetime]' : 'article';
                        const candidatos = [...document.querySelectorAll(selector)];
                        const ultimo = (plataforma === 'Facebook'
                          ? candidatos.filter(e => !e.parentElement?.closest('[role="article"][aria-label]'))
                          : candidatos).at(-1);
                        let n = ultimo;
                        while (n && n !== document.body) {
                            const estilo = getComputedStyle(n);
                            if (/(auto|scroll)/.test(estilo.overflowY) && n.scrollHeight > n.clientHeight + 20) break;
                            n = n.parentElement;
                        }
                        if (n && n !== document.body) {
                            n.scrollBy(0, Math.max(350, n.clientHeight * .8));
                            return {top: n.scrollTop, alto: n.scrollHeight};
                        }
                        else if (ultimo) ultimo.scrollIntoView({block: 'end'});
                        else window.scrollBy(0, 900);
                        return {top: window.scrollY, alto: document.body.scrollHeight};
                    }""", fuente.plataforma.value)
                    pagina.wait_for_timeout(1800)
                    if len(encontrados) > antes or (desplazamiento and desplazamiento != desplazamiento_anterior):
                        sin_nuevos = 0
                    elif not encontrados and visible and monotonic() - inicio < 90:
                        sin_nuevos = 0
                    else:
                        sin_nuevos += 1
                    desplazamiento_anterior = desplazamiento

                if not encontrados:
                    if not visible:
                        raise ErrorRedNavegador("La página requiere sesión o verificación para mostrar comentarios.")
                    raise ErrorRedNavegador(
                        f"{fuente.plataforma.value} no mostró comentarios directos accesibles en esta sesión."
                    )
                opiniones = []
                for dato in list(encontrados.values())[:limite]:
                    fecha = dato.get("fecha")
                    try:
                        fecha_publicacion = datetime.fromisoformat(fecha.replace("Z", "+00:00")) if fecha else None
                    except ValueError:
                        fecha_publicacion = None
                    opiniones.append(Opinion(dato["texto"], str(dato["id"]) if dato.get("id") else None,
                                            fecha_publicacion))
                identificador = urlsplit(fuente.url).path.strip("/").split("/")[-1]
                return ResultadoRecoleccion(
                    fuente, f"Publicación de {fuente.plataforma.value} {identificador}", None, tuple(opiniones),
                )
    except Error as error:
        if not visible:
            raise ErrorRedNavegador("La página requiere sesión o verificación para mostrar comentarios.") from error
        raise ErrorRedNavegador(f"No se pudo completar la lectura de {fuente.plataforma.value} en Chrome.") from error
