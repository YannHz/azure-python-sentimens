from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from collectors.SesionesNavegador import abrir_sesion_manual
from domain.Modelos import Plataforma
from storage.ConfiguracionLocal import ConfiguracionLocal, LIMITES_MAXIMOS
from storage.SincronizadorAzureSql import sincronizar_historial


class TrabajadorSesion(QThread):
    fallo = Signal(str)

    def __init__(self, plataforma: Plataforma):
        super().__init__()
        self.plataforma = plataforma

    def run(self) -> None:
        try:
            abrir_sesion_manual(self.plataforma)
        except Exception as error:
            self.fallo.emit(str(error))


class TrabajadorAzureSql(QThread):
    terminado = Signal(str)
    fallo = Signal(str)

    def __init__(self, ruta_historial: Path):
        super().__init__()
        self.ruta_historial = ruta_historial

    def run(self) -> None:
        try:
            resumen = sincronizar_historial(self.ruta_historial)
            self.terminado.emit(
                f"Sincronización completada: {resumen.recolecciones} recolecciones, "
                f"{resumen.opiniones} opiniones y {resumen.analisis} análisis revisados."
            )
        except Exception as error:
            self.fallo.emit(str(error))


class VentanaAjustes(QMainWindow):
    volver_solicitado = Signal()

    def __init__(self, configuracion: ConfiguracionLocal, ruta_historial: Path | None = None):
        super().__init__()
        self.configuracion = configuracion
        self.ruta_historial = ruta_historial or Path(__file__).resolve().parents[1] / "data" / "historial.sqlite3"
        self.trabajadores: dict[Plataforma, TrabajadorSesion] = {}
        self.controles: dict[Plataforma, QSpinBox] = {}
        self.botones_sesion: dict[Plataforma, QPushButton] = {}
        self.trabajador_azure_sql: TrabajadorAzureSql | None = None
        self.setWindowTitle("Ajustes · Analizador de comentarios")
        self.resize(650, 680)
        pagina = QScrollArea()
        pagina.setWidgetResizable(True)
        self.setCentralWidget(pagina)
        contenido = QWidget()
        pagina.setWidget(contenido)
        raiz = QVBoxLayout(contenido)
        raiz.setContentsMargins(28, 24, 28, 28)
        raiz.setSpacing(18)

        titulo = QLabel("Ajustes")
        titulo.setStyleSheet("font-size: 26px; font-weight: 700;")
        cabecera = QHBoxLayout()
        cabecera.addWidget(titulo)
        cabecera.addStretch()
        volver = QPushButton("← Inicio")
        volver.setAccessibleName("Volver al menú principal")
        volver.clicked.connect(self.volver_solicitado.emit)
        cabecera.addWidget(volver)
        raiz.addLayout(cabecera)
        descripcion = QLabel("Inicia sesión en el navegador de cada red. La aplicación reutilizará esa sesión al recolectar.")
        descripcion.setWordWrap(True)
        raiz.addWidget(descripcion)

        sesiones = QGroupBox("Sesiones de redes sociales")
        filas_sesiones = QGridLayout(sesiones)
        for fila, plataforma in enumerate((Plataforma.FACEBOOK, Plataforma.INSTAGRAM, Plataforma.X, Plataforma.TIKTOK)):
            filas_sesiones.addWidget(QLabel(plataforma.value), fila, 0)
            boton = QPushButton(f"Abrir {plataforma.value}")
            boton.setAccessibleName(f"Abrir navegador para iniciar sesión en {plataforma.value}")
            boton.clicked.connect(lambda _, p=plataforma: self.abrir_sesion(p))
            filas_sesiones.addWidget(boton, fila, 1)
            self.botones_sesion[plataforma] = boton
        raiz.addWidget(sesiones)

        limites = QGroupBox("Máximo de comentarios o reseñas")
        filas_limites = QGridLayout(limites)
        for fila, plataforma in enumerate((Plataforma.YOUTUBE, Plataforma.TIKTOK, Plataforma.STEAM,
                                           Plataforma.FACEBOOK, Plataforma.INSTAGRAM, Plataforma.X)):
            etiqueta = QLabel(plataforma.value)
            control = QSpinBox()
            control.setRange(1, LIMITES_MAXIMOS[plataforma])
            control.setValue(configuracion.limite(plataforma))
            control.setAccessibleName(f"Límite de {plataforma.value}")
            etiqueta.setBuddy(control)
            filas_limites.addWidget(etiqueta, fila, 0)
            filas_limites.addWidget(control, fila, 1)
            self.controles[plataforma] = control
        for control in self.controles.values():
            control.valueChanged.connect(self.guardar_limites)
        raiz.addWidget(limites)

        azure = QGroupBox("Azure AI Language")
        fila_azure = QVBoxLayout(azure)
        load_dotenv(Path(__file__).resolve().parents[1] / ".env")
        configurado = bool(getenv("AZURE_LANGUAGE_ENDPOINT") and getenv("AZURE_LANGUAGE_KEY"))
        fila_azure.addWidget(QLabel("Configurado en .env" if configurado else
                                   "Faltan AZURE_LANGUAGE_ENDPOINT o AZURE_LANGUAGE_KEY en .env"))
        raiz.addWidget(azure)

        azure_sql = QGroupBox("Azure SQL")
        fila_sql = QVBoxLayout(azure_sql)
        estado_sql = QLabel(
            "Conexión configurada en .env" if getenv("AZURE_SQL_CONNECTIONSTRING")
            else "Falta AZURE_SQL_CONNECTIONSTRING en .env."
        )
        estado_sql.setWordWrap(True)
        fila_sql.addWidget(estado_sql)
        descripcion_sql = QLabel("Primero copia el historial local; luego activa Azure SQL para guardar y consultar allí.")
        descripcion_sql.setWordWrap(True)
        fila_sql.addWidget(descripcion_sql)
        self.boton_sincronizar = QPushButton("Sincronizar historial con Azure SQL")
        self.boton_sincronizar.clicked.connect(self.sincronizar_azure_sql)
        fila_sql.addWidget(self.boton_sincronizar)
        self.boton_activar_sql = QPushButton("Usar Azure SQL al reiniciar")
        self.boton_activar_sql.setEnabled(False)
        self.boton_activar_sql.clicked.connect(lambda: self.cambiar_almacenamiento("azure_sql"))
        fila_sql.addWidget(self.boton_activar_sql)
        self.boton_usar_sqlite = QPushButton("Volver a SQLite al reiniciar")
        self.boton_usar_sqlite.setEnabled(configuracion.almacenamiento == "azure_sql")
        self.boton_usar_sqlite.clicked.connect(lambda: self.cambiar_almacenamiento("sqlite"))
        fila_sql.addWidget(self.boton_usar_sqlite)
        fila_sql.addWidget(QLabel(
            "Base activa: Azure SQL" if configuracion.almacenamiento == "azure_sql"
            else "Base activa: SQLite"
        ))
        raiz.addWidget(azure_sql)

        acciones = QHBoxLayout()
        acciones.addStretch()
        guardar = QPushButton("Guardar límites")
        guardar.clicked.connect(self.guardar_limites)
        acciones.addWidget(guardar)
        raiz.addLayout(acciones)
        self.estado = QLabel("Los límites se guardan al cambiarlos.")
        self.estado.setWordWrap(True)
        raiz.addWidget(self.estado)
        raiz.addStretch()
        self.setStyleSheet("""
            QMainWindow, QScrollArea, QWidget { background: #f8fafc; color: #172554; font-family: 'Segoe UI'; }
            QGroupBox { background: white; border: 1px solid #dbeafe; border-radius: 9px;
                padding: 14px; margin-top: 8px; font-weight: 600; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; }
            QPushButton { min-height: 38px; background: #1e40af; color: white;
                border: 0; border-radius: 7px; padding: 0 14px; }
            QPushButton:disabled { background: #94a3b8; }
            QPushButton:focus, QSpinBox:focus { border: 2px solid #d97706; }
            QSpinBox { min-height: 32px; min-width: 80px; background: white; color: #172554; }
        """)

    def abrir_sesion(self, plataforma: Plataforma) -> None:
        trabajador = self.trabajadores.get(plataforma)
        if trabajador is not None and trabajador.isRunning():
            return
        boton = self.botones_sesion[plataforma]
        boton.setEnabled(False)
        self.estado.setText(f"Se abrió {plataforma.value}. Cierra esa ventana cuando termines de iniciar sesión.")
        trabajador = TrabajadorSesion(plataforma)
        self.trabajadores[plataforma] = trabajador
        trabajador.fallo.connect(lambda mensaje: self.estado.setText(f"No se pudo abrir la sesión: {mensaje}"))
        trabajador.finished.connect(lambda: boton.setEnabled(True))
        trabajador.start()

    def guardar_limites(self) -> None:
        try:
            self.configuracion.guardar_limites({p: c.value() for p, c in self.controles.items()})
        except (OSError, ValueError) as error:
            self.estado.setText(f"No se pudieron guardar los límites: {error}")
        else:
            self.estado.setText("Límites guardados.")

    def sincronizar_azure_sql(self) -> None:
        if self.trabajador_azure_sql is not None and self.trabajador_azure_sql.isRunning():
            return
        self.boton_sincronizar.setEnabled(False)
        self.estado.setText("Sincronizando historial con Azure SQL…")
        trabajador = TrabajadorAzureSql(self.ruta_historial)
        self.trabajador_azure_sql = trabajador
        trabajador.terminado.connect(self._sincronizacion_terminada)
        trabajador.fallo.connect(self.estado.setText)
        trabajador.finished.connect(lambda: self.boton_sincronizar.setEnabled(True))
        trabajador.start()

    def _sincronizacion_terminada(self, mensaje: str) -> None:
        self.estado.setText(mensaje + " Ya puedes activar Azure SQL y reiniciar la aplicación.")
        self.boton_activar_sql.setEnabled(True)

    def cambiar_almacenamiento(self, almacenamiento: str) -> None:
        try:
            self.configuracion.guardar_almacenamiento(almacenamiento)
        except (OSError, ValueError) as error:
            self.estado.setText(f"No se pudo cambiar la base activa: {error}")
            return
        self.estado.setText("Base seleccionada. Reinicia la aplicación para aplicar el cambio.")
        self.boton_usar_sqlite.setEnabled(almacenamiento == "azure_sql")
        self.boton_activar_sql.setEnabled(False)

    def closeEvent(self, evento) -> None:
        if any(trabajador.isRunning() for trabajador in self.trabajadores.values()) or (
            self.trabajador_azure_sql is not None and self.trabajador_azure_sql.isRunning()
        ):
            self.estado.setText("Espera a que terminen las sesiones o la sincronización.")
            evento.ignore()
            return
        super().closeEvent(evento)
