from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.exceptions import AzureError

from domain.Modelos import Aspecto, Opinion, ResultadoSentimiento


class ErrorAnalisisAzure(RuntimeError):
    pass


def analizar_sentimientos(
    cliente: TextAnalyticsClient, opiniones: tuple[Opinion, ...], idioma: str = "es"
) -> list[ResultadoSentimiento]:
    resultados = []
    try:
        for inicio in range(0, len(opiniones), 10):
            lote = opiniones[inicio:inicio + 10]
            textos = [opinion.texto for opinion in lote]
            documentos = cliente.analyze_sentiment(
                documents=textos,
                language=idioma,
                show_opinion_mining=True,
                disable_service_logs=True,
            )
            claves = cliente.extract_key_phrases(
                documents=textos, language=idioma, disable_service_logs=True
            )
            for opinion, documento, clave in zip(lote, documentos, claves, strict=True):
                aspectos = ()
                if not documento.is_error:
                    aspectos = tuple(
                        Aspecto(detectada.target.text, detectada.target.sentiment)
                        for frase in documento.sentences
                        for detectada in frase.mined_opinions
                    )
                resultados.append(ResultadoSentimiento(
                    opinion=opinion,
                    sentimiento=None if documento.is_error else documento.sentiment,
                    aspectos=aspectos,
                    error=documento.error.code if documento.is_error else None,
                    frases_clave=None if clave.is_error else tuple(clave.key_phrases),
                    error_frases=clave.error.code if clave.is_error else None,
                ))
    except AzureError as error:
        estado = getattr(error, "status_code", None)
        detalle = f" (HTTP {estado})" if estado else ""
        raise ErrorAnalisisAzure(f"No se pudo completar el análisis de Azure{detalle}.") from error

    return resultados
