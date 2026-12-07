from argparse import ArgumentParser
from collections import Counter
from os import getenv
from pathlib import Path
from sqlite3 import Error as ErrorSqlite
from urllib.parse import urlsplit

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv

from analysis.AnalizadorAzure import ErrorAnalisisAzure, analizar_sentimientos
from analysis.ComparadorLocal import (
    ErrorComparacionLocal, MODELO_CARDIFF, comparar_sentimientos,
)
from analysis.ResumenOpiniones import contar_temas

from collectors.ConectorSteam import ErrorRecoleccionSteam, recolectar_resenas
from collectors.ConectorFacebook import ErrorRecoleccionFacebook, recolectar_comentarios as recolectar_facebook
from collectors.ConectorFacebookNavegador import ErrorImportacionFacebook, importar_comentarios
from collectors.ConectorInstagramNavegador import ErrorImportacionInstagram, importar_comentarios as importar_instagram
from collectors.ConectorXNavegador import ErrorImportacionX, importar_respuestas
from collectors.ConectorInstagram import ErrorRecoleccionInstagram, recolectar_comentarios as recolectar_instagram
from collectors.DetectorFuentes import (
    EnlaceInvalido,
    PlataformaDesconocida,
    detectar_fuente,
)
from collectors.ConectorTikTok import ErrorRecoleccionTikTok, recolectar_comentarios as recolectar_tiktok
from collectors.ConectorYouTube import ErrorRecoleccionYouTube, recolectar_comentarios as recolectar_youtube
from domain.Modelos import Plataforma, ResultadoRecoleccion, ResultadoSentimiento
from exports.ExportadorCsv import exportar_csv
from storage.RepositorioSqlite import RepositorioSqlite
from storage.RepositorioActual import crear_repositorio
from storage.SincronizadorAzureSql import ErrorAzureSql, comprobar_conexion, sincronizar_historial


def iniciar_consola() -> int:
    argumentos = ArgumentParser(description="Detecta la plataforma y recolecta opiniones de las fuentes admitidas.")
    argumentos.add_argument("enlace", nargs="?", help="Enlace que quieres analizar")
    argumentos.add_argument("--limite", type=int, default=20, help="Máximo de opiniones (1 a 100)")
    argumentos.add_argument(
        "--tiktok-visible", action="store_true", help="Abre TikTok en el navegador y espera confirmación"
    )
    acciones = argumentos.add_mutually_exclusive_group()
    acciones.add_argument("--resultados", action="store_true", help="Abre la vista de resultados guardados")
    acciones.add_argument("--historial", action="store_true", help="Lista las recolecciones guardadas")
    acciones.add_argument("--sincronizar-azure-sql", action="store_true", help="Copia el historial local a Azure SQL")
    acciones.add_argument("--probar-azure-sql", action="store_true", help="Comprueba la conexión sin escribir datos")
    acciones.add_argument(
        "--importar-facebook-json", type=Path, metavar="ARCHIVO",
        help="Importa comentarios extraídos por la extensión de Facebook",
    )
    acciones.add_argument(
        "--importar-instagram-json", type=Path, metavar="ARCHIVO",
        help="Importa comentarios extraídos por la extensión de Instagram",
    )
    acciones.add_argument(
        "--importar-x-json", type=Path, metavar="ARCHIVO",
        help="Importa respuestas extraídas por la extensión de X",
    )
    acciones.add_argument("--ver", type=int, metavar="ID", help="Abre una recolección guardada")
    acciones.add_argument("--analizar", type=int, metavar="ID", help="Analiza una recolección con Azure")
    acciones.add_argument("--comparar-local", type=int, metavar="ID", help="Compara el último análisis con CardiffNLP")
    acciones.add_argument(
        "--exportar-csv", type=int, metavar="ID", help="Exporta el último análisis de una recolección"
    )
    acciones.add_argument("--exportar-excel", type=int, metavar="ID", help="Exporta a Excel")
    acciones.add_argument("--exportar-pdf", type=int, metavar="ID", help="Exporta un informe PDF")
    opciones = argumentos.parse_args()
    if (opciones.enlace is not None or opciones.tiktok_visible) and (
        opciones.historial
        or opciones.sincronizar_azure_sql
        or opciones.probar_azure_sql
        or opciones.importar_facebook_json is not None
        or opciones.importar_instagram_json is not None
        or opciones.importar_x_json is not None
        or opciones.resultados
        or opciones.ver is not None
        or opciones.analizar is not None
        or opciones.comparar_local is not None
        or opciones.exportar_csv is not None
        or opciones.exportar_excel is not None
        or opciones.exportar_pdf is not None
    ):
        argumentos.error("Usa el enlace y --tiktok-visible por separado de las opciones del historial.")

    repositorio = crear_repositorio(
        Path(__file__).resolve().parents[1] / "data" / "historial.sqlite3"
    )
    try:
        return ejecutar_consola(opciones, repositorio)
    except (ErrorSqlite, OSError) as error:
        print(f"No se pudo acceder al historial: {error}")
        return 1


