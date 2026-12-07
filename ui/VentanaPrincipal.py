from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QProgressBar, QStackedWidget, QVBoxLayout, QWidget,
)

from collectors.DetectorFuentes import EnlaceInvalido, PlataformaDesconocida, detectar_fuente
from collectors.ConectorTikTokRed import recolectar_comentarios as recolectar_tiktok_red
from collectors.ConectorYouTube import recolectar_comentarios as recolectar_youtube
from collectors.ConectorSteam import recolectar_resenas
from collectors.ConectorRedNavegador import recolectar_comentarios as recolectar_red
from domain.Modelos import Plataforma
from storage.ConfiguracionLocal import ConfiguracionLocal
from storage.RepositorioSqlite import RepositorioSqlite
from storage.RepositorioActual import crear_repositorio
from ui.VentanaAjustes import VentanaAjustes
from ui.VistaResultados import VentanaResultados


ESTADOS = {
    Plataforma.YOUTUBE: "Recolección directa disponible.",
    Plataforma.STEAM: "Recolección directa disponible.",
    Plataforma.FACEBOOK: "Listo para leer comentarios de tu sesión.",
    Plataforma.INSTAGRAM: "Listo para leer comentarios de tu sesión.",
    Plataforma.X: "Listo para leer respuestas directas de tu sesión.",
    Plataforma.TIKTOK: "Listo para recolectar comentarios.",
}

RUTA_ICONOS = Path(__file__).resolve().parent / "assets" / "brands"
ICONOS = {
    Plataforma.YOUTUBE: "youtube.svg",
    Plataforma.TIKTOK: "tiktok.svg",
    Plataforma.STEAM: "steam.svg",
    Plataforma.FACEBOOK: "facebook.svg",
    Plataforma.INSTAGRAM: "instagram.svg",
    Plataforma.X: "x.svg",
}


class TrabajadorTikTok(QThread):
    avance = Signal(str, int)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, fuente, limite: int):
        super().__init__()
        self.fuente = fuente
        self.limite = limite

    def run(self) -> None:
        try:
            resultado = recolectar_tiktok_red(
                self.fuente, self.limite,
                progreso=lambda mensaje, cantidad: self.avance.emit(mensaje, cantidad),
            )
        except Exception as error:
            self.fallo.emit(str(error))
        else:
            self.terminado.emit(resultado)


class TrabajadorYouTube(QThread):
    avance = Signal(str, int)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, fuente, limite: int):
        super().__init__()
        self.fuente = fuente
        self.limite = limite

    def run(self) -> None:
        try:
            resultado = recolectar_youtube(
                self.fuente, self.limite,
                progreso=lambda mensaje, cantidad: self.avance.emit(mensaje, cantidad),
            )
        except Exception as error:
            self.fallo.emit(str(error))
        else:
            self.terminado.emit(resultado)


class TrabajadorSteam(QThread):
    avance = Signal(str, int)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, fuente, limite: int):
        super().__init__()
        self.fuente = fuente
        self.limite = limite

    def run(self) -> None:
        try:
            self.avance.emit("Consultando reseñas de Steam…", 0)
            resultado = recolectar_resenas(self.fuente, self.limite)
            if not resultado.opiniones:
                raise RuntimeError("Steam no devolvió reseñas accesibles para este juego.")
        except Exception as error:
            self.fallo.emit(str(error))
        else:
            self.terminado.emit(resultado)


class TrabajadorRed(QThread):
    avance = Signal(str, int)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, fuente, limite: int):
        super().__init__()
        self.fuente = fuente
        self.limite = limite

    def run(self) -> None:
        try:
            resultado = recolectar_red(
                self.fuente, self.limite,
                progreso=lambda mensaje, cantidad: self.avance.emit(mensaje, cantidad),
            )
        except Exception as error:
            self.fallo.emit(str(error))
        else:
            self.terminado.emit(resultado)


