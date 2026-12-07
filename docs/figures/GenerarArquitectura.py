"""Genera la figura vectorial de arquitectura usada en el informe."""

from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from tempfile import gettempdir
import xml.etree.ElementTree as ET


RAIZ = Path(__file__).resolve().parents[2]
DESTINO = Path(__file__).with_name("arquitectura-aplicacion.svg")
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)


def elemento(nombre, **atributos):
    return ET.Element(f"{{{NS}}}{nombre}", {k.replace("_", "-"): str(v) for k, v in atributos.items()})


def texto(padre, x, y, contenido, tam=20, color="#183153", peso="normal", **atributos):
    nodo = ET.SubElement(padre, f"{{{NS}}}text", {
        "x": str(x), "y": str(y), "fill": color,
        "font-size": str(tam), "font-weight": peso,
        "font-family": "Segoe UI, Arial, sans-serif", **atributos,
    })
    nodo.text = contenido


def icono(padre, fuente, x, y, tam):
    nodo = ET.fromstring(fuente)
    nodo.set("x", str(x))
    nodo.set("y", str(y))
    nodo.set("width", str(tam))
    nodo.set("height", str(tam))
    padre.append(nodo)


def tarjeta(padre, x, y, ancho, alto, numero, titulo, subtitulo):
    ET.SubElement(padre, f"{{{NS}}}rect", {
        "x": str(x), "y": str(y), "width": str(ancho), "height": str(alto),
        "rx": "20", "fill": "#FFFFFF", "stroke": "#D7E2EF", "stroke-width": "2",
    })
    texto(padre, x + 24, y + 35, numero, 15, "#1763C6", "bold")
    texto(padre, x + 24, y + 70, titulo, 25, "#102B50", "bold")
    texto(padre, x + 24, y + 100, subtitulo, 17, "#52677E")


def flecha(padre, x1, y1, x2, y2):
    ET.SubElement(padre, f"{{{NS}}}path", {
        "d": f"M{x1} {y1} L{x2} {y2}", "stroke": "#2D70C6",
        "stroke-width": "3", "fill": "none", "marker-end": "url(#punta)",
    })


def generar():
    iconos = {}
    for nombre in ("python", "qt", "sqlite", "huggingface"):
        url = f"https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/{nombre}.svg"
        iconos[nombre] = urlopen(url, timeout=15).read().decode("utf-8")
    for nombre in ("youtube", "tiktok", "steam", "facebook", "instagram", "x"):
        iconos[nombre] = (RAIZ / "ui" / "assets" / "brands" / f"{nombre}.svg").read_text(encoding="utf-8")
    ruta_azure = Path(gettempdir()) / "Azure_Public_Service_Icons_V25.zip"
    if not ruta_azure.exists():
        ruta_azure.write_bytes(urlopen("https://arch-center.azureedge.net/icons/Azure_Public_Service_Icons_V25.zip", timeout=30).read())
    with ZipFile(ruta_azure) as paquete:
        iconos["language"] = paquete.read("Azure_Public_Service_Icons/Icons/ai + machine learning/02876-icon-service-Language.svg").decode()
        iconos["azure_sql"] = paquete.read("Azure_Public_Service_Icons/Icons/databases/10130-icon-service-SQL-Database.svg").decode()

    raiz = elemento("svg", width=1800, height=680, viewBox="0 140 1800 680", role="img")
    ET.SubElement(raiz, f"{{{NS}}}title").text = "Arquitectura de la aplicación de análisis de opiniones"
    ET.SubElement(raiz, f"{{{NS}}}desc").text = "Flujo desde URL y plataformas hasta recolección, almacenamiento, análisis y exportación. Fondo transparente."
    defs = ET.SubElement(raiz, f"{{{NS}}}defs")
    marcador = ET.SubElement(defs, f"{{{NS}}}marker", {"id": "punta", "markerWidth": "10", "markerHeight": "10", "refX": "7", "refY": "5", "orient": "auto"})
    ET.SubElement(marcador, f"{{{NS}}}path", {"d": "M0 0 L10 5 L0 10 Z", "fill": "#2D70C6"})

    tarjetas = [
        (64, 170, "01", "Entrada e interfaz", "Python 3.10 · PySide6"),
        (492, 170, "02", "Recolección", "Conectores según la URL"),
        (920, 170, "03", "Datos comunes", "Fuente · Opinión · Resultado"),
        (1348, 170, "04", "Persistencia", "Historial y análisis guardados"),
    ]
    for x, y, num, tit, sub in tarjetas:
        tarjeta(raiz, x, y, 388, 260, num, tit, sub)
    icono(raiz, iconos["python"], 91, 300, 53)
    icono(raiz, iconos["qt"], 157, 300, 53)
    texto(raiz, 228, 332, "URL · ajustes · historial", 18, "#334E68")
    for i, nombre in enumerate(("youtube", "tiktok", "steam", "facebook", "instagram", "x")):
        icono(raiz, iconos[nombre], 518 + i * 58, 296, 38)
    texto(raiz, 518, 379, "Comentarios directos accesibles", 18, "#334E68")
    texto(raiz, 946, 313, "Texto  +  ID  +  fecha", 21, "#174F91", "bold")
    texto(raiz, 946, 353, "Estructura compartida entre redes", 18, "#334E68")
    icono(raiz, iconos["azure_sql"], 1376, 296, 54)
    texto(raiz, 1442, 331, "Azure SQL · activo", 19, "#174F91", "bold")
    icono(raiz, iconos["sqlite"], 1376, 362, 37)
    texto(raiz, 1427, 388, "SQLite · historial local", 18, "#334E68")
    for a, b in ((452, 492), (880, 920), (1308, 1348)):
        flecha(raiz, a + 5, 300, b - 12, 300)

    tarjeta(raiz, 64, 535, 536, 240, "05", "Análisis de sentimientos", "Se inicia al pulsar «Analizar con Azure»")
    icono(raiz, iconos["language"], 92, 652, 54)
    texto(raiz, 161, 682, "Azure AI Language", 20, "#174F91", "bold")
    icono(raiz, iconos["huggingface"], 92, 716, 40)
    texto(raiz, 147, 743, "Comparación local opcional", 18, "#334E68")
    tarjeta(raiz, 632, 535, 536, 240, "06", "Resultados", "Distribución · temas · comentarios")
    texto(raiz, 660, 682, "Positivo   Neutral   Negativo   Mixto", 20, "#174F91", "bold")
    texto(raiz, 660, 731, "Búsqueda, filtros e historial", 18, "#334E68")
    tarjeta(raiz, 1200, 535, 536, 240, "07", "Exportación", "Archivos basados en datos guardados")
    texto(raiz, 1228, 682, "CSV", 27, "#137A78", "bold")
    texto(raiz, 1346, 682, "Excel", 27, "#176A42", "bold")
    texto(raiz, 1488, 682, "PDF", 27, "#B43A3A", "bold")
    texto(raiz, 1228, 733, "Tablas y gráficos para el informe", 18, "#334E68")
    ET.SubElement(raiz, f"{{{NS}}}path", {"d": "M1542 430 V483 H330 V523", "stroke": "#2D70C6", "stroke-width": "3", "fill": "none", "marker-end": "url(#punta)"})
    flecha(raiz, 600, 655, 620, 655)
    flecha(raiz, 1168, 655, 1188, 655)
    DESTINO.write_bytes(ET.tostring(raiz, encoding="utf-8", xml_declaration=True))
    print(DESTINO)


if __name__ == "__main__":
    generar()
