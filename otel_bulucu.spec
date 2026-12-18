# PyInstaller tanımı. Windows'ta çalıştırın: pyinstaller otel_bulucu.spec
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], ["lxml.etree", "lxml._elementpath", "bs4"]
for paket in ("playwright",):
    d, b, h = collect_all(paket)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(["baslat.py"], pathex=["."], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             excludes=["pytest", "tkinter"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="OtelBuluciAI", console=False, icon=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="OtelBuluciAI")
