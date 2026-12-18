"""Kayıtlı tekliflerden filtreleme, karşılaştırma, yorum analizi ve sıralama sonucu üretir."""
from datetime import date

from . import eslestirme, filtre, siralama, yorum_analiz
from .metin import pansiyon_norm


def gece_sayisi(ayarlar: dict) -> int:
    return max(1, (date.fromisoformat(ayarlar["cikis"]) - date.fromisoformat(ayarlar["giris"])).days)


def sonuclari_hesapla(db, aid: int, yorum_analizi_yap: bool = True) -> dict:
    ar = db.arastirma(aid)
    ayarlar = ar["ayarlar"]
    butce = float(ayarlar["butce"])
    secilen = ayarlar.get("ozellikler", [])
    teklifler = [t for t in db.teklifler(aid) if t.get("fiyat")]
    gruplar = eslestirme.otelleri_grupla(teklifler)
    analizler = db.analizler(aid)

    uygun, elenen_butce, elenen_ozellik = [], [], []
    for ana_ad, grup in gruplar.items():
        turler = eslestirme.en_ucuz_teklifler(grup)
        if not turler:
            continue
        # özellik kontrolü: tüm tekliflerin metinleri + pansiyon türleri birlikte
        metin = " ".join(t.get("ozellik_metni", "") for t in grup)
        pansiyonlar = " ".join(turler.keys())
        ok, yok, bilinmez = filtre.ozellik_kontrol(secilen, metin, pansiyonlar)
        # bütçeye uyan en ucuz teklif (seçilen pansiyon koşulunu sağlayanlar tercih edilir)
        adaylar = []
        for tur, d in turler.items():
            t = d["en_ucuz"]
            adaylar.append((t["fiyat"], tur, d))
        adaylar.sort(key=lambda x: x[0])
        fiyat_min, tur_min, d_min = adaylar[0]
        otel = {
            "ad": grup[0]["otel_adi"],
            "norm_ad": ana_ad, "bolge": grup[0].get("bolge", ""), "sehir": grup[0].get("sehir", ""),
            "turler": turler, "tum_teklifler": grup,
            "ozellik_ok": ok, "ozellik_yok": yok, "ozellik_bilinmez": bilinmez,
        }
        if yok:
            otel["eleme_nedeni"] = "Seçilen özellikler bulunamadı: " + ", ".join(yok)
            elenen_ozellik.append(otel)
            continue
        if fiyat_min > butce:
            otel["eleme_nedeni"] = f"Bütçeyi aşıyor (en ucuz {fiyat_min:,.0f} TL > {butce:,.0f} TL)"
            otel["en_ucuz"] = d_min["en_ucuz"]
            elenen_butce.append(otel)
            continue
        otel["en_ucuz"] = d_min["en_ucuz"]
        otel["en_ucuz_tur"] = tur_min
        otel["fiyatlar_diger"] = _diger_fiyatlar(turler, tur_min)
        otel["dogrulandi"] = bool(d_min["en_ucuz"].get("dogrulandi"))
        uygun.append(otel)

    # yorum analizi
    for o in uygun:
        a = analizler.get(o["norm_ad"])
        if a is None and yorum_analizi_yap:
            yy = db.yorumlar(aid, o["norm_ad"])
            a = yorum_analiz.analiz_et(yy)
        elif a is None:
            a = yorum_analiz.analiz_et([])
        o["analiz"] = a

    # sıralama
    aile = int(ayarlar.get("cocuk", 0)) > 0
    for o in uygun:
        oran = len(o["ozellik_ok"]) / len(secilen) if secilen else 1.0
        # bilinmeyen özellikler yarım sayılır
        if secilen:
            oran = (len(o["ozellik_ok"]) + 0.5 * len(o["ozellik_bilinmez"])) / len(secilen)
        puan, parcalar = siralama.puanla(o["en_ucuz"]["fiyat"], butce, o["analiz"].get("skor"), oran,
                                         o["analiz"].get("yorum_sayisi", 0), aile)
        o["puan"], o["puan_parcalari"] = puan, parcalar
        o["neden"] = _neden(o, butce)
    uygun.sort(key=lambda x: -x["puan"])
    for i, o in enumerate(uygun, 1):
        o["sira"] = i

    fiyat_karsilastirma = sum(1 for g in gruplar.values() if len({t["site"] for t in g}) > 1)
    return {
        "arastirma_id": aid, "ayarlar": ayarlar, "uygun": uygun,
        "elenen_butce": elenen_butce, "elenen_ozellik": elenen_ozellik,
        "istatistik": {
            "bulunan_otel": len(gruplar), "uygun_otel": len(uygun),
            "elenen_otel": len(elenen_butce) + len(elenen_ozellik),
            "elenen_butce": len(elenen_butce), "elenen_ozellik": len(elenen_ozellik),
            "fiyat_karsilastirma": fiyat_karsilastirma,
            "yorum_analizi_tamam": sum(1 for o in uygun if not o["analiz"].get("erisilemedi")),
            "dogrulanamayan_fiyat": sum(1 for o in uygun if not o["dogrulandi"]),
        },
    }


def _diger_fiyatlar(turler: dict, tur: str) -> list[dict]:
    """Aynı pansiyon türündeki diğer sitelerin fiyatları (farklı koşullar karıştırılmaz)."""
    sonuc, gorulen = [], set()
    for t in turler[tur]["hepsi"]:
        if t["site"] in gorulen:
            continue
        gorulen.add(t["site"])
        sonuc.append(t)
    return sonuc


def _neden(o: dict, butce: float) -> str:
    p = o["puan_parcalari"]
    parca = []
    a = o["analiz"]
    if a.get("erisilemedi"):
        parca.append("yorumlara erişilemedi, sıralama fiyat ve özellik uyumuna daha çok dayanıyor")
    else:
        parca.append(f"yorum puanı {p['yorum']:.0f}/100 ({a['yorum_sayisi']} yorum)")
    if o["ozellik_ok"]:
        parca.append(f"{len(o['ozellik_ok'])} seçili özelliği karşılıyor")
    parca.append(f"fiyat {o['en_ucuz']['fiyat']:,.0f} TL (bütçenin %{o['en_ucuz']['fiyat'] * 100 / butce:.0f}'i)")
    if len(o["fiyatlar_diger"]) > 1:
        parca.append(f"{len(o['fiyatlar_diger'])} sitede karşılaştırıldı")
    if not o["dogrulandi"]:
        parca.append("fiyat doğrulanamadı")
    return "; ".join(parca) + "."
