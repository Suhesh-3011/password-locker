# Build a stand-alone app:  pyinstaller packaging/password-locker.spec
import sys
from pathlib import Path

root = Path(SPECPATH).parent
sys.path.insert(0, str(root))
from password_locker import __version__

icon = str(root / "password_locker" / "assets" / "icon.png")
mac = sys.platform == "darwin"

a = Analysis(
    [str(root / "packaging" / "start.py")],
    pathex=[str(root)],
    datas=[(str(root / "password_locker" / "assets"), "password_locker/assets")],
    excludes=["tkinter", "PIL"],
)
pyz = PYZ(a.pure)
options = dict(name="Password Locker" if sys.platform != "linux" else "password-locker", console=False, icon=icon)
if mac:
    exe = EXE(pyz, a.scripts, exclude_binaries=True, **options)
    app = BUNDLE(
        COLLECT(exe, a.binaries, a.datas, name="Password Locker"),
        name="Password Locker.app", icon=icon, version=__version__, bundle_identifier="app.passwordlocker.desktop",
    )
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, **options)
