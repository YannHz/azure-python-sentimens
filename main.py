from sys import stdout
from sys import argv

from ui.ConsolaTemporal import iniciar_consola


if __name__ == "__main__":
    if hasattr(stdout, "reconfigure"):
        stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) == 1:
        from ui.VentanaPrincipal import iniciar_aplicacion

        raise SystemExit(iniciar_aplicacion())
    raise SystemExit(iniciar_consola())
