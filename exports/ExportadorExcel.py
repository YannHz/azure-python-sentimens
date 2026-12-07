from collections import Counter
from io import BytesIO
from pathlib import Path
from textwrap import wrap

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from analysis.ResumenOpiniones import contar_temas
from domain.Modelos import AnalisisGuardado, ResultadoRecoleccion
from exports.ExportadorCsv import ETIQUETAS


def exportar_excel(
    analisis: AnalisisGuardado, recoleccion: ResultadoRecoleccion, ruta: Path
) -> None:
    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    detalle = libro.create_sheet("Detalle")

    conteos = Counter(resultado.sentimiento for resultado in analisis.resultados)
    resumen.append(("ANÁLISIS DE OPINIONES",))
    resumen.append(("Contenido", recoleccion.titulo))
    resumen.append(("Plataforma", recoleccion.fuente.plataforma.value))
    resumen.append(("Fecha del análisis (UTC)", analisis.fecha.isoformat(timespec="seconds")))
    resumen.append(())
    resumen.append(("Sentimiento", "Cantidad", "Porcentaje"))
    primera_fila_sentimientos = resumen.max_row + 1
    total = len(analisis.resultados)
    for clave, etiqueta in (*ETIQUETAS.items(), (None, "Sin clasificar")):
        resumen.append((etiqueta, conteos[clave], conteos[clave] / total if total else 0))
        resumen.cell(resumen.max_row, 3).number_format = "0.0%"
    resumen.append(("Total de opiniones", total))
    ultima_fila_sentimientos = resumen.max_row - 1
    encabezados_resumen = {1, 6, resumen.max_row}

    resumen.append(())
    resumen.append(("Temas frecuentes", "Opiniones"))
    encabezados_resumen.add(resumen.max_row)
    temas = contar_temas(analisis.resultados)
    primera_fila_temas = resumen.max_row + 1
    if temas:
        for tema, cantidad in temas.most_common(5):
            resumen.append((tema, cantidad))
    elif any(resultado.frases_clave is not None for resultado in analisis.resultados):
        resumen.append(("No se detectaron frases clave.",))
    else:
        resumen.append(("Este análisis no tiene frases clave guardadas.",))

    resumen.append(())
    ultima_fila_temas = resumen.max_row - 1
    resumen.merge_cells("A1:D1")
    for columna, ancho in zip("ABCD", (33, 42, 17, 17)):
        resumen.column_dimensions[columna].width = ancho

    detalle.append(("Fecha de publicación (UTC)", "Texto", "Sentimiento", "Aspectos", "Error de análisis"))
    for resultado in analisis.resultados:
        fecha = resultado.opinion.fecha_publicacion
        aspectos = "\n".join(
            f"{aspecto.texto}: {ETIQUETAS.get(aspecto.sentimiento, aspecto.sentimiento)}"
            for aspecto in resultado.aspectos
        )
        detalle.append((
            fecha.isoformat(timespec="seconds") if fecha else "",
            resultado.opinion.texto,
            ETIQUETAS.get(resultado.sentimiento, resultado.sentimiento or "Sin clasificar"),
            aspectos,
            resultado.error or "",
        ))
        lineas = max(
            sum(max(1, len(wrap(linea, ancho))) for linea in texto.split("\n"))
            for texto, ancho in ((resultado.opinion.texto, 61), (aspectos, 37))
        )
        detalle.row_dimensions[detalle.max_row].height = min(405, 15 * lineas + 4)

    for columna, ancho in zip("ABCDE", (29, 64, 19, 40, 29)):
        detalle.column_dimensions[columna].width = ancho
    detalle.freeze_panes = "A2"
    detalle.auto_filter.ref = detalle.dimensions

    grafico_sentimientos = BarChart()
    grafico_sentimientos.type = "col"
    grafico_sentimientos.title = "Distribución de sentimientos"
    grafico_sentimientos.add_data(Reference(resumen, min_col=2, min_row=6,
                                            max_row=ultima_fila_sentimientos), titles_from_data=True)
    grafico_sentimientos.set_categories(Reference(resumen, min_col=1,
                                                   min_row=primera_fila_sentimientos,
                                                   max_row=ultima_fila_sentimientos))
    grafico_sentimientos.legend = None
    grafico_sentimientos.varyColors = False
    grafico_sentimientos.width = 17
    grafico_sentimientos.height = 8.5
    grafico_sentimientos.y_axis.scaling.min = 0
    grafico_sentimientos.y_axis.majorGridlines = None
    grafico_sentimientos.series[0].graphicalProperties.solidFill = "2D5CC6"
    grafico_sentimientos.dataLabels = DataLabelList()
    grafico_sentimientos.dataLabels.showVal = True
    grafico_sentimientos.dataLabels.showCatName = False
    grafico_sentimientos.dataLabels.showSerName = False
    grafico_sentimientos.dataLabels.dLblPos = "outEnd"
    resumen.add_chart(grafico_sentimientos, "G5")

    if temas:
        grafico_temas = BarChart()
        grafico_temas.type = "col"
        grafico_temas.title = "Temas frecuentes"
        grafico_temas.add_data(Reference(resumen, min_col=2,
                                        min_row=primera_fila_temas - 1,
                                        max_row=ultima_fila_temas), titles_from_data=True)
        grafico_temas.set_categories(Reference(resumen, min_col=1,
                                               min_row=primera_fila_temas,
                                               max_row=ultima_fila_temas))
        grafico_temas.legend = None
        grafico_temas.varyColors = False
        grafico_temas.width = 17
        grafico_temas.height = 8
        grafico_temas.y_axis.scaling.min = 0
        grafico_temas.y_axis.majorGridlines = None
        grafico_temas.series[0].graphicalProperties.solidFill = "187462"
        grafico_temas.dataLabels = DataLabelList()
        grafico_temas.dataLabels.showVal = True
        grafico_temas.dataLabels.showCatName = False
        grafico_temas.dataLabels.showSerName = False
        grafico_temas.dataLabels.dLblPos = "outEnd"
        resumen.add_chart(grafico_temas, "G23")

    for hoja, encabezados in ((resumen, encabezados_resumen), (detalle, {1})):
        hoja.sheet_view.showGridLines = True
        for fila in hoja.iter_rows():
            for celda in fila:
                if celda.value is None:
                    continue
                if isinstance(celda.value, str):
                    celda.data_type = "s"
                celda.font = Font(
                    name="Aptos", color="FFFFFFFF" if celda.row in encabezados else "FF172554",
                    bold=celda.row in encabezados,
                    size=15 if hoja == resumen and celda.row == 1 else 11,
                )
                celda.alignment = Alignment(vertical="top", wrap_text=True)
                if celda.row in encabezados:
                    celda.fill = PatternFill("solid", fgColor="FF1E40AF")
                elif hoja == detalle and celda.row % 2 == 0:
                    celda.fill = PatternFill("solid", fgColor="FFF1F5F9")
                celda.border = Border(bottom=Side(style="hair", color="FFDCE5F0"))
    resumen.row_dimensions[1].height = 28
    detalle.row_dimensions[1].height = 25

    memoria = BytesIO()
    libro.save(memoria)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("xb") as archivo:
        archivo.write(memoria.getvalue())