def ejecutar_consola(opciones, repositorio: RepositorioSqlite) -> int:
    if opciones.probar_azure_sql:
        try:
            nombre = comprobar_conexion()
        except ErrorAzureSql as error:
            print(f"Azure SQL: {error}")
            return 1
        print(f"Conexión con Azure SQL correcta. Base: {nombre}.")
        return 0

    if opciones.sincronizar_azure_sql:
        try:
            resumen = sincronizar_historial(repositorio.ruta)
        except ErrorAzureSql as error:
            print(f"Azure SQL: {error}")
            return 1
        print(f"Azure SQL: sincronizadas {resumen.recolecciones} recolecciones, "
              f"{resumen.opiniones} opiniones y {resumen.analisis} análisis.")
        return 0

    if opciones.resultados:
        from ui.VistaResultados import iniciar_resultados

        return iniciar_resultados(repositorio.ruta)

    if opciones.historial:
        historial = repositorio.listar_historial()
        if not historial:
            print("El historial está vacío.")
        for entrada in historial:
            print(f"#{entrada.identificador} | {entrada.fecha.astimezone():%Y-%m-%d %H:%M} | "
                  f"{entrada.plataforma.value} | {entrada.titulo} | {entrada.cantidad} opiniones")
        return 0

    if opciones.importar_facebook_json is not None:
        try:
            resultado = importar_comentarios(opciones.importar_facebook_json)
        except ErrorImportacionFacebook as error:
            print(error)
            return 1
        identificador = repositorio.guardar_recoleccion(resultado)
        mostrar_recoleccion(resultado)
        print(f"Recolección guardada como #{identificador}.")
        return 0

    if opciones.importar_instagram_json is not None:
        try:
            resultado = importar_instagram(opciones.importar_instagram_json)
        except ErrorImportacionInstagram as error:
            print(error)
            return 1
        identificador = repositorio.guardar_recoleccion(resultado)
        mostrar_recoleccion(resultado)
        print(f"Recolección guardada como #{identificador}.")
        return 0

    if opciones.importar_x_json is not None:
        try:
            resultado = importar_respuestas(opciones.importar_x_json)
        except ErrorImportacionX as error:
            print(error)
            return 1
        identificador = repositorio.guardar_recoleccion(resultado)
        mostrar_recoleccion(resultado)
        print(f"Recolección guardada como #{identificador}.")
        return 0

    for extension, identificador in (
        ("csv", opciones.exportar_csv),
        ("xlsx", opciones.exportar_excel),
        ("pdf", opciones.exportar_pdf),
    ):
        if identificador is not None:
            return exportar_recoleccion(identificador, extension, repositorio)

    if opciones.comparar_local is not None:
        recoleccion = repositorio.obtener_recoleccion(opciones.comparar_local)
        if recoleccion is None:
            print(f"No existe la recolección #{opciones.comparar_local}.")
            return 1
        analisis = repositorio.obtener_ultimo_analisis(opciones.comparar_local, recoleccion)
        if analisis is None:
            print(f"La recolección #{opciones.comparar_local} todavía no tiene un análisis de Azure guardado.")
            return 1
        try:
            resultados = comparar_sentimientos(analisis)
        except ErrorComparacionLocal as error:
            print(error)
            return 1
        repositorio.guardar_comparacion(analisis, MODELO_CARDIFF, resultados)
        comparacion = repositorio.obtener_ultima_comparacion(analisis)
        mostrar_comparacion(comparacion)
        return 0

    if opciones.analizar is not None:
        resultado = repositorio.obtener_recoleccion(opciones.analizar)
        if resultado is None:
            print(f"No existe la recolección #{opciones.analizar}.")
            return 1
        return ejecutar_analisis(opciones.analizar, resultado, repositorio)

    if opciones.ver is not None:
        resultado = repositorio.obtener_recoleccion(opciones.ver)
        if resultado is None:
            print(f"No existe la recolección #{opciones.ver}.")
            return 1
        mostrar_recoleccion(resultado)
        analisis = repositorio.obtener_ultimo_analisis(opciones.ver, resultado)
        if analisis is not None:
            print(f"\nAnálisis guardado #{analisis.identificador} · {analisis.fecha.astimezone():%Y-%m-%d %H:%M}")
            mostrar_analisis(resultado.titulo, analisis.resultados)
            comparacion = repositorio.obtener_ultima_comparacion(analisis)
            if comparacion is not None:
                mostrar_comparacion(comparacion)
        return 0

    enlace = opciones.enlace

    try:
        fuente = detectar_fuente(enlace if enlace is not None else input("Pega el enlace: "))
    except (EOFError, KeyboardInterrupt):
        print("\nEntrada cancelada.")
        return 1
    except (EnlaceInvalido, PlataformaDesconocida) as error:
        print(error)
        return 2

    if opciones.tiktok_visible and fuente.plataforma != Plataforma.TIKTOK:
        print("--tiktok-visible requiere un enlace de TikTok.")
        return 2

    print(f"Plataforma: {fuente.plataforma.value}")
    print(f"Tipo de opinión: {fuente.tipo_opinion.value}")
    recolectar = {
        Plataforma.STEAM: recolectar_resenas,
        Plataforma.YOUTUBE: recolectar_youtube,
        Plataforma.TIKTOK: recolectar_tiktok,
        Plataforma.FACEBOOK: recolectar_facebook,
        Plataforma.INSTAGRAM: recolectar_instagram,
    }.get(fuente.plataforma)
    if recolectar is None:
        print("La fuente se detectó, pero su recolección todavía no está implementada.")
        return 1

    try:
        if opciones.tiktok_visible:
            resultado = recolectar_tiktok(
                fuente, opciones.limite, esperar_usuario=esperar_comentarios_tiktok
            )
        else:
            resultado = recolectar(fuente, opciones.limite)
    except (ErrorRecoleccionSteam, ErrorRecoleccionYouTube, ErrorRecoleccionTikTok,
            ErrorRecoleccionFacebook,
            ErrorRecoleccionInstagram) as error:
        print(error)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nRecolección cancelada.")
        return 1

    identificador = repositorio.guardar_recoleccion(resultado)
    mostrar_recoleccion(resultado)
    print(f"Recolección guardada como #{identificador}.")
    return 0



