import os
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from password_locker import __version__, theme
from password_locker.window import ICON, Window


def data_dir():
    """Where the locker lives. PASSWORD_LOCKER_HOME overrides it, e.g. for a USB drive."""
    custom = os.environ.get("PASSWORD_LOCKER_HOME")
    if custom:
        return Path(custom)
    return Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)) / "Password Locker"


def make_app():
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Password Locker")
    app.setOrganizationName("Password Locker")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(ICON)))
    app.setStyle("Fusion")
    palette = QPalette(QColor(theme.PANEL2), QColor(theme.BG))
    palette.setColor(QPalette.PlaceholderText, QColor(theme.MUTED))
    app.setPalette(palette)
    app.setStyleSheet(theme.STYLE)
    return app


def main():
    app = make_app()
    folder = data_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        QMessageBox.critical(None, "Password Locker", f"Can't use the folder {folder}: {e.strerror or e}")
        return 1
    # Two copies writing the same locker would overwrite each other's changes.
    running = QLockFile(str(folder / "running.lock"))
    running.setStaleLockTime(0)
    if not running.tryLock(100):
        QMessageBox.information(None, "Password Locker", "Password Locker is already open.")
        return 0
    window = Window(folder / "locker.json")
    window.show()
    if "--smoke-test" in sys.argv:  # used by the build to check that a packaged app starts
        app.processEvents()
        return 0
    return app.exec()
