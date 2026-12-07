from collections import Counter
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPalette
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QProgressBar,
    QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QPushButton, QHeaderView,
)

from analysis.ResumenOpiniones import contar_temas
from analysis.ServicioAnalisis import analizar_recoleccion, comparar_recoleccion
from domain.Modelos import ResultadoSentimiento
from exports.ExportadorCsv import ETIQUETAS, exportar_csv
from storage.RepositorioSqlite import RepositorioSqlite
from storage.RepositorioActual import crear_repositorio


COLORES = {
    "positive": "#187462",
    "neutral": "#526782",
    "negative": "#a33d49",
    "mixed": "#7b55a0",
    None: "#526782",
}


class TrabajadorAnalisis(QThread):
    terminado = Signal(str, int)
    fallo = Signal(str)

    def __init__(self, repositorio: RepositorioSqlite, identificador: int, accion: str):
        super().__init__()
        self.repositorio = repositorio
        self.identificador = identificador
        self.accion = accion

    def run(self) -> None:
        try:
            if self.accion == "azure":
                resultado = analizar_recoleccion(self.repositorio, self.identificador)
            else:
                resultado = comparar_recoleccion(self.repositorio, self.identificador)
        except Exception as error:
            self.fallo.emit(str(error))
        else:
            self.terminado.emit(self.accion, resultado)


