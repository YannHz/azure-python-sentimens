from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Plataforma(str, Enum):
    YOUTUBE = "YouTube"
    FACEBOOK = "Facebook"
    X = "X"
    TIKTOK = "TikTok"
    INSTAGRAM = "Instagram"
    THREADS = "Threads"
    SOUNDCLOUD = "SoundCloud"
    STEAM = "Steam"


class TipoOpinion(str, Enum):
    COMENTARIO = "comentario"
    RESENA = "reseña"


@dataclass(frozen=True)
class Fuente:
    url: str
    plataforma: Plataforma
    tipo_opinion: TipoOpinion


@dataclass(frozen=True)
class Opinion:
    texto: str
    identificador_externo: str | None = None
    fecha_publicacion: datetime | None = None
    recomienda: bool | None = None


@dataclass(frozen=True)
class ResultadoRecoleccion:
    fuente: Fuente
    titulo: str
    autor: str | None
    opiniones: tuple[Opinion, ...]


@dataclass(frozen=True)
class Aspecto:
    texto: str
    sentimiento: str


@dataclass(frozen=True)
class ResultadoSentimiento:
    opinion: Opinion
    sentimiento: str | None = None
    aspectos: tuple[Aspecto, ...] = ()
    error: str | None = None
    frases_clave: tuple[str, ...] | None = None
    error_frases: str | None = None


@dataclass(frozen=True)
class AnalisisGuardado:
    identificador: int
    fecha: datetime
    resultados: tuple[ResultadoSentimiento, ...]


@dataclass(frozen=True)
class ResultadoComparacion:
    opinion: Opinion
    sentimiento_azure: str | None
    sentimiento_local: str
    confianza: float

    @property
    def coincide(self) -> bool | None:
        if self.sentimiento_azure not in {"positive", "negative", "neutral"}:
            return None
        return self.sentimiento_azure == self.sentimiento_local


@dataclass(frozen=True)
class ComparacionGuardada:
    identificador: int
    fecha: datetime
    modelo: str
    resultados: tuple[ResultadoComparacion, ...]
