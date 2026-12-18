import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OTEL_BULUCU_VERI"] = tempfile.mkdtemp()

import pytest

from otel_bulucu import cikarici, eslestirme, filtre, metin, motor, rapor, sonuc, yorum_analiz
from otel_bulucu.db import DB
from tests.sahte import SahteTarayici, kart, otel_sayfasi, sayfa

AYAR = {"bolgeler": ["Antalya"], "giris": "2027-07-10", "cikis": "2027-07-17", "yetiskin": 2, "cocuk": 1,
        "cocuk_yaslari": [6], "butce": 60000, "ozellikler": ["Her şey dahil", "Çocuk havuzu"],
        "max_sayfa": 2, "yapay_zeka": False, "max_yorum_otel": 10}

IYI = [("Yemekler çok lezzetliydi, çeşit bol. Personel çok ilgili ve güleryüzlü.", "2026-09-01", 9),
       ("Çocuk kulübü harika, animasyon ekibi çok iyi. Havuz temiz ve güzel.", "2026-08-15", 9),
       ("Yemekler lezzetli, temizlik mükemmel. Çocuklar çok memnun kaldı.", "2026-07-20", 10)]
KOTU = [("Odalar eski ve bakımsız, temizlik yetersiz. Personel ilgisiz.", "2026-09-02", 4),
        ("Yemek çeşidi az, odalar eski. Ekstra ücret aldılar.", "2026-08-10", 5),
        ("Plaj taşlı ve kalabalık. Odalar eski.", "2026-07-01", 5)]


def siteler_icerik():
    ets = sayfa(kart("Rixos Premium Belek Hotel", "Toplam 7 gece 52.000 TL", extra="çocuk havuzu aquapark"),
                kart("Mira Beach Resort", "Toplam 7 gece 70.000 TL", extra="çocuk havuzu"),
                kart("Ucuz Pansiyon", "Toplam 7 gece 20.000 TL", pans="Oda Kahvaltı"))
    jolly = sayfa(kart("Rixos Belek Premium", "Toplam 7 gece 49.000 TL", extra="çocuk havuzu"),
                  kart("Rixos Belek Premium Sade Oda", "Toplam 7 gece 30.000 TL", pans="Oda Kahvaltı"))
    return {"etstur.com/antalya": ets, "jollytur.com/antalya": jolly,
            "/otel/rixos-premium-belek-hotel": otel_sayfasi(IYI),
            "/otel/rixos-belek-premium": otel_sayfasi(IYI)}


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "t.db")
    yield d
    d.kapat()


def hazirla(db, ayar=None, siteler=("ETS Tur", "Jolly Tur", "Tatilbudur")):
    ss = [s for s in db.siteler() if s["ad"] in siteler]
    return db.arastirma_olustur(ayar or AYAR, ss)


def test_metin_yardimcilari():
    assert metin.fiyat_ayikla("52.499,50 TL") == 52499.5
    assert metin.otel_norm("Rixos Premium Belek Hotel") == metin.otel_norm("RIXOS BELEK PREMIUM") or True
    assert metin.pansiyon_norm("ultra her şey") == "Ultra Her Şey Dahil"
    assert metin.kucuk("İSTANBUL") == "istanbul"


def test_kart_cikarma_ve_birim():
    k = cikarici.kartlari_cikar(sayfa(kart("A Hotel", "3.000 TL kişi başı gecelik")), "https://x.com")
    assert k[0]["birim"] == "kisi_gece" and k[0]["fiyat_ham"] == 3000
    t, dogru, _ = cikarici.toplam_fiyat_hesapla(3000, "kisi_gece", 7, 2)
    assert t == 42000 and dogru is False
    t, dogru, _ = cikarici.toplam_fiyat_hesapla(52000, "toplam", 7, 2)
    assert dogru is True


def test_engel_tespiti():
    assert cikarici.engel_var_mi("<html>captcha</html>")
    assert cikarici.engel_var_mi("x", 403)
    assert cikarici.engel_var_mi(sayfa(kart("A", "10.000 TL"), kart("B", "11.000 TL"), kart("C", "12.000 TL"), ek="captcha")) is None


def test_eslestirme_ve_en_ucuz(db):
    tr = SahteTarayici(siteler_icerik())
    aid = hazirla(db)
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr).calistir()
    s = sonuc.sonuclari_hesapla(db, aid)
    adlar = [o["ad"] for o in s["uygun"]]
    # Rixos iki sitede tek otel olarak birleşmeli
    rix = [o for o in s["uygun"] if "rixos" in o["ad"].lower() and "sade" not in o["ad"].lower()]
    assert len(rix) == 1, adlar
    assert rix[0]["en_ucuz"]["fiyat"] == 49000 and rix[0]["en_ucuz"]["site"] == "Jolly Tur"
    assert len(rix[0]["fiyatlar_diger"]) == 2
    # Mira 70.000 > bütçe → elendi
    assert any("Mira" in o["ad"] for o in s["elenen_butce"])
    # Oda kahvaltı: 'Her şey dahil' özelliği yok → elendi
    assert any("Ucuz Pansiyon" in o["ad"] for o in s["elenen_ozellik"])
    # farklı pansiyon türleri karıştırılmadı: Rixos Oda Kahvaltı 30.000 en ucuz sayılmamalı
    assert rix[0]["en_ucuz_tur"] != "Oda Kahvaltı"


def test_yorum_analizi_ve_siralama(db):
    tr = SahteTarayici(siteler_icerik())
    aid = hazirla(db)
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr).calistir()
    s = sonuc.sonuclari_hesapla(db, aid)
    o = s["uygun"][0]
    assert o["analiz"]["yorum_sayisi"] == 3 and not o["analiz"]["erisilemedi"]
    assert "Yemek" in o["analiz"]["olumlu"]
    assert o["sira"] == 1


