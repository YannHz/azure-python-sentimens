"""Genera el diagrama de las cinco tablas reales de Azure SQL."""

from pathlib import Path
from tempfile import gettempdir
from urllib.request import urlopen
from zipfile import ZipFile
import xml.etree.ElementTree as ET


NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
DESTINO = Path(__file__).with_name("base-datos-azure-sql.svg")


def sub(padre, nombre, **atributos):
    return ET.SubElement(padre, f"{{{NS}}}{nombre}", {k.replace("_", "-"): str(v) for k, v in atributos.items()})


def texto(padre, x, y, valor, tam=20, color="#183153", peso="normal"):
    nodo = sub(padre, "text", x=x, y=y, fill=color, font_size=tam, font_weight=peso,
               font_family="Segoe UI, Arial, sans-serif")
    nodo.text = valor


def tabla(padre, x, y, ancho, titulo, campos, nota):
    alto = 94 + len(campos) * 43 + 45
    sub(padre, "rect", x=x, y=y, width=ancho, height=alto, rx=19,
        fill="#FFFFFF", stroke="#D7E2EF", stroke_width=2)
    sub(padre, "path", d=f"M{x+1} {y+19} Q{x+1} {y+1} {x+19} {y+1} H{x+ancho-19} Q{x+ancho-1} {y+1} {x+ancho-1} {y+19} V{y+69} H{x+1} Z", fill="#EAF3FF")
    texto(padre, x+23, y+45, titulo, 23, "#0E4F9A", "bold")
    for i, (campo, tipo) in enumerate(campos):
        cy = y + 108 + i * 43
        texto(padre, x+24, cy, campo, 19, "#172F4D", "bold" if tipo in {"PK", "FK", "PK · FK"} else "normal")
        texto(padre, x+ancho-75, cy, tipo, 16, "#1763C6", "bold")
        if i < len(campos)-1:
            sub(padre, "path", d=f"M{x+23} {cy+15} H{x+ancho-23}", stroke="#E5ECF3")
    texto(padre, x+23, y+alto-19, nota, 16, "#52677E")
    return alto


def linea(padre, d, etiqueta, x, y):
    sub(padre, "path", d=d, fill="none", stroke="#2872C7", stroke_width=3,
        stroke_linecap="round", stroke_linejoin="round", marker_end="url(#punta)")
    sub(padre, "rect", x=x-8, y=y-19, width=len(etiqueta)*9+19, height=28,
        rx=8, fill="#EAF3FF")
    texto(padre, x, y, etiqueta, 15, "#0E4F9A", "bold")


def generar():
    raiz = ET.Element(f"{{{NS}}}svg", {"width":"1800", "height":"930", "viewBox":"0 0 1800 930", "role":"img"})
    sub(raiz, "title").text = "Modelo de datos de Azure SQL"
    sub(raiz, "desc").text = "Cinco tablas: recolecciones, opiniones, vínculo, análisis y comparaciones locales, con claves y relaciones."
    defs = sub(raiz, "defs")
    marcador = sub(defs, "marker", id="punta", markerWidth=10, markerHeight=10,
                   refX=8, refY=5, orient="auto")
    sub(marcador, "path", d="M0 0 L10 5 L0 10 Z", fill="#2872C7")
    ruta_zip = Path(gettempdir()) / "Azure_Public_Service_Icons_V25.zip"
    if not ruta_zip.exists():
        ruta_zip.write_bytes(urlopen("https://arch-center.azureedge.net/icons/Azure_Public_Service_Icons_V25.zip", timeout=30).read())
    with ZipFile(ruta_zip) as paquete:
        icono = ET.fromstring(paquete.read("Azure_Public_Service_Icons/Icons/databases/10130-icon-service-SQL-Database.svg"))
    icono.set("x", "1688")
    icono.set("y", "36")
    icono.set("width", "53")
    icono.set("height", "53")
    raiz.append(icono)

    tabla(raiz, 72, 80, 485, "app_recolecciones", [
        ("id", "PK"), ("plataforma", ""), ("url · tipo", ""),
        ("titulo · autor · fecha", "")], "Una fila por captura realizada")
    tabla(raiz, 665, 80, 485, "app_recoleccion_opiniones", [
        ("recoleccion_id", "PK · FK"), ("posicion", "PK"),
        ("opinion_id", "FK")], "Vincula y ordena las opiniones")
    tabla(raiz, 1258, 80, 485, "app_opiniones", [
        ("id", "PK"), ("huella", "ÚNICA"),
        ("identificador_externo", ""), ("texto · fecha_publicacion", ""),
        ("recomienda", "")], "Una opinión puede reutilizarse")
    tabla(raiz, 260, 540, 485, "app_analisis", [
        ("id", "PK"), ("recoleccion_id", "FK"),
        ("fecha", ""), ("resultados", "JSON")], "Sentimientos y frases clave")
    tabla(raiz, 1055, 540, 485, "app_comparaciones_locales", [
        ("id", "PK"), ("analisis_id", "FK"),
        ("fecha · modelo", ""), ("resultados", "JSON")], "Predicciones del modelo local")

    linea(raiz, "M557 238 H651", "1:N", 585, 223)
    linea(raiz, "M1258 238 H1164", "1:N", 1173, 223)
    linea(raiz, "M314 391 V476 H502 V526", "1:N", 400, 462)
    linea(raiz, "M745 724 H1041", "1:N", 873, 708)
    DESTINO.write_bytes(ET.tostring(raiz, encoding="utf-8", xml_declaration=True))
    print(DESTINO)


if __name__ == "__main__":
    generar()
