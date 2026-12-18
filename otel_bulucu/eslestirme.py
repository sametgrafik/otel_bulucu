"""Aynı oteli farklı sitelerde eşleştirme ve teklif karşılaştırma."""
from difflib import SequenceMatcher
from collections import defaultdict

from .metin import otel_norm, pansiyon_norm


def benzerlik(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / max(1, len(ta | tb))
    sm = SequenceMatcher(None, a, b).ratio()
    return max(sm, jac) if (ta <= tb or tb <= ta) and min(len(ta), len(tb)) >= 1 and len(a) >= 5 and len(b) >= 5 else (sm * 0.6 + jac * 0.4)


def otelleri_grupla(teklifler: list[dict], esik: float = 0.86) -> dict[str, list[dict]]:
    """Teklifleri benzer otel adlarına göre gruplar. Anahtar: grubun ana (ilk görülen) sade adı."""
    gruplar: dict[str, list[dict]] = {}
    for t in teklifler:
        ad = t.get("norm_ad") or otel_norm(t["otel_adi"])
        hedef = None
        if ad in gruplar:
            hedef = ad
        else:
            en_iyi = 0.0
            for g in gruplar:
                # farklı şehir/bölgedeki aynı isimli oteller karışmasın
                sk = gruplar[g][0].get("sehir") or gruplar[g][0].get("bolge")
                tk = t.get("sehir") or t.get("bolge")
                if sk and tk and sk != tk:
                    continue
                s = benzerlik(ad, g)
                if s > en_iyi:
                    en_iyi, hedef = s, g
            if en_iyi < esik:
                hedef = None
        if hedef is None:
            hedef = ad
            gruplar[hedef] = []
        gruplar[hedef].append(t)
    return gruplar


def kosul_anahtari(t: dict) -> str:
    """Karşılaştırılabilir teklifler için aynı pansiyon türü gerekir."""
    return pansiyon_norm(t.get("pansiyon", "")) or "?"


def en_ucuz_teklifler(grup: list[dict]):
    """Bir otelin tekliflerini pansiyon türüne göre ayırır; her türde en ucuz geçerli teklifi bulur.

    Farklı pansiyon türleri aynı teklifmiş gibi karşılaştırılmaz.
    Dönen: {pansiyon: {"en_ucuz": teklif, "hepsi": [teklifler (ucuzdan pahalıya)]}}
    """
    turler = defaultdict(list)
    for t in grup:
        if t.get("fiyat") and t["fiyat"] > 0:
            turler[kosul_anahtari(t)].append(t)
    sonuc = {}
    for tur, liste in turler.items():
        liste = sorted(liste, key=lambda x: x["fiyat"])
        sonuc[tur] = {"en_ucuz": liste[0], "hepsi": liste}
    return sonuc
