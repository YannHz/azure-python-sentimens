from collections import Counter
from dataclasses import dataclass
from datetime import date, timezone
from typing import Sequence

from domain.Modelos import ResultadoSentimiento


@dataclass(frozen=True)
class PeriodoSentimientos:
    inicio: date
    fin: date
    cantidad: int
    conteos: Counter[str]


def contar_temas(resultados: Sequence[ResultadoSentimiento]) -> Counter[str]:
    temas = Counter()
    for resultado in resultados:
        frases = {
            " ".join(frase.casefold().split())
            for frase in resultado.frases_clave or ()
        }
        temas.update(sorted(frases - {""}))
    return temas


def calcular_tendencia(
    resultados: Sequence[ResultadoSentimiento],
) -> tuple[PeriodoSentimientos, PeriodoSentimientos] | None:
    por_dia: dict[date, Counter[str]] = {}
    for resultado in resultados:
        fecha = resultado.opinion.fecha_publicacion
        if fecha is None or resultado.sentimiento is None:
            continue
        dia = fecha.astimezone(timezone.utc).date() if fecha.tzinfo else fecha.date()
        por_dia.setdefault(dia, Counter())[resultado.sentimiento] += 1

    dias = sorted(por_dia)
    if len(dias) < 2:
        return None

    acumulado = 0
    total = sum(sum(conteos.values()) for conteos in por_dia.values())
    cortes = []
    for indice, dia in enumerate(dias[:-1], start=1):
        acumulado += sum(por_dia[dia].values())
        if acumulado >= 5 and total - acumulado >= 5:
            cortes.append((abs(total - 2 * acumulado), indice))

    if not cortes:
        return None

    _, corte = min(cortes)
    return (
        resumir_periodo(dias[:corte], por_dia),
        resumir_periodo(dias[corte:], por_dia),
    )


def resumir_periodo(dias: list[date], por_dia: dict[date, Counter[str]]) -> PeriodoSentimientos:
    conteos: Counter[str] = Counter()
    for dia in dias:
        conteos.update(por_dia[dia])
    return PeriodoSentimientos(dias[0], dias[-1], sum(conteos.values()), conteos)
