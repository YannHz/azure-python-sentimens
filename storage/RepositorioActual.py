"""Elige el repositorio activo sin modificar el historial local existente."""

from pathlib import Path

from storage.ConfiguracionLocal import ConfiguracionLocal
from storage.RepositorioAzureSql import RepositorioAzureSql
from storage.RepositorioSqlite import RepositorioSqlite


def crear_repositorio(ruta: Path, configuracion: ConfiguracionLocal | None = None):
    configuracion = configuracion or ConfiguracionLocal()
    if configuracion.almacenamiento == "azure_sql":
        return RepositorioAzureSql(ruta)
    return RepositorioSqlite(ruta)