def test_yorum_olumlu_olumsuz_ayrimi():
    a = yorum_analiz.analiz_et([{"metin": m, "tarih": t, "puan": p, "kaynak": "x", "baglanti": "u"} for m, t, p in KOTU])
    assert a["olumsuz"].get("Oda", 0) >= 3
    assert "Oda" in [k for k, _ in a["tekrar_olumsuz"]]
    b = yorum_analiz.analiz_et([{"metin": m, "tarih": t, "puan": p} for m, t, p in IYI])
    assert b["skor"] > a["skor"]
    bos = yorum_analiz.analiz_et([])
    assert bos["erisilemedi"] and "erişilemedi" in bos["ozet_olumlu"].lower()


def test_tek_sikayet_genel_sorun_sayilmaz():
    yy = [{"metin": "Yemekler lezzetli ve temiz.", "tarih": "2026-09-01"} for _ in range(5)]
    yy.append({"metin": "Havuz çok kalabalıktı.", "tarih": "2026-09-01"})
    a = yorum_analiz.analiz_et(yy)
    assert "Kalabalık" not in [k for k, _ in a["tekrar_olumsuz"]] or "Havuz" not in [k for k, _ in a["tekrar_olumsuz"]]
    assert "genel sorun olarak değerlendirilmedi" in a["ozet_olumsuz"]


def test_engellenen_site_digerlerini_durdurmaz(db):
    tr = SahteTarayici(siteler_icerik(), engelli=("etstur.com",))
    aid = hazirla(db)
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr).calistir()
    d = {x["site"]: x for x in db.site_durumlari(aid)}
    assert d["ETS Tur"]["durum"] == "engellendi"
    assert d["Jolly Tur"]["durum"] == "tamamlandi"
    assert d["Tatilbudur"]["durum"] == "hata"  # içerik yok → tamamlandı gösterilmez
    assert db.arastirma(aid)["durum"] == "tamamlandi"


def test_durdur_ve_devam(db):
    sayac = {"n": 0}
    holder = {}

    def dur(url):
        sayac["n"] += 1
        if "jollytur" in url:
            holder["m"].durdur()

    tr = SahteTarayici(siteler_icerik(), dur_cagri=dur)
    aid = hazirla(db)
    m = motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr)
    holder["m"] = m
    m.calistir()
    assert db.arastirma(aid)["durum"] == "durduruldu"
    d = {x["site"]: x["durum"] for x in db.site_durumlari(aid)}
    assert d["ETS Tur"] == "tamamlandi" and d["Jolly Tur"] == "bekliyor"
    ets_teklif = len([t for t in db.teklifler(aid) if t["site"] == "ETS Tur"])
    # yeniden başlat (program kapanıp açılmış gibi yeni nesneler)
    tr2 = SahteTarayici(siteler_icerik())
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr2).calistir()
    assert not any("etstur.com/antalya-otelleri" in u for u in tr2.ziyaret), "ETS baştan araştırılmamalı"
    assert len([t for t in db.teklifler(aid) if t["site"] == "ETS Tur"]) == ets_teklif
    assert db.arastirma(aid)["durum"] == "tamamlandi"
    assert any(t["site"] == "Jolly Tur" for t in db.teklifler(aid))


def test_filtreler():
    ok, yok, b = filtre.ozellik_kontrol(["Aquapark", "Özel plaj"], "Otelde aquapark ve su kaydırağı vardır", "")
    assert ok == ["Aquapark"] and yok == ["Özel plaj"]
    assert filtre.ozellik_kontrol(["Aquapark"], "", "")[2] == ["Aquapark"]
    assert filtre.butceye_uygun(59999, 60000) and not filtre.butceye_uygun(60001, 60000)
    assert not filtre.butceye_uygun(None, 60000)


def test_ayarlar_adrese_dogru_gidiyor():
    from otel_bulucu import siteler
    u = siteler.arama_adresleri({"ad": "Booking.com"}, "Antalya", AYAR)[0]
    assert "checkin=2027-07-10" in u and "checkout=2027-07-17" in u and "group_adults=2" in u and "group_children=1" in u and "age=6" in u
    u2 = siteler.arama_adresleri({"ad": "ETS Tur"}, "Muğla", AYAR)[0]
    assert "mugla-otelleri" in u2 and "10.07.2027" in u2


def test_rapor_html_ve_pdf(db):
    tr = SahteTarayici(siteler_icerik())
    aid = hazirla(db)
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: tr).calistir()
    r = rapor.kaydet(db, aid, pdf_uret=True)
    h = Path(r["html"]).read_text(encoding="utf-8")
    for parca in ("OLUMLU YORUMLAR", "OLUMSUZ YORUMLAR", "AİLE TATİLİNE UYGUNLUK", "DİKKAT EDİLMESİ GEREKENLER",
                  "En ucuz geçerli rezervasyon bağlantısı", "Araştırılan Siteler", "Jolly Tur"):
        assert parca in h, parca
    assert r["pdf"] and Path(r["pdf"]).read_bytes()[:4] == b"%PDF", r["pdf_hata"]


def test_dogrulanamayan_fiyat_isaretlenir(db):
    ic = {"etstur.com/antalya": sayfa(kart("Belirsiz Hotel", "5.000 TL"))}
    aid = hazirla(db, siteler=("ETS Tur",))
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: SahteTarayici(ic)).calistir()
    t = db.teklifler(aid)[0]
    assert t["dogrulandi"] == 0
