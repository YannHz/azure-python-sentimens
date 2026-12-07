from math import isfinite

from domain.Modelos import AnalisisGuardado, ResultadoComparacion


MODELO_CARDIFF = "cardiffnlp/twitter-xlm-roberta-base-sentiment"
SENTIMIENTOS = {"positive", "negative", "neutral"}


class ErrorComparacionLocal(RuntimeError):
    pass


def preparar_texto(texto: str) -> str:
    return " ".join(
        "@user" if palabra.startswith("@") and len(palabra) > 1
        else "http" if palabra.startswith("http")
        else palabra
        for palabra in texto.split(" ")
    )


def comparar_sentimientos(
    analisis: AnalisisGuardado, *, clasificador=None
) -> tuple[ResultadoComparacion, ...]:
    if not analisis.resultados:
        raise ErrorComparacionLocal("El análisis guardado no contiene opiniones.")
    if clasificador is None:
        try:
            from transformers import pipeline
        except ImportError as error:
            raise ErrorComparacionLocal(
                "Instala torch, transformers y sentencepiece en .venv para comparar con el modelo local."
            ) from error
        try:
            clasificador = pipeline(
                "text-classification", model=MODELO_CARDIFF,
                tokenizer=MODELO_CARDIFF, device="cpu",
            )
        except Exception as error:
            raise ErrorComparacionLocal(
                "No se pudo cargar el modelo local de CardiffNLP. Comprueba la descarga y el espacio disponible."
            ) from error

    textos = [preparar_texto(resultado.opinion.texto) for resultado in analisis.resultados]
    try:
        predicciones = clasificador(textos, truncation=True, max_length=512, batch_size=8)
        if len(predicciones) != len(analisis.resultados):
            raise ValueError("Cantidad de predicciones distinta")
        comparaciones = []
        for resultado, prediccion in zip(analisis.resultados, predicciones, strict=True):
            sentimiento = prediccion["label"].casefold()
            confianza = float(prediccion["score"])
            if sentimiento not in SENTIMIENTOS or not isfinite(confianza) or not 0 <= confianza <= 1:
                raise ValueError("Predicción inválida")
            comparaciones.append(ResultadoComparacion(
                resultado.opinion, resultado.sentimiento, sentimiento, confianza,
            ))
        return tuple(comparaciones)
    except (KeyError, TypeError, ValueError) as error:
        raise ErrorComparacionLocal("El modelo local devolvió predicciones inválidas.") from error
    except Exception as error:
        raise ErrorComparacionLocal("No se pudo completar la comparación con el modelo local.") from error
