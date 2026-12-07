"""Operaciones de análisis reutilizables desde la interfaz y la consola."""

from os import getenv
from pathlib import Path
from urllib.parse import urlsplit

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv

from analysis.AnalizadorAzure import analizar_sentimientos
from analysis.ComparadorLocal import MODELO_CARDIFF, comparar_sentimientos
from storage.RepositorioSqlite import RepositorioSqlite


class ErrorServicioAnalisis(RuntimeError):
    pass


def analizar_recoleccion(repositorio: RepositorioSqlite, identificador: int) -> int:
    recoleccion = repositorio.obtener_recoleccion(identificador)
    if recoleccion is None or not recoleccion.opiniones:
        raise ErrorServicioAnalisis("La recolección no existe o no contiene opiniones.")
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    endpoint = getenv("AZURE_LANGUAGE_ENDPOINT", "").strip()
    clave = getenv("AZURE_LANGUAGE_KEY", "").strip()
    partes = urlsplit(endpoint)
    if partes.scheme != "https" or not partes.hostname or not clave:
        raise ErrorServicioAnalisis("Configura AZURE_LANGUAGE_ENDPOINT y AZURE_LANGUAGE_KEY en .env.")
    with TextAnalyticsClient(endpoint, AzureKeyCredential(clave)) as cliente:
        resultados = analizar_sentimientos(cliente, recoleccion.opiniones)
    if all(resultado.error is not None for resultado in resultados):
        raise ErrorServicioAnalisis("Azure no pudo clasificar ninguna opinión; no se guardó el análisis.")
    return repositorio.guardar_analisis(identificador, resultados)


def comparar_recoleccion(repositorio: RepositorioSqlite, identificador: int) -> int:
    recoleccion = repositorio.obtener_recoleccion(identificador)
    if recoleccion is None:
        raise ErrorServicioAnalisis("La recolección no existe.")
    analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
    if analisis is None:
        raise ErrorServicioAnalisis("Analiza la recolección con Azure antes de comparar.")
    resultados = comparar_sentimientos(analisis)
    return repositorio.guardar_comparacion(analisis, MODELO_CARDIFF, resultados)
