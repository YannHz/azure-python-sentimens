"""Preferencias locales sin secretos para la interfaz."""

from json import dumps, loads
from pathlib import Path

from domain.Modelos import Plataforma


RUTA_CONFIGURACION = Path(__file__).resolve().parents[1] / "data" / "configuracion.json"
LIMITES_PREDETERMINADOS = {
    Plataforma.YOUTUBE: 200,
    Plataforma.TIKTOK: 200,
    Plataforma.STEAM: 200,
    Plataforma.FACEBOOK: 200,
    Plataforma.INSTAGRAM: 200,
    Plataforma.X: 200,
}
LIMITES_MAXIMOS = {
    Plataforma.YOUTUBE: 200,
    Plataforma.TIKTOK: 200,
    Plataforma.STEAM: 200,
    Plataforma.FACEBOOK: 200,
    Plataforma.INSTAGRAM: 200,
    Plataforma.X: 200,
}


class ConfiguracionLocal:
    def __init__(self, ruta: Path = RUTA_CONFIGURACION):
        self.ruta = ruta
        self.limites = dict(LIMITES_PREDETERMINADOS)
        self.almacenamiento = "sqlite"
        if ruta.is_file():
            try:
                datos = loads(ruta.read_text(encoding="utf-8"))
                if datos.get("almacenamiento") == "azure_sql":
                    self.almacenamiento = "azure_sql"
                for plataforma in self.limites:
                    valor = datos.get("limites", {}).get(plataforma.value)
                    if isinstance(valor, int) and 1 <= valor <= LIMITES_MAXIMOS[plataforma]:
                        self.limites[plataforma] = valor
            except (OSError, ValueError, TypeError, AttributeError):
                pass

    def limite(self, plataforma: Plataforma) -> int:
        return self.limites[plataforma]

    def guardar_limites(self, limites: dict[Plataforma, int]) -> None:
        for plataforma, valor in limites.items():
            if plataforma not in LIMITES_MAXIMOS or not isinstance(valor, int) or not 1 <= valor <= LIMITES_MAXIMOS[plataforma]:
                raise ValueError("El límite de comentarios no es válido.")
        self.limites.update(limites)
        self._escribir()

    def guardar_almacenamiento(self, almacenamiento: str) -> None:
        if almacenamiento not in {"sqlite", "azure_sql"}:
            raise ValueError("El almacenamiento seleccionado no es válido.")
        self.almacenamiento = almacenamiento
        self._escribir()

    def _escribir(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(dumps({
            "limites": {p.value: n for p, n in self.limites.items()},
            "almacenamiento": self.almacenamiento,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        temporal.replace(self.ruta)