class VentanaPrincipal(QMainWindow):
    def __init__(self, repositorio: RepositorioSqlite, configuracion: ConfiguracionLocal | None = None):
        super().__init__()
        self.repositorio = repositorio
        self.configuracion = configuracion or ConfiguracionLocal()
        self.ventana_resultados = None
        self.ventana_ajustes = None
        self.trabajador_tiktok = None
        self.trabajador_youtube = None
        self.trabajador_steam = None
        self.trabajador_red = None
        self.setWindowTitle("Analizador de sentimientos")
        self.resize(900, 580)
        self.setMinimumSize(600, 520)

        contenedor = QWidget()
        contenedor.setObjectName("fondo")
        self.vistas = QStackedWidget()
        self.setCentralWidget(self.vistas)
        self.vistas.addWidget(contenedor)
        self.vista_inicio = contenedor
        raiz = QVBoxLayout(contenedor)
        raiz.setContentsMargins(40, 30, 40, 36)
        raiz.setSpacing(0)

        cabecera = QHBoxLayout()
        marca = QLabel("ANALIZADOR DE SENTIMIENTOS")
        marca.setObjectName("marca")
        cabecera.addWidget(marca)
        cabecera.addStretch()
        raiz.addLayout(cabecera)
        raiz.addStretch(1)

        contenido = QFrame()
        contenido.setObjectName("contenido")
        contenido.setMaximumWidth(760)
        bloque = QVBoxLayout(contenido)
        bloque.setContentsMargins(36, 34, 36, 34)
        bloque.setSpacing(14)
        titulo = QLabel("Empieza con una URL")
        titulo.setObjectName("titulo")
        titulo.setWordWrap(True)
        bloque.addWidget(titulo)
        descripcion = QLabel("Pega una URL de estas plataformas:")
        descripcion.setObjectName("descripcion")
        descripcion.setWordWrap(True)
        bloque.addWidget(descripcion)
        plataformas = QGridLayout()
        plataformas.setHorizontalSpacing(18)
        plataformas.setVerticalSpacing(10)
        for indice, plataforma in enumerate((Plataforma.YOUTUBE, Plataforma.TIKTOK, Plataforma.STEAM,
                                            Plataforma.FACEBOOK, Plataforma.INSTAGRAM, Plataforma.X)):
            elemento = QWidget()
            fila = QHBoxLayout(elemento)
            fila.setContentsMargins(0, 0, 0, 0)
            fila.setSpacing(7)
            logo = QLabel()
            logo.setPixmap(QIcon(str(RUTA_ICONOS / ICONOS[plataforma])).pixmap(22, 22))
            logo.setAccessibleName(f"Logo de {plataforma.value}")
            fila.addWidget(logo)
            fila.addWidget(QLabel(plataforma.value))
            fila.addStretch()
            plataformas.addWidget(elemento, indice // 3, indice % 3)
        bloque.addLayout(plataformas)
        bloque.addSpacing(8)

        etiqueta_url = QLabel("URL de la fuente")
        etiqueta_url.setObjectName("etiqueta")
        bloque.addWidget(etiqueta_url)
        self.entrada_url = QLineEdit()
        self.entrada_url.setObjectName("entrada_url")
        self.entrada_url.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.entrada_url.setAccessibleName("URL de la fuente")
        self.entrada_url.setClearButtonEnabled(True)
        self.logo_url = self.entrada_url.addAction(QIcon(), QLineEdit.ActionPosition.TrailingPosition)
        self.logo_url.setVisible(False)
        self.entrada_url.returnPressed.connect(self.detectar_enlace)
        self.entrada_url.textChanged.connect(self.limpiar_estado)
        etiqueta_url.setBuddy(self.entrada_url)
        bloque.addWidget(self.entrada_url)

        self.mensaje = QLabel("")
        self.mensaje.setObjectName("mensaje")
        self.mensaje.setWordWrap(False)
        self.mensaje.setAccessibleName("Estado del enlace")
        bloque.addWidget(self.mensaje)
        self.boton_detectar = QPushButton("Continuar")
        self.boton_detectar.setObjectName("primario")
        self.boton_detectar.setAccessibleName("Detectar fuente del enlace")
        self.boton_detectar.clicked.connect(self.detectar_enlace)
        bloque.addWidget(self.boton_detectar, alignment=Qt.AlignmentFlag.AlignLeft)
        self.barra_progreso = QProgressBar()
        self.barra_progreso.setRange(0, 0)
        self.barra_progreso.setTextVisible(False)
        self.barra_progreso.setAccessibleName("Recolección en curso")
        self.barra_progreso.hide()
        bloque.addWidget(self.barra_progreso)
        raiz.addWidget(contenido, alignment=Qt.AlignmentFlag.AlignHCenter)
        raiz.addStretch(2)

        pie = QHBoxLayout()
        ajustes = QPushButton("Ajustes")
        ajustes.setObjectName("secundario")
        ajustes.clicked.connect(self.abrir_ajustes)
        pie.addWidget(ajustes)
        pie.addStretch()
        historial = QPushButton("Historial")
        historial.setObjectName("secundario")
        historial.clicked.connect(lambda: self.abrir_resultados(mostrar_historial=True))
        pie.addWidget(historial)
        raiz.addLayout(pie)
        self.setStyleSheet("""
            QWidget#fondo { background: #f8fafc; color: #172554; font-family: 'Segoe UI'; }
            QLabel#marca { color: #1e40af; font-size: 13px; font-weight: 700; letter-spacing: 1px; }
            QFrame#contenido { background: #ffffff; border: 1px solid #dbeafe; border-radius: 14px; }
            QLabel#sobretitulo { color: #1e40af; font-size: 12px; font-weight: 700; letter-spacing: 1px; }
            QLabel#titulo { color: #172554; font-size: 32px; font-weight: 700; }
            QLabel#descripcion { color: #475569; font-size: 15px; }
            QLabel#etiqueta { color: #172554; font-size: 14px; font-weight: 600; }
            QLineEdit#entrada_url { background: #ffffff; color: #0f172a; border: 1px solid #94a3b8;
                border-radius: 8px; padding: 12px; font-size: 15px; min-height: 24px; }
            QLineEdit#entrada_url:focus { border: 2px solid #1e40af; }
            QLabel#mensaje { color: #475569; font-size: 13px; min-height: 38px; }
            QLabel#mensaje[estado="error"] { color: #b42318; }
            QLabel#mensaje[estado="exito"] { color: #166534; }
            QPushButton { min-height: 44px; border-radius: 8px; padding: 0 16px; font-size: 14px; font-weight: 600; }
            QPushButton#primario { background: #1e40af; color: #ffffff; border: 1px solid #1e40af; }
            QPushButton#primario:hover { background: #1e3a8a; }
            QPushButton#secundario { background: #ffffff; color: #1e40af; border: 1px solid #93c5fd; }
            QPushButton#secundario:hover { background: #eff6ff; }
            QPushButton:focus { border: 2px solid #d97706; }
            QLabel#pie { color: #64748b; font-size: 12px; }
        """)
        self.entrada_url.setFocus()

    def limpiar_estado(self) -> None:
        self._mostrar_mensaje("", "normal")
        try:
            plataforma = detectar_fuente(self.entrada_url.text()).plataforma
        except (EnlaceInvalido, PlataformaDesconocida):
            self.logo_url.setVisible(False)
        else:
            self.logo_url.setIcon(QIcon(str(RUTA_ICONOS / ICONOS[plataforma])))
            self.logo_url.setToolTip(plataforma.value)
            self.logo_url.setVisible(True)

    def detectar_enlace(self) -> None:
        try:
            fuente = detectar_fuente(self.entrada_url.text())
        except (EnlaceInvalido, PlataformaDesconocida) as error:
            self._mostrar_mensaje(str(error), "error")
            self.entrada_url.setFocus()
            return
        estado = ESTADOS.get(fuente.plataforma, "Enlace reconocido.")
        self._mostrar_mensaje(f"{fuente.plataforma.value} · {fuente.tipo_opinion.value}. {estado}", "exito")
        if fuente.plataforma == Plataforma.TIKTOK:
            self.iniciar_tiktok(fuente)
        elif fuente.plataforma == Plataforma.YOUTUBE:
            self.iniciar_youtube(fuente)
        elif fuente.plataforma == Plataforma.STEAM:
            self.iniciar_steam(fuente)
        elif fuente.plataforma in (Plataforma.FACEBOOK, Plataforma.INSTAGRAM, Plataforma.X):
            self.iniciar_red(fuente)

    def iniciar_tiktok(self, fuente) -> None:
        self.trabajador_tiktok = TrabajadorTikTok(fuente, self.configuracion.limite(Plataforma.TIKTOK))
        self._iniciar_trabajador(self.trabajador_tiktok, "Abriendo TikTok…", self.terminar_tiktok)

    def iniciar_youtube(self, fuente) -> None:
        self.trabajador_youtube = TrabajadorYouTube(fuente, self.configuracion.limite(Plataforma.YOUTUBE))
        self._iniciar_trabajador(self.trabajador_youtube, "Abriendo YouTube…", self.terminar_youtube)

    def iniciar_steam(self, fuente) -> None:
        self.trabajador_steam = TrabajadorSteam(fuente, self.configuracion.limite(Plataforma.STEAM))
        self._iniciar_trabajador(self.trabajador_steam, "Consultando Steam…", self.terminar_steam)

    def iniciar_red(self, fuente) -> None:
        self.trabajador_red = TrabajadorRed(fuente, self.configuracion.limite(fuente.plataforma))
        self._iniciar_trabajador(self.trabajador_red, f"Abriendo {fuente.plataforma.value}…", self.terminar_red)

    def terminar_red(self, resultado) -> None:
        plataforma = resultado.fuente.plataforma
        self._guardar_resultado(resultado, self.configuracion.limite(plataforma), plataforma.value)

    def _iniciar_trabajador(self, trabajador, mensaje: str, al_terminar) -> None:
        self.entrada_url.setEnabled(False)
        self.boton_detectar.setEnabled(False)
        self.barra_progreso.show()
        self._mostrar_mensaje(mensaje, "normal")
        trabajador.avance.connect(self.mostrar_avance_tiktok)
        trabajador.terminado.connect(al_terminar)
        trabajador.fallo.connect(self.fallar_tiktok)
        trabajador.start()

    def mostrar_avance_tiktok(self, mensaje: str, cantidad: int) -> None:
        detalle = f" {cantidad} comentarios recibidos." if cantidad else ""
        self._mostrar_mensaje(f"{mensaje}{detalle}", "normal")

    def terminar_tiktok(self, resultado) -> None:
        self._guardar_resultado(resultado, self.configuracion.limite(Plataforma.TIKTOK), "TikTok")

    def terminar_youtube(self, resultado) -> None:
        self._guardar_resultado(resultado, self.configuracion.limite(Plataforma.YOUTUBE), "YouTube")

    def terminar_steam(self, resultado) -> None:
        self._guardar_resultado(resultado, self.configuracion.limite(Plataforma.STEAM), "Steam")

    def _guardar_resultado(self, resultado, limite: int, plataforma: str) -> None:
        if not resultado.opiniones:
            self.fallar_tiktok(f"{plataforma} no mostró comentarios directos accesibles. No se guardó una recolección vacía.")
            return
        try:
            identificador = self.repositorio.guardar_recoleccion(resultado)
        except Exception as error:
            self.fallar_tiktok(f"No se pudo guardar la recolección: {error}")
            return
        self._finalizar_espera()
        cantidad = len(resultado.opiniones)
        sustantivo = ("reseña" if cantidad == 1 else "reseñas") if plataforma == "Steam" else ("comentario" if cantidad == 1 else "comentarios")
        extraidos = "extraído" if cantidad == 1 else "extraídos"
        self._mostrar_mensaje(f"{cantidad} {sustantivo} {extraidos}.", "exito")
        self.abrir_resultados(identificador)

    def fallar_tiktok(self, mensaje: str) -> None:
        self._finalizar_espera()
        self._mostrar_mensaje(mensaje, "error")

    def _finalizar_espera(self) -> None:
        self.barra_progreso.hide()
        self.entrada_url.setEnabled(True)
        self.boton_detectar.setEnabled(True)

    def closeEvent(self, evento) -> None:
        if any(trabajador is not None and trabajador.isRunning()
               for trabajador in (self.trabajador_tiktok, self.trabajador_youtube, self.trabajador_steam, self.trabajador_red)):
            self._mostrar_mensaje("Espera a que termine la recolección antes de cerrar la ventana.", "normal")
            evento.ignore()
            return
        if (self.ventana_resultados is not None and self.ventana_resultados.trabajador_analisis is not None
                and self.ventana_resultados.trabajador_analisis.isRunning()):
            self.ventana_resultados.statusBar().showMessage("Espera a que termine el análisis antes de cerrar.")
            evento.ignore()
            return
        if (self.ventana_ajustes is not None and
                (any(trabajador.isRunning() for trabajador in self.ventana_ajustes.trabajadores.values())
                 or (self.ventana_ajustes.trabajador_azure_sql is not None
                     and self.ventana_ajustes.trabajador_azure_sql.isRunning()))):
            self.ventana_ajustes.estado.setText("Espera a que terminen las sesiones o la sincronización.")
            evento.ignore()
            return
        super().closeEvent(evento)

    def _mostrar_mensaje(self, texto: str, estado: str) -> None:
        self.mensaje.setText(texto)
        self.mensaje.setProperty("estado", estado)
        self.mensaje.style().unpolish(self.mensaje)
        self.mensaje.style().polish(self.mensaje)

    def abrir_resultados(self, identificador: int | None = None, *, mostrar_historial: bool = False) -> None:
        if self.ventana_resultados is None:
            self.ventana_resultados = VentanaResultados(self.repositorio, identificador)
            self.ventana_resultados.volver_solicitado.connect(self.volver_inicio)
            self.vistas.addWidget(self.ventana_resultados)
        else:
            self.ventana_resultados._cargar_historial(identificador)
        self.ventana_resultados.boton_historial.setChecked(mostrar_historial)
        self.vistas.setCurrentWidget(self.ventana_resultados)
        self.setMinimumSize(760, 560)
        if self.width() < 1200 or self.height() < 720:
            self.resize(max(self.width(), 1200), max(self.height(), 720))
        self.setWindowTitle("Resultados · Análisis de opiniones")

    def abrir_ajustes(self) -> None:
        if self.ventana_ajustes is None:
            self.ventana_ajustes = VentanaAjustes(self.configuracion, self.repositorio.ruta)
            self.ventana_ajustes.volver_solicitado.connect(self.volver_inicio)
            self.vistas.addWidget(self.ventana_ajustes)
        self.vistas.setCurrentWidget(self.ventana_ajustes)
        self.setMinimumSize(650, 600)
        if self.height() < 680:
            self.resize(self.width(), 680)
        self.setWindowTitle("Ajustes · Analizador de comentarios")

    def volver_inicio(self) -> None:
        if (self.ventana_ajustes is not None and self.vistas.currentWidget() is self.ventana_ajustes
                and any(trabajador.isRunning() for trabajador in self.ventana_ajustes.trabajadores.values())):
            self.ventana_ajustes.estado.setText("Cierra primero las ventanas de inicio de sesión.")
            return
        self.vistas.setCurrentWidget(self.vista_inicio)
        self.setMinimumSize(600, 520)
        self.resize(900, 580)
        self.setWindowTitle("Analizador de sentimientos")


def iniciar_aplicacion() -> int:
    aplicacion = QApplication.instance() or QApplication([])
    configuracion = ConfiguracionLocal()
    repositorio = crear_repositorio(Path(__file__).resolve().parents[1] / "data" / "historial.sqlite3", configuracion)
    ventana = VentanaPrincipal(repositorio, configuracion)
    ventana.show()
    return aplicacion.exec()
