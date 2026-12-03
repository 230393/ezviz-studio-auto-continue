"""EZVIZ Auto Continue V4 - entry point. Run with a normal double-click."""
import sys, logging
from pathlib import Path

HOME = Path.home()
LOG = HOME / "EZVIZ_Auto_Continue_V4.log"
STATE = HOME / "EZVIZ_Auto_Continue_V4_state.json"
DIAG = HOME / "EZVIZ_V4_diagnostics.txt"

def main():
    logging.basicConfig(filename=str(LOG), level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s | %(levelname)s | %(message)s")
    from ezviz_continue import winapi as W
    W.set_dpi_aware()
    from ezviz_continue.engine import Engine
    from ezviz_continue.env_win import WinEnv
    from ezviz_continue import diagnostics
    from ezviz_continue.ui import App

    app = App(
        engine_factory=lambda cb: Engine(WinEnv(), cb, str(STATE)),
        diagnose=lambda: diagnostics.run(str(DIAG)),
        relaunch_admin=lambda: W.relaunch_elevated("--autostart"),
        is_admin=W.self_is_admin(),
        log_path=str(LOG),
    )
    if "--autostart" in sys.argv:
        app.autostart()
    app.run()

if __name__ == "__main__":
    main()
