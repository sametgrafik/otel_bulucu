"""Playwright ile gerçek (görünür) tarayıcı yönetimi."""
import os
import random
import time

# Tarayıcıyı paketin içinden kullan (EXE içine gömülü). Geliştirme ortamında varsayılan konum kullanılır.
if os.environ.get("OTEL_BULUCU_PAKETLI") == "1":
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")

from playwright.sync_api import sync_playwright  # noqa: E402


class Tarayici:
    def __init__(self, gorunur: bool = True):
        self.gorunur = gorunur
        self._p = None
        self.browser = None
        self.ctx = None
        self.sayfa = None

    def ac(self):
        self._p = sync_playwright().start()
        self.browser = self._p.chromium.launch(headless=not self.gorunur, args=["--start-maximized"])
        self.ctx = self.browser.new_context(
            locale="tr-TR", timezone_id="Europe/Istanbul", viewport={"width": 1366, "height": 850},
            extra_http_headers={"Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5"})
        self.sayfa = self.ctx.new_page()
        self.sayfa.set_default_timeout(25000)
        return self

    def kapat(self):
        for n in ("ctx", "browser"):
            try:
                getattr(self, n).close()
            except Exception:
                pass
        try:
            self._p.stop()
        except Exception:
            pass

    def __enter__(self):
        return self.ac()

    def __exit__(self, *a):
        self.kapat()

    # ---- yardımcılar
    def git(self, url: str):
        """Sayfayı açar. (HTTP durum kodu, html) döndürür."""
        yanit = self.sayfa.goto(url, wait_until="domcontentloaded", timeout=45000)
        self.bekle_yuklensin()
        return (yanit.status if yanit else None), self.sayfa.content()

    def bekle_yuklensin(self, sn: float = 3.0):
        try:
            self.sayfa.wait_for_load_state("networkidle", timeout=12000)
        except Exception:
            pass
        time.sleep(sn + random.random())

    def cerez_kapat(self):
        for ad in ("Kabul Et", "Tümünü Kabul Et", "Kabul et", "Anladım", "Tamam", "Accept", "Kapat"):
            try:
                b = self.sayfa.get_by_role("button", name=ad, exact=True)
                if b.count() and b.first.is_visible():
                    b.first.click(timeout=1500)
                    time.sleep(0.5)
                    return
            except Exception:
                continue

    def kaydir_yukle(self, tur: int = 6):
        for _ in range(tur):
            try:
                self.sayfa.mouse.wheel(0, 2500)
            except Exception:
                pass
            time.sleep(1.0 + random.random() * 0.5)

    def daha_fazla_tikla(self) -> bool:
        """'Daha fazla göster' / 'Sonraki' gibi düğmeye bas. Basılırsa True."""
        adlar = ["Daha Fazla Göster", "Daha fazla göster", "Daha Fazla Otel Göster", "Daha fazla yükle",
                 "Sonuçları Daha Fazla Göster", "Daha Fazla Yükle", "Sonraki", "Sonraki Sayfa", "Next", "Load more results"]
        for ad in adlar:
            try:
                for loc in (self.sayfa.get_by_role("button", name=ad), self.sayfa.get_by_role("link", name=ad)):
                    if loc.count() and loc.first.is_visible() and loc.first.is_enabled():
                        loc.first.scroll_into_view_if_needed(timeout=3000)
                        loc.first.click(timeout=4000)
                        self.bekle_yuklensin(2.0)
                        return True
            except Exception:
                continue
        return False
