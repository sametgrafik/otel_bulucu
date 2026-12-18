"""Türkçe metin yardımcıları."""
import re
import unicodedata

_TR = str.maketrans({"İ": "i", "I": "ı", "Ş": "ş", "Ğ": "ğ", "Ü": "ü", "Ö": "ö", "Ç": "ç"})


def kucuk(s: str) -> str:
    return (s or "").translate(_TR).lower()


def sade(s: str) -> str:
    """Aksan ve noktalama kaldırılmış, karşılaştırma için sade metin."""
    s = kucuk(s)
    s = s.replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


GURULTU = {"hotel", "otel", "resort", "spa", "the", "&", "and", "ve", "by", "club", "beach", "suites",
           "suite", "residence", "thalasso", "wellness", "convention", "center", "tatil", "koyu", "village",
           "premium", "collection", "boutique", "holiday", "holidays", "hotels"}


def otel_norm(ad: str) -> str:
    """Aynı otelin farklı sitelerdeki yazımlarını eşleştirmek için sade ad."""
    parcalar = [p for p in sade(ad).split() if p not in GURULTU]
    if not parcalar:
        parcalar = sade(ad).split()
    return " ".join(parcalar)


def fiyat_ayikla(metin: str):
    """'52.499 TL', '52.499,50 ₺', 'TL 1.200' gibi metinden sayıyı çıkarır. Bulamazsa None."""
    if not metin:
        return None
    m = re.search(r"(\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)", metin)
    if not m:
        return None
    s = m.group(1).replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def pansiyon_norm(metin: str) -> str:
    t = kucuk(metin)
    if "ultra" in t:
        return "Ultra Her Şey Dahil"
    if "alkollü" in t and ("dahil" in t or "inclusive" in t):
        return "Alkollü Her Şey Dahil"
    if "her şey dahil" in t or "herşey dahil" in t or "all inclusive" in t or "hdd" in t:
        return "Her Şey Dahil"
    if "tam pansiyon" in t or "full board" in t:
        return "Tam Pansiyon"
    if "yarım pansiyon" in t or "half board" in t:
        return "Yarım Pansiyon"
    if "oda kahvaltı" in t or "kahvaltı dahil" in t or "bed and breakfast" in t or "breakfast" in t:
        return "Oda Kahvaltı"
    if "sadece oda" in t or "room only" in t:
        return "Sadece Oda"
    return (metin or "").strip()