def esperar_comentarios_tiktok() -> None:
    input("Abre los comentarios en el navegador. Cuando estén visibles, vuelve a esta terminal y pulsa Enter: ")


def mostrar_recoleccion(resultado: ResultadoRecoleccion) -> None:
    es_steam = resultado.fuente.plataforma == Plataforma.STEAM
    titulo = {
        Plataforma.STEAM: "Juego",
        Plataforma.YOUTUBE: "Video", Plataforma.TIKTOK: "Video",
    }.get(resultado.fuente.plataforma, "Publicación")
    autor = "Desarrollador" if es_steam else "Autor"
    opiniones = "Reseñas en español obtenidas" if es_steam else "Comentarios obtenidos"
    print(f"{titulo}: {resultado.titulo}")
    if resultado.autor:
        print(f"{autor}: {resultado.autor}")
    print(f"{opiniones}: {len(resultado.opiniones)}")
    for opinion in resultado.opiniones[:3]:
        fecha = opinion.fecha_publicacion.date().isoformat() if opinion.fecha_publicacion else "Sin fecha"
        muestra = " ".join(opinion.texto.split())
        if len(muestra) > 160:
            muestra = muestra[:157] + "..."
        print(f"- {fecha} | {muestra}")


def ejecutar_analisis(
    identificador: int, recoleccion: ResultadoRecoleccion, repositorio: RepositorioSqlite
) -> int:
    if not recoleccion.opiniones:
        print("La recolección está vacía.")
        return 0

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    endpoint = getenv("AZURE_LANGUAGE_ENDPOINT", "").strip()
    clave = getenv("AZURE_LANGUAGE_KEY", "").strip()
    if not endpoint or not clave:
        print("Configura AZURE_LANGUAGE_ENDPOINT y AZURE_LANGUAGE_KEY en .env.")
        return 1

    try:
        partes = urlsplit(endpoint)
    except ValueError:
        print("AZURE_LANGUAGE_ENDPOINT debe ser una URL HTTPS válida.")
        return 1
    if partes.scheme != "https" or not partes.hostname:
        print("AZURE_LANGUAGE_ENDPOINT debe ser una URL HTTPS válida.")
        return 1

    try:
        with TextAnalyticsClient(endpoint, AzureKeyCredential(clave)) as cliente:
            resultados = analizar_sentimientos(cliente, recoleccion.opiniones)
    except ErrorAnalisisAzure as error:
        print(error)
        return 1
    except KeyboardInterrupt:
        print("\nAnálisis cancelado.")
        return 1

    analisis_id = repositorio.guardar_analisis(identificador, resultados)
    print(f"Análisis guardado como #{analisis_id}.")
    mostrar_analisis(recoleccion.titulo, resultados)
    return int(all(resultado.error is not None for resultado in resultados))


