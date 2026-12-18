"""Site tanımları: arama adresi oluşturma ve entegrasyon durumu.

DİKKAT: Burada hiçbir site gerçek ortamda doğrulanmış kabul edilmez. 'dogrulama' alanı
entegrasyonun durumunu raporlarda dürüstçe gösterir. Gerçek test sonucu ilk çalıştırmada belli olur.
"""
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlencode

from .metin import sade


def bolge_slug(bolge: str) -> str:
    return sade(bolge).replace(" ", "-")


@dataclass
class SiteTanim:
    ad: str
    ana: str
    sablon: str  # {ana} {slug} {bolge}
    dogrulama: str  # raporda gösterilecek durum
    ek_parametreler: bool = True


def tarih_str(d: date, bicim: str) -> str:
    return d.strftime(bicim)


def parametreler(ayarlar: dict, tur: str) -> dict:
    """Sitelerin sık kullandığı parametre adlarının birleşimi. Bilinmeyen parametreler site tarafından yok sayılır."""
    giris = date.fromisoformat(ayarlar["giris"])
    cikis = date.fromisoformat(ayarlar["cikis"])
    ya, co = int(ayarlar["yetiskin"]), int(ayarlar["cocuk"])
    yaslar = list(ayarlar.get("cocuk_yaslari", []))[:co]
    while len(yaslar) < co:
        yaslar.append(7)
    if tur == "booking":
        p = {"checkin": giris.isoformat(), "checkout": cikis.isoformat(), "group_adults": ya, "group_children": co,
             "no_rooms": 1, "selected_currency": "TRY", "lang": "tr", "nflt": "mealplan=4"
             if any("her şey" in o.lower() for o in ayarlar.get("ozellikler", [])) else ""}
        p = {k: v for k, v in p.items() if v != ""}
        lst = list(p.items()) + [("age", y) for y in yaslar]
        return lst
    # genel
    p = [("check_in", giris.strftime("%d.%m.%Y")), ("check_out", cikis.strftime("%d.%m.%Y")),
         ("checkin", giris.isoformat()), ("checkout", cikis.isoformat()),
         ("giris", giris.strftime("%d.%m.%Y")), ("cikis", cikis.strftime("%d.%m.%Y")),
         ("adult", ya), ("adults", ya), ("adult_1", ya), ("yetiskin", ya),
         ("child", co), ("children", co), ("cocuk", co)]
    for i, y in enumerate(yaslar, 1):
        p += [(f"child_1_age_{i}", y), (f"cocukYas{i}", y)]
    return p


SITELER = {
    "ETS Tur": SiteTanim("ETS Tur", "https://www.etstur.com", "{ana}/{slug}-otelleri",
                         "Doğrulanmadı: bölge sayfası + tarih/kişi parametreleri deneniyor"),
    "Jolly Tur": SiteTanim("Jolly Tur", "https://www.jollytur.com", "{ana}/{slug}-otelleri",
                           "Doğrulanmadı: bölge sayfası + tarih/kişi parametreleri deneniyor"),
    "Tatilbudur": SiteTanim("Tatilbudur", "https://www.tatilbudur.com", "{ana}/{slug}-otelleri",
                            "Doğrulanmadı: bölge sayfası + tarih/kişi parametreleri deneniyor"),
    "Setur": SiteTanim("Setur", "https://www.setur.com.tr", "{ana}/{slug}-otelleri",
                       "Doğrulanmadı: bölge sayfası + tarih/kişi parametreleri deneniyor"),
    "Booking.com": SiteTanim("Booking.com", "https://www.booking.com",
                             "{ana}/searchresults.tr.html?ss={bolge}", "Doğrulanmadı: bilinen arama parametreleri kullanılıyor"),
    "Otelz": SiteTanim("Otelz", "https://www.otelz.com", "{ana}/{slug}-otelleri",
                       "Doğrulanmadı: bölge sayfası + tarih/kişi parametreleri deneniyor"),
}


def arama_adresleri(site: dict, bolge: str, ayarlar: dict) -> list[str]:
    """Bir site ve bölge için denenecek adres listesi (ilk çalışan kullanılır)."""
    tanim = SITELER.get(site["ad"])
    if tanim:
        ana = tanim.ana
        sablon = tanim.sablon
    else:  # kullanıcının eklediği site
        ana = (site.get("ana") or "").rstrip("/")
        if not ana:
            return []
        sablon = "{ana}/{slug}-otelleri"
    taban = sablon.format(ana=ana, slug=bolge_slug(bolge), bolge=bolge)
    tur = "booking" if site["ad"] == "Booking.com" else "genel"
    q = urlencode(parametreler(ayarlar, tur))
    ayrac = "&" if "?" in taban else "?"
    adresler = [taban + ayrac + q, taban]
    if tur == "genel":
        adresler.append(f"{ana}/otel-ara?{urlencode([('q', bolge)] + parametreler(ayarlar, tur))}")
    return adresler


def dogrulama_metni(site_ad: str) -> str:
    t = SITELER.get(site_ad)
    return t.dogrulama if t else "Kullanıcı tarafından eklenen site; doğrulanmadı"