class VentanaResultados(QMainWindow):
    volver_solicitado = Signal()

    def __init__(self, repositorio: RepositorioSqlite, identificador_inicial: int | None = None):
        super().__init__()
        self.repositorio = repositorio
        self.identificador_actual: int | None = None
        self.recoleccion = None
        self.analisis = None
        self.comparacion = None
        self.resultados: tuple[ResultadoSentimiento, ...] = ()
        self.trabajador_analisis = None
        self.modelo_confirmado = False
        self.setWindowTitle("Resultados · Análisis de opiniones")
        self.resize(1140, 720)
        self.setMinimumSize(800, 510)
        self.setFont(QFont("Segoe UI", 10))
        QApplication.setStyle("Fusion")
        paleta = self.palette()
        paleta.setColor(QPalette.ColorRole.Window, QColor("#f2f5fb"))
        paleta.setColor(QPalette.ColorRole.WindowText, QColor("#192a44"))
        paleta.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        paleta.setColor(QPalette.ColorRole.AlternateBase, QColor("#f7f9fd"))
        paleta.setColor(QPalette.ColorRole.Text, QColor("#192a44"))
        paleta.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
        paleta.setColor(QPalette.ColorRole.ButtonText, QColor("#192a44"))
        self.setPalette(paleta)
        self._construir_interfaz()
        self._cargar_historial(identificador_inicial)

    def _construir_interfaz(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget#fondo { background: #f2f5fb; color: #192a44; }
            QLabel { color: #192a44; background: transparent; }
            QGroupBox, QFrame#tarjeta { background: white; border: 1px solid #d9e2ef;
                border-radius: 8px; margin-top: 0; color: #192a44; }
            QGroupBox { font-weight: 600; padding: 16px 10px 10px; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; top: 6px; }
            QListWidget, QTableWidget, QLineEdit, QComboBox { background: white;
                border: 1px solid #d9e2ef; border-radius: 6px; padding: 5px; color: #192a44; }
            QScrollArea { background: #f2f5fb; border: 0; }
            QSplitter::handle { background: #d9e2ef; }
            QListWidget::item { padding: 8px; }
            QListWidget::item:selected { background: #e4eeff; color: #192a44; }
            QPushButton { background: #2557c7; color: white; border: 0;
                border-radius: 6px; padding: 9px 16px; font-weight: 600; }
            QPushButton:hover { background: #1e49ae; }
            QPushButton:focus, QLineEdit:focus, QComboBox:focus, QListWidget:focus,
                QTableWidget:focus { border: 2px solid #2557c7; }
            QHeaderView::section { background: #f7f9fd; color: #192a44;
                border: 0; border-bottom: 1px solid #d9e2ef; padding: 7px; font-weight: 600; }
            QProgressBar { border: 1px solid #d9e2ef; border-radius: 5px;
                background: #eef2f8; text-align: center; min-height: 14px; }
            QProgressBar::chunk { background: #2557c7; border-radius: 4px; }
        """)

        fondo = QWidget(objectName="fondo")
        self.setCentralWidget(fondo)
        principal = QVBoxLayout(fondo)
        principal.setContentsMargins(20, 18, 20, 18)
        principal.setSpacing(12)

        cabecera = QHBoxLayout()
        self.boton_volver = QPushButton("← Inicio")
        self.boton_volver.setAccessibleName("Volver al menú principal")
        self.boton_volver.clicked.connect(self.volver_solicitado.emit)
        cabecera.addWidget(self.boton_volver)
        titulos = QVBoxLayout()
        titulo = QLabel("Análisis de opiniones")
        titulo.setStyleSheet("font-size: 23px; font-weight: 700;")
        self.subtitulo = QLabel("Selecciona una recolección del historial")
        self.subtitulo.setStyleSheet("color: #526782;")
        self.subtitulo.setWordWrap(True)
        titulos.addWidget(titulo)
        titulos.addWidget(self.subtitulo)
        cabecera.addLayout(titulos, 1)
        self.boton_historial = QPushButton("Mostrar historial")
        self.boton_historial.setCheckable(True)
        self.boton_historial.setAccessibleName("Mostrar u ocultar historial")
        self.boton_historial.toggled.connect(self.mostrar_historial)
        cabecera.addWidget(self.boton_historial)
        principal.addLayout(cabecera)
        acciones = QHBoxLayout()
        acciones.setSpacing(10)
        acciones.addStretch()
        self.boton_analizar = QPushButton("Analizar con Azure")
        self.boton_analizar.setEnabled(False)
        self.boton_analizar.clicked.connect(self.analizar_actual)
        acciones.addWidget(self.boton_analizar)
        self.boton_comparar = QPushButton("Comparar modelo local")
        self.boton_comparar.setEnabled(False)
        self.boton_comparar.clicked.connect(self.comparar_actual)
        acciones.addWidget(self.boton_comparar)
        self.boton_exportar = QPushButton("Exportar análisis")
        self.boton_exportar.setEnabled(False)
        menu = QMenu(self)
        for extension, etiqueta in (("csv", "CSV (.csv)"), ("xlsx", "Excel (.xlsx)"), ("pdf", "Informe PDF (.pdf)")):
            accion = menu.addAction(etiqueta)
            accion.triggered.connect(lambda _, formato=extension: self._exportar(formato))
        self.boton_exportar.setMenu(menu)
        acciones.addWidget(self.boton_exportar)
        principal.addLayout(acciones)
        self.progreso_analisis = QProgressBar()
        self.progreso_analisis.setRange(0, 0)
        self.progreso_analisis.setTextVisible(False)
        self.progreso_analisis.setAccessibleName("Análisis en curso")
        self.progreso_analisis.hide()
        principal.addWidget(self.progreso_analisis)

        tarjetas = QHBoxLayout()
        self.contadores = {}
        for clave, etiqueta in (("positive", "Positivos"), ("neutral", "Neutrales"), ("negative", "Negativos"), ("mixed", "Mixtos"), (None, "Sin clasificar")):
            tarjeta = QFrame(objectName="tarjeta")
            disposicion = QVBoxLayout(tarjeta)
            disposicion.setContentsMargins(14, 9, 14, 9)
            nombre = QLabel(etiqueta)
            valor = QLabel("0")
            valor.setStyleSheet(f"color: {COLORES[clave]}; font-size: 23px; font-weight: 700;")
            disposicion.addWidget(nombre)
            disposicion.addWidget(valor)
            tarjetas.addWidget(tarjeta)
            self.contadores[clave] = valor
        principal.addLayout(tarjetas)

        self.columnas = QSplitter(Qt.Orientation.Horizontal)
        columnas = self.columnas
        principal.addWidget(columnas, 1)

        self.panel_historial = QGroupBox("Historial")
        layout_historial = QVBoxLayout(self.panel_historial)
        self.historial = QListWidget()
        self.historial.currentItemChanged.connect(self._seleccionar_recoleccion)
        layout_historial.addWidget(self.historial)
        columnas.addWidget(self.panel_historial)

        panel_opiniones = QGroupBox("Opiniones")
        layout_opiniones = QVBoxLayout(panel_opiniones)
        controles = QHBoxLayout()
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar en los comentarios")
        self.buscar.setAccessibleName("Buscar en los comentarios")
        self.buscar.textChanged.connect(self._filtrar_opiniones)
        controles.addWidget(self.buscar, 1)
        self.filtro = QComboBox()
        self.filtro.setAccessibleName("Filtrar por sentimiento")
        for clave, etiqueta in (("todos", "Todos"), ("positive", "Positivo"), ("neutral", "Neutral"), ("negative", "Negativo"), ("mixed", "Mixto"), ("sin", "Sin clasificar")):
            self.filtro.addItem(etiqueta, clave)
        self.filtro.currentIndexChanged.connect(self._filtrar_opiniones)
        controles.addWidget(self.filtro)
        layout_opiniones.addLayout(controles)
        self.tabla = QTableWidget(0, 4)
        self.tabla.verticalHeader().hide()
        self.tabla.viewport().setStyleSheet("background: #ffffff;")
        self.tabla.setHorizontalHeaderLabels(("Fecha (UTC)", "Comentario o reseña", "Azure", "Modelo local"))
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setWordWrap(True)
        layout_opiniones.addWidget(self.tabla, 1)
        self.cantidad_visible = QLabel("0 opiniones")
        self.cantidad_visible.setStyleSheet("color: #526782;")
        layout_opiniones.addWidget(self.cantidad_visible)
        columnas.addWidget(panel_opiniones)

        panel_derecho = QScrollArea()
        panel_derecho.setWidgetResizable(True)
        panel_derecho.setFrameShape(QFrame.Shape.NoFrame)
        panel_derecho.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        contenido_derecho = QWidget(objectName="panel_estadisticas")
        contenido_derecho.setStyleSheet("QWidget#panel_estadisticas { background: #f2f5fb; }")
        panel_derecho.viewport().setStyleSheet("background: #f2f5fb;")
        disposicion_derecha = QVBoxLayout(contenido_derecho)
        disposicion_derecha.setContentsMargins(0, 0, 0, 0)
        disposicion_derecha.setSpacing(12)
        distribucion = QGroupBox("Distribución de sentimientos")
        layout_distribucion = QVBoxLayout(distribucion)
        self.barras = {}
        self.porcentajes = {}
        for clave, etiqueta in (("positive", "Positivo"), ("neutral", "Neutral"), ("negative", "Negativo"), ("mixed", "Mixto")):
            fila = QHBoxLayout()
            nombre = QLabel(etiqueta)
            nombre.setMinimumWidth(74)
            barra = QProgressBar()
            barra.setRange(0, 100)
            barra.setValue(0)
            barra.setTextVisible(False)
            porcentaje = QLabel("0 %")
            porcentaje.setMinimumWidth(38)
            porcentaje.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            fila.addWidget(nombre)
            fila.addWidget(barra, 1)
            fila.addWidget(porcentaje)
            layout_distribucion.addLayout(fila)
            self.barras[clave] = barra
            self.porcentajes[clave] = porcentaje
        disposicion_derecha.addWidget(distribucion)
        temas = QGroupBox("Temas frecuentes")
        layout_temas = QVBoxLayout(temas)
        self.texto_temas = QLabel("Sin análisis guardado")
        self.texto_temas.setWordWrap(True)
        self.texto_temas.setTextFormat(Qt.TextFormat.RichText)
        layout_temas.addWidget(self.texto_temas)
        disposicion_derecha.addWidget(temas)
        comparacion = QGroupBox("Comparación local")
        layout_comparacion = QVBoxLayout(comparacion)
        self.texto_comparacion = QLabel("Sin comparación guardada")
        self.texto_comparacion.setWordWrap(True)
        layout_comparacion.addWidget(self.texto_comparacion)
        disposicion_derecha.addWidget(comparacion)
        disposicion_derecha.addStretch()
        panel_derecho.setWidget(contenido_derecho)
        columnas.addWidget(panel_derecho)
        columnas.setSizes([205, 605, 300])
        self.panel_historial.hide()
        self.statusBar().showMessage("Listo")

    def mostrar_historial(self, mostrar: bool) -> None:
        self.panel_historial.setVisible(mostrar)
        self.boton_historial.setText("Ocultar historial" if mostrar else "Mostrar historial")

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        if hasattr(self, "columnas"):
            orientacion = (Qt.Orientation.Vertical if self.width() < 900
                           else Qt.Orientation.Horizontal)
            if self.columnas.orientation() != orientacion:
                self.columnas.setOrientation(orientacion)
                self.columnas.setSizes([220, 460, 250] if orientacion == Qt.Orientation.Horizontal
                                      else [160, 360, 240])

    def _cargar_historial(self, identificador_inicial: int | None = None) -> None:
        self.historial.clear()
        try:
            entradas = self.repositorio.listar_historial()
        except OSError as error:
            QMessageBox.critical(self, "Historial", f"No se pudo abrir el historial: {error}")
            return
        for entrada in entradas:
            elemento = QListWidgetItem(
                f"#{entrada.identificador} · {entrada.plataforma.value}\n{entrada.titulo} ({entrada.cantidad})"
            )
            elemento.setData(Qt.ItemDataRole.UserRole, entrada.identificador)
            self.historial.addItem(elemento)
        if entradas:
            indice = next((i for i, entrada in enumerate(entradas)
                           if entrada.identificador == identificador_inicial), 0)
            self.historial.setCurrentRow(indice)
        else:
            self.subtitulo.setText("El historial está vacío")

    def _seleccionar_recoleccion(self, actual: QListWidgetItem | None, anterior: QListWidgetItem | None) -> None:
        if actual is None:
            return
        identificador = actual.data(Qt.ItemDataRole.UserRole)
        try:
            recoleccion = self.repositorio.obtener_recoleccion(identificador)
            analisis = self.repositorio.obtener_ultimo_analisis(identificador, recoleccion)
            comparacion = self.repositorio.obtener_ultima_comparacion(analisis) if analisis else None
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Resultados", f"No se pudo abrir la recolección: {error}")
            return
        self.identificador_actual = identificador
        self.recoleccion = recoleccion
        self.analisis = analisis
        self.comparacion = comparacion
        self.resultados = (
            analisis.resultados if analisis is not None
            else tuple(ResultadoSentimiento(opinion) for opinion in recoleccion.opiniones)
        )
        self.subtitulo.setText(
            f"{recoleccion.fuente.plataforma.value} · {recoleccion.titulo} · "
            f"{len(recoleccion.opiniones)} opiniones" + (" · Sin análisis" if analisis is None else "")
        )
        self.boton_exportar.setEnabled(analisis is not None)
        self.boton_analizar.setEnabled(True)
        self.boton_comparar.setEnabled(analisis is not None)
        self._actualizar_resumen()
        self._filtrar_opiniones()

    def _actualizar_resumen(self) -> None:
        conteos = Counter(resultado.sentimiento for resultado in self.resultados)
        total = len(self.resultados)
        for clave, valor in self.contadores.items():
            valor.setText(str(conteos[clave]))
        for clave, barra in self.barras.items():
            porcentaje = round(100 * conteos[clave] / total) if total else 0
            barra.setValue(porcentaje)
            self.porcentajes[clave].setText(f"{porcentaje} %")
        if self.analisis is None:
            self.texto_temas.setText("Analiza esta recolección para ver temas.")
            self.texto_comparacion.setText("Analiza esta recolección antes de comparar modelos.")
            return
        if self.comparacion is None:
            self.texto_comparacion.setText("No hay comparación local guardada.")
        else:
            comparables = [resultado for resultado in self.comparacion.resultados if resultado.coincide is not None]
            coincidencias = sum(resultado.coincide for resultado in comparables)
            self.texto_comparacion.setText(
                f"{self.comparacion.modelo}: {coincidencias} de {len(comparables)} opiniones comparables "
                "coinciden con Azure."
            )
        temas = contar_temas(self.resultados)
        if temas:
            mayor = max(temas.values())
            colores = ("#2557c7", "#187462", "#526782", "#7b55a0", "#a33d49")
            palabras = []
            for indice, (tema, cantidad) in enumerate(temas.most_common(8)):
                tamano = 14 + round(10 * cantidad / mayor)
                palabras.append(
                    f'<span style="font-size:{tamano}px;color:{colores[indice % len(colores)]};'
                    f'font-weight:600">{escape(tema)} ({cantidad})</span>'
                )
            self.texto_temas.setText(" &nbsp; ".join(palabras))
        elif any(resultado.frases_clave is not None for resultado in self.resultados):
            self.texto_temas.setText("No se detectaron frases clave.")
        else:
            self.texto_temas.setText("Este análisis no tiene frases clave guardadas.")
    def _filtrar_opiniones(self, _=None) -> None:
        consulta = self.buscar.text().casefold().strip()
        filtro = self.filtro.currentData()
        visibles = [
            (indice, resultado) for indice, resultado in enumerate(self.resultados)
            if consulta in resultado.opinion.texto.casefold()
            and (filtro == "todos" or resultado.sentimiento == filtro
                 or (filtro == "sin" and resultado.sentimiento is None))
        ]
        self.tabla.setRowCount(len(visibles))
        for fila, (indice, resultado) in enumerate(visibles):
            fecha = resultado.opinion.fecha_publicacion
            local = (self.comparacion.resultados[indice]
                     if self.comparacion is not None and indice < len(self.comparacion.resultados)
                     else None)
            valores = (
                fecha.strftime("%Y-%m-%d") if fecha else "—",
                resultado.opinion.texto,
                ETIQUETAS.get(resultado.sentimiento, "Sin clasificar"),
                (f"{ETIQUETAS.get(local.sentimiento_local, local.sentimiento_local)} · "
                 f"{local.confianza:.0%}" if local else "—"),
            )
            for columna, valor in enumerate(valores):
                celda = QTableWidgetItem(valor)
                if columna == 2:
                    celda.setForeground(QColor(COLORES[resultado.sentimiento]))
                self.tabla.setItem(fila, columna, celda)
        self.tabla.resizeRowsToContents()
        self.cantidad_visible.setText(f"Mostrando {len(visibles)} de {len(self.resultados)} opiniones")

    def _exportar(self, extension: str) -> None:
        if self.analisis is None or self.recoleccion is None or self.identificador_actual is None:
            return
        sugerida = self.repositorio.ruta.parent / "exports" / (
            f"Recoleccion{self.identificador_actual}Analisis{self.analisis.identificador}.{extension}"
        )
        nombres = {"csv": "CSV", "xlsx": "Excel", "pdf": "PDF"}
        if extension not in nombres:
            return
        seleccion, _ = QFileDialog.getSaveFileName(
            self, f"Guardar {nombres[extension]}", str(sugerida),
            f"{nombres[extension]} (*.{extension})",
        )
        if not seleccion:
            return
        ruta = Path(seleccion)
        if ruta.suffix.casefold() != f".{extension}":
            ruta = ruta.with_suffix(f".{extension}")
        if ruta.exists():
            QMessageBox.warning(self, "Exportación", f"El archivo ya existe. Elige otro nombre:\n{ruta}")
            return
        try:
            if extension == "csv":
                exportar_csv(self.analisis, ruta)
            elif extension == "xlsx":
                from exports.ExportadorExcel import exportar_excel
                exportar_excel(self.analisis, self.recoleccion, ruta)
            else:
                from exports.ExportadorPdf import exportar_pdf
                exportar_pdf(self.analisis, self.recoleccion, ruta)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Exportación", f"No se pudo crear el archivo: {error}")
            return
        self.statusBar().showMessage(f"{nombres[extension]} guardado en {ruta}", 15000)
        self._mostrar_exportacion_completada(ruta, nombres[extension])

    def _mostrar_exportacion_completada(self, ruta: Path, formato: str) -> None:
        dialogo = QDialog(self)
        dialogo.setObjectName("confirmacion_exportacion")
        dialogo.setWindowTitle("Exportación completada")
        dialogo.setMinimumWidth(520)
        contenido = QVBoxLayout(dialogo)
        contenido.setContentsMargins(26, 24, 26, 24)
        contenido.setSpacing(12)

        titulo = QLabel("Archivo guardado")
        titulo.setObjectName("titulo_confirmacion")
        contenido.addWidget(titulo)
        descripcion = QLabel(f"Tu archivo {formato} está listo.")
        contenido.addWidget(descripcion)
        etiqueta_ruta = QLabel("Ubicación")
        etiqueta_ruta.setObjectName("etiqueta_confirmacion")
        contenido.addWidget(etiqueta_ruta)
        campo_ruta = QLineEdit(str(ruta))
        campo_ruta.setReadOnly(True)
        campo_ruta.setAccessibleName("Ruta del archivo exportado")
        campo_ruta.setToolTip(str(ruta))
        contenido.addWidget(campo_ruta)

        acciones = QHBoxLayout()
        acciones.setSpacing(10)
        copiar = QPushButton("Copiar ruta")
        copiar.clicked.connect(lambda: QApplication.clipboard().setText(str(ruta)))
        acciones.addWidget(copiar)
        acciones.addStretch()
        abrir = QPushButton("Abrir carpeta")
        abrir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ruta.parent))))
        acciones.addWidget(abrir)
        cerrar = QPushButton("Cerrar")
        cerrar.clicked.connect(dialogo.accept)
        acciones.addWidget(cerrar)
        contenido.addLayout(acciones)
        dialogo.setStyleSheet("""
            QDialog#confirmacion_exportacion { background: #f8fafc; color: #172554; }
            QDialog#confirmacion_exportacion QLabel { color: #334155; font-size: 14px; }
            QDialog#confirmacion_exportacion QLabel#titulo_confirmacion {
                color: #166534; font-size: 22px; font-weight: 700; }
            QDialog#confirmacion_exportacion QLabel#etiqueta_confirmacion {
                color: #172554; font-weight: 700; }
            QDialog#confirmacion_exportacion QLineEdit { background: #ffffff; color: #172554;
                border: 1px solid #94a3b8; border-radius: 7px; padding: 10px; }
            QDialog#confirmacion_exportacion QPushButton { background: #1e40af; color: white;
                border: 0; border-radius: 7px; padding: 9px 14px; min-height: 34px; }
            QDialog#confirmacion_exportacion QPushButton:hover { background: #1e3a8a; }
            QDialog#confirmacion_exportacion QPushButton:focus { border: 2px solid #d97706; }
        """)
        dialogo.exec()

    def analizar_actual(self) -> None:
        self._iniciar_tarea("azure")

    def comparar_actual(self) -> None:
        if not self.modelo_confirmado:
            respuesta = QMessageBox.question(
                self, "Modelo local",
                "La primera comparación puede descargar el modelo CardiffNLP y tardar varios minutos. ¿Continuar?",
            )
            if respuesta != QMessageBox.StandardButton.Yes:
                return
            self.modelo_confirmado = True
        self._iniciar_tarea("local")

    def _iniciar_tarea(self, accion: str) -> None:
        if self.identificador_actual is None or (self.trabajador_analisis and self.trabajador_analisis.isRunning()):
            return
        self.boton_analizar.setEnabled(False)
        self.boton_comparar.setEnabled(False)
        self.boton_exportar.setEnabled(False)
        self.progreso_analisis.show()
        self.statusBar().showMessage("Analizando con Azure…" if accion == "azure" else "Comparando con el modelo local…")
        self.trabajador_analisis = TrabajadorAnalisis(self.repositorio, self.identificador_actual, accion)
        self.trabajador_analisis.terminado.connect(self._terminar_tarea)
        self.trabajador_analisis.fallo.connect(self._fallar_tarea)
        self.trabajador_analisis.start()

    def _terminar_tarea(self, accion: str, identificador: int) -> None:
        self.progreso_analisis.hide()
        self._seleccionar_recoleccion(self.historial.currentItem(), None)
        nombre = "Análisis Azure" if accion == "azure" else "Comparación local"
        self.statusBar().showMessage(f"{nombre} guardado como #{identificador}.", 15000)

    def _fallar_tarea(self, mensaje: str) -> None:
        self.progreso_analisis.hide()
        self.boton_analizar.setEnabled(self.recoleccion is not None)
        self.boton_comparar.setEnabled(self.analisis is not None)
        self.boton_exportar.setEnabled(self.analisis is not None)
        self.statusBar().showMessage(mensaje, 15000)
        QMessageBox.warning(self, "Análisis", mensaje)

    def closeEvent(self, evento) -> None:
        if self.trabajador_analisis is not None and self.trabajador_analisis.isRunning():
            self.statusBar().showMessage("Espera a que termine el análisis antes de cerrar.")
            evento.ignore()
            return
        super().closeEvent(evento)


def iniciar_resultados(ruta_historial: Path) -> int:
    aplicacion = QApplication.instance() or QApplication([])
    ventana = VentanaResultados(crear_repositorio(ruta_historial))
    ventana.volver_solicitado.connect(ventana.close)
    ventana.show()
    return aplicacion.exec()