def mostrar_analisis(
    titulo: str, resultados: list[ResultadoSentimiento] | tuple[ResultadoSentimiento, ...]
) -> None:
    etiquetas = {
        "positive": "Positivo",
        "negative": "Negativo",
        "neutral": "Neutral",
        "mixed": "Mixto",
    }
    conteos = Counter(resultado.sentimiento for resultado in resultados)
    print(f"Análisis de {titulo}")
    for sentimiento, etiqueta in etiquetas.items():
        print(f"{etiqueta}: {conteos[sentimiento]}")
    print(f"Sin clasificar: {conteos[None]}")

    temas = contar_temas(resultados)
    if temas:
        print("\nTemas frecuentes (cantidad de opiniones)")
        for tema, cantidad in temas.most_common(5):
            print(f"  {tema}: {cantidad}")
    elif any(resultado.frases_clave is not None for resultado in resultados):
        print("\nNo se detectaron frases clave.")
    else:
        print("\nEste análisis no tiene frases clave guardadas.")

    for resultado in resultados:
        print(f"\n{resultado.opinion.texto}")
        if resultado.frases_clave:
            print(f"  Frases clave: {', '.join(resultado.frases_clave)}")
        if resultado.error_frases:
            print(f"  Error al extraer frases clave: {resultado.error_frases}")
        if resultado.error:
            print(f"  Error de Azure: {resultado.error}")
            continue
        print(f"  Sentimiento: {etiquetas.get(resultado.sentimiento, resultado.sentimiento)}")
        for aspecto in resultado.aspectos:
            print(f"  {aspecto.texto}: {etiquetas.get(aspecto.sentimiento, aspecto.sentimiento)}")


def mostrar_comparacion(comparacion) -> None:
    comparables = [resultado for resultado in comparacion.resultados if resultado.coincide is not None]
    coincidencias = sum(resultado.coincide for resultado in comparables)
    print(f"\nComparación local #{comparacion.identificador} · {comparacion.modelo}")
    print(f"Coincidencias con Azure: {coincidencias} de {len(comparables)} opiniones comparables")
    excluidas = len(comparacion.resultados) - len(comparables)
    if excluidas:
        print(f"Sin comparación directa (Azure mixto o sin clasificar): {excluidas}")
    for resultado in comparacion.resultados:
        if resultado.coincide is False:
            muestra = " ".join(resultado.opinion.texto.split())[:100]
            print(f"- {muestra}: Azure {resultado.sentimiento_azure}, local {resultado.sentimiento_local} ({resultado.confianza:.1%})")


def exportar_recoleccion(
    identificador: int, extension: str, repositorio: RepositorioSqlite
) -> int:
    recoleccion = repositorio.obtener_recoleccion(identificador)
    if recoleccion is None:
        print(f"No existe la recolección #{identificador}.")
        return 1

    analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
    if analisis is None:
        print(f"La recolección #{identificador} todavía no tiene un análisis guardado. "
              f"Ejecuta --analizar {identificador} primero.")
        return 1

    nombre = f"Recoleccion{identificador}Analisis{analisis.identificador}.{extension}"
    ruta = repositorio.ruta.parent / "exports" / nombre
    formato = {"csv": "CSV", "xlsx": "Excel", "pdf": "PDF"}[extension]
    try:
        if extension == "csv":
            exportar_csv(analisis, ruta)
        elif extension == "xlsx":
            from exports.ExportadorExcel import exportar_excel

            exportar_excel(analisis, recoleccion, ruta)
        else:
            from exports.ExportadorPdf import exportar_pdf

            exportar_pdf(analisis, recoleccion, ruta)
    except FileExistsError:
        print(f"El archivo ya existe: {ruta}")
        return 1
    except ModuleNotFoundError:
        print(f"Instala {'openpyxl' if extension == 'xlsx' else 'reportlab'} en .venv para exportar a {formato}.")
        return 1
    except OSError as error:
        print(f"No se pudo escribir el {formato}: {error}")
        return 1

    print(f"{formato} exportado: {ruta}")
    return 0
