"""İsteğe bağlı yerel yapay zekâ (Ollama). Çalışmazsa program kural tabanlı analizle devam eder."""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from . import config

ADRES = os.environ.get("OLLAMA_ADRES", "http://127.0.0.1:11434")
MODEL = os.environ.get("OTEL_BULUCU_MODEL", "qwen2.5:7b")
OLLAMA_ZIP = "https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip"


def calisiyor_mu(zaman_asimi=2) -> bool:
    try:
        with urllib.request.urlopen(ADRES + "/api/tags", timeout=zaman_asimi) as r:
            return r.status == 200
    except Exception:
        return False


def model_var_mi() -> bool:
    try:
        with urllib.request.urlopen(ADRES + "/api/tags", timeout=3) as r:
            veri = json.load(r)
        return any(m.get("name", "").startswith(MODEL.split(":")[0]) and MODEL in m.get("name", "") for m in veri.get("models", []))
    except Exception:
        return False


def kullanilabilir() -> bool:
    return calisiyor_mu() and model_var_mi()


def sor(istek: str, sistem: str = "", zaman_asimi=240) -> str | None:
    govde = json.dumps({"model": MODEL, "prompt": istek, "system": sistem, "stream": False,
                        "options": {"temperature": 0.1, "num_ctx": 6144}}).encode()
    req = urllib.request.Request(ADRES + "/api/generate", data=govde, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            return json.load(r).get("response", "").strip() or None
    except Exception:
        return None


SISTEM = ("Sen bir otel yorum analizcisisin. SADECE verilen gerçek müşteri yorumlarına dayan. "
          "Yorumlarda olmayan hiçbir bilgiyi ekleme, tahmin yapma, uydurma. Türkçe, kısa ve sade yaz. "
          "Yalnızca geçerli JSON döndür.")


def yorum_ozetle(otel: str, yorumlar: list[str]) -> dict | None:
    """Yerel modelle yorum özeti. Başarısız olursa None (kural tabanlı sonuç kullanılır)."""
    if not yorumlar or not kullanilabilir():
        return None
    metin = "\n".join(f"- {y[:400]}" for y in yorumlar[:25])
    istek = (f"Otel: {otel}\nYorumlar:\n{metin}\n\n"
             'Şu JSON biçiminde yanıtla: {"olumlu": "...", "olumsuz": "...", "aile": "...", "genel": "..."}. '
             "Her alan en fazla 2 cümle. Yorumlarda bilgi yoksa 'yorumlarda bilgi yok' yaz.")
    ham = sor(istek, SISTEM)
    if not ham:
        return None
    try:
        bas, son = ham.index("{"), ham.rindex("}") + 1
        v = json.loads(ham[bas:son])
        return {k: str(v.get(k, "")).strip() for k in ("olumlu", "olumsuz", "aile", "genel")}
    except Exception:
        return None


# ---- İlk açılışta otomatik hazırlık (Windows)
_ollama_proc = None


def _ollama_exe() -> Path:
    return config.veri_klasoru() / "ollama" / "ollama.exe"


def _indir(url: str, hedef: Path, ilerleme):
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as r, open(hedef, "wb") as f:
        toplam = int(r.headers.get("Content-Length") or 0)
        alinan = 0
        while True:
            parca = r.read(1 << 20)
            if not parca:
                break
            f.write(parca)
            alinan += len(parca)
            if toplam:
                ilerleme(f"Yapay zekâ bileşeni indiriliyor: %{alinan * 100 // toplam}")


def hazirla(ilerleme=lambda m: None) -> bool:
    """Ollama'yı indirir, başlatır ve modeli çeker. Başarısızlıkta False (program yine de çalışır)."""
    global _ollama_proc
    try:
        if not calisiyor_mu():
            exe = _ollama_exe()
            if not exe.exists():
                if sys.platform != "win32":
                    ilerleme("Yapay zekâ otomatik kurulumu yalnızca Windows'ta desteklenir.")
                    return False
                zip_yol = exe.parent / "ollama.zip"
                _indir(OLLAMA_ZIP, zip_yol, ilerleme)
                with zipfile.ZipFile(zip_yol) as z:
                    z.extractall(exe.parent)
                zip_yol.unlink(missing_ok=True)
            bayrak = 0x08000000 if sys.platform == "win32" else 0  # pencere açma
            _ollama_proc = subprocess.Popen([str(exe), "serve"], creationflags=bayrak,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(30):
                if calisiyor_mu():
                    break
                time.sleep(1)
        if not calisiyor_mu():
            ilerleme("Yapay zekâ servisi başlatılamadı. Program kural tabanlı analizle çalışacak.")
            return False
        if not model_var_mi():
            ilerleme(f"Yapay zekâ modeli indiriliyor ({MODEL}, birkaç GB, bir kez yapılır)...")
            govde = json.dumps({"name": MODEL, "stream": True}).encode()
            req = urllib.request.Request(ADRES + "/api/pull", data=govde, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3600) as r:
                for satir in r:
                    try:
                        d = json.loads(satir)
                        if d.get("total") and d.get("completed"):
                            ilerleme(f"Model indiriliyor: %{d['completed'] * 100 // d['total']}")
                    except Exception:
                        pass
        ok = model_var_mi()
        ilerleme("Yapay zekâ hazır." if ok else "Yapay zekâ modeli hazırlanamadı.")
        return ok
    except Exception as e:  # ağ yok, disk dolu vb.
        ilerleme(f"Yapay zekâ hazırlanamadı ({e}). Program kural tabanlı analizle çalışacak.")
        return False


def arka_planda_hazirla(ilerleme):
    t = threading.Thread(target=hazirla, args=(ilerleme,), daemon=True)
    t.start()
    return t
