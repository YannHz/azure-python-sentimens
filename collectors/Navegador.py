from pathlib import Path


def abrir_navegador(motor, *, visible: bool = False):
    opciones = {"headless": not visible}
    if not Path(motor.chromium.executable_path).is_file():
        opciones["channel"] = "chrome"
    return motor.chromium.launch(**opciones)


def abrir_contexto_perfil(motor, ruta_perfil: Path, *, visible: bool, silenciar: bool = False):
    ruta_perfil.mkdir(parents=True, exist_ok=True)
    opciones = {"headless": not visible, "locale": "en-US"}
    if silenciar:
        opciones["args"] = ["--mute-audio"]
    if not Path(motor.chromium.executable_path).is_file():
        opciones["channel"] = "chrome"
    return motor.chromium.launch_persistent_context(str(ruta_perfil), **opciones)


def abrir_contexto_visible(motor, ruta_perfil: Path):
    return abrir_contexto_perfil(motor, ruta_perfil, visible=True)
