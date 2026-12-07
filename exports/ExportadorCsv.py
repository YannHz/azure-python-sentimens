from csv import writer
from pathlib import Path

from domain.Modelos import AnalisisGuardado


ETIQUETAS = {
    "positive": "Positivo",
    "negative": "Negativo",
    "neutral": "Neutral",
    "mixed": "Mixto",
}


def texto_para_hoja(texto: str) -> str:
    # Evita que una reseña se abra como fórmula en una hoja de cálculo.
    if texto.lstrip().startswith(("=", "+", "-", "@")) or texto.startswith(("\t", "\r", "\n")):
        return "'" + texto
    return texto


def exportar_csv(analisis: AnalisisGuardado, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("x", encoding="utf-8-sig", newline="") as archivo:
        filas = writer(archivo, delimiter=";")
        filas.writerow(("Fecha", "Texto", "Sentimiento", "Aspectos", "Error de análisis"))
        for resultado in analisis.resultados:
            fecha = resultado.opinion.fecha_publicacion
            aspectos = " | ".join(
                f"{aspecto.texto}: {ETIQUETAS.get(aspecto.sentimiento, aspecto.sentimiento)}"
                for aspecto in resultado.aspectos
            )
            filas.writerow((
                fecha.isoformat() if fecha else "",
                texto_para_hoja(resultado.opinion.texto),
                ETIQUETAS.get(resultado.sentimiento, resultado.sentimiento or "Sin clasificar"),
                texto_para_hoja(aspectos),
                texto_para_hoja(resultado.error or ""),
            ))
