from collections import Counter
from html import escape
from io import BytesIO
from pathlib import Path

import reportlab
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from analysis.ResumenOpiniones import contar_temas
from domain.Modelos import AnalisisGuardado, ResultadoRecoleccion
from exports.ExportadorCsv import ETIQUETAS


def exportar_pdf(
    analisis: AnalisisGuardado, recoleccion: ResultadoRecoleccion, ruta: Path
) -> None:
    fuentes = Path(reportlab.__file__).with_name("fonts")
    pdfmetrics.registerFont(TTFont("Vera", str(fuentes / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("Vera-Bold", str(fuentes / "VeraBd.ttf")))
    memoria = BytesIO()
    documento = SimpleDocTemplate(
        memoria, pagesize=A4, leftMargin=52, rightMargin=52,
        topMargin=55, bottomMargin=54, title="Informe de análisis de opiniones",
    )
    titulo = ParagraphStyle("Titulo", fontName="Vera-Bold", fontSize=23, leading=28)
    cuerpo = ParagraphStyle("Cuerpo", fontName="Vera", fontSize=11, leading=16)
    seccion = ParagraphStyle("Seccion", parent=cuerpo, fontName="Vera-Bold", fontSize=13)
    conteos = Counter(resultado.sentimiento for resultado in analisis.resultados)
    total = len(analisis.resultados)
    filas = [("Sentimiento", "Cantidad", "Porcentaje")]
    for clave, etiqueta in (*ETIQUETAS.items(), (None, "Sin clasificar")):
        cantidad = conteos[clave]
        porcentaje = f"{cantidad / total:.1%}".replace(".", ",") if total else "—"
        filas.append((etiqueta, str(cantidad), porcentaje))
    filas.append(("Total", str(total), ""))
    tabla = Table(filas, colWidths=(210, 95, 110), hAlign="LEFT")
    tabla.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Vera"),
        ("FONTNAME", (0, 0), (-1, 0), "Vera-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Vera-Bold"),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
    ]))
    clasificados = [(conteos[clave], etiqueta.lower()) for clave, etiqueta in ETIQUETAS.items()]
    mayor = max(cantidad for cantidad, _ in clasificados)
    lideres = [etiqueta for cantidad, etiqueta in clasificados if cantidad == mayor]
    if not mayor:
        conclusion = "No hay opiniones clasificadas en este análisis."
    elif len(lideres) == 1:
        conclusion = f"El sentimiento más frecuente fue {lideres[0]} ({mayor} de {total} opiniones)."
    else:
        conclusion = f"Hubo un empate entre los sentimientos {', '.join(lideres)}, con {mayor} opiniones cada uno."

    grafico = Drawing(420, 116)
    maximo = max(conteos.values(), default=0) or 1
    for indice, (clave, etiqueta) in enumerate((*ETIQUETAS.items(), (None, "Sin clasificar"))):
        cantidad = conteos[clave]
        y = 98 - indice * 22
        ancho = 264 * cantidad / maximo
        grafico.add(String(0, y, etiqueta, fontName="Vera", fontSize=10))
        if cantidad:
            grafico.add(Rect(94, y - 2, ancho, 11, fillColor=colors.HexColor("#353535"), strokeColor=None))
        grafico.add(String(101 + ancho, y, str(cantidad), fontName="Vera", fontSize=10))

    contenido = [
        Paragraph("Informe de análisis de opiniones", titulo),
        Spacer(1, 15),
        Paragraph(escape(recoleccion.titulo), seccion),
        Paragraph(
            f"{escape(recoleccion.fuente.plataforma.value)} · "
            f"Análisis #{analisis.identificador} · {analisis.fecha:%d/%m/%Y %H:%M} UTC",
            cuerpo,
        ),
        Spacer(1, 32),
        Paragraph("Distribución de sentimientos", seccion),
        Spacer(1, 8),
        tabla,
        Spacer(1, 18),
        grafico,
        Spacer(1, 24),
        Paragraph("Resumen de resultados", seccion),
        Spacer(1, 7),
        Paragraph(conclusion, cuerpo),
        Spacer(1, 22),
        Paragraph("Temas frecuentes", seccion),
        Spacer(1, 7),
    ]

    temas = contar_temas(analisis.resultados)
    if temas:
        filas_temas = [("Frase clave", "Opiniones")]
        filas_temas.extend(
            (Paragraph(escape(tema), cuerpo), str(cantidad))
            for tema, cantidad in temas.most_common(5)
        )
        tabla_temas = Table(filas_temas, colWidths=(325, 90), hAlign="LEFT")
        tabla_temas.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Vera"),
            ("FONTNAME", (0, 0), (-1, 0), "Vera-Bold"),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
        ]))
        contenido.append(tabla_temas)
    elif any(resultado.frases_clave is not None for resultado in analisis.resultados):
        contenido.append(Paragraph("No se detectaron frases clave.", cuerpo))
    else:
        contenido.append(Paragraph("Este análisis no tiene frases clave guardadas.", cuerpo))

    documento.build(contenido)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("xb") as archivo:
        archivo.write(memoria.getvalue())
