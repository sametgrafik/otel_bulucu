"""Bütçe ve otel özelliği filtreleri."""
from . import config
from .metin import kucuk


def ozellik_var_mi(ozellik: str, metin: str, pansiyon: str = "") -> bool | None:
    """Metinde özellik geçiyor mu. Metin yoksa None (bilinmiyor)."""
    t = kucuk(f"{metin} {pansiyon}")
    if not t.strip():
        return None
    anahtarlar = config.OZELLIK_ANAHTARLARI.get(ozellik, [kucuk(ozellik)])
    return any(a in t for a in anahtarlar)


def ozellik_kontrol(secilen: list[str], metin: str, pansiyon: str = ""):
    """(karsilanan, karsilanmayan, bilinmeyen) listeleri döndürür."""
    ok, yok, bilinmez = [], [], []
    for o in secilen:
        r = ozellik_var_mi(o, metin, pansiyon)
        (bilinmez if r is None else ok if r else yok).append(o)
    return ok, yok, bilinmez


def butceye_uygun(fiyat: float | None, butce: float) -> bool:
    return fiyat is not None and fiyat <= butce
