"""Araştırma motoru: siteleri sırayla gezer, verileri anında kaydeder, kaldığı yerden devam eder."""
import logging
import re
import threading
import time
import traceback
from datetime import date

from . import cikarici, config, filtre, siteler, sonuc, uyku, yapay_zeka, yorum_analiz
from .metin import otel_norm

log = logging.getLogger("otel_bulucu")


class Durduruldu(Exception):
    pass


class Arastirma:
    def __init__(self, db, aid: int, ilerleme=lambda d: None, mesaj=lambda m: None, tarayici_fabrikasi=None):
        self.db, self.aid = db, aid
        self.ilerleme_cb, self.mesaj_cb = ilerleme, mesaj
        self._dur = threading.Event()
        self.tarayici_fabrikasi = tarayici_fabrikasi
        self.ayarlar = db.arastirma(aid)["ayarlar"]
        self.tr = None
        self.simdiki_site = ""

    # ---- kontrol
    def durdur(self):
        self._dur.set()

    def _kontrol(self):
        if self._dur.is_set():
            raise Durduruldu()

    def _mesaj(self, m):
        log.info(m)
        self.mesaj_cb(m)

    def _ilerleme(self):
        st = self.durum_ozeti()
        self.ilerleme_cb(st)

    def durum_ozeti(self) -> dict:
        siteler_ = self.db.site_durumlari(self.aid)
        try:
            s = sonuc.sonuclari_hesapla(self.db, self.aid, yorum_analizi_yap=False)
            ist = s["istatistik"]
        except Exception:
            ist = {"bulunan_otel": 0, "uygun_otel": 0, "elenen_otel": 0, "fiyat_karsilastirma": 0, "yorum_analizi_tamam": 0}
        bitti = sum(1 for x in siteler_ if x["durum"] in ("tamamlandi", "hata", "engellendi", "atlandi", "kismen"))
        analiz_sayi = len(self.db.analizler(self.aid))
        return {"siteler": siteler_, "istatistik": ist, "simdiki_site": self.simdiki_site,
                "yuzde": int(100 * bitti / max(1, len(siteler_))), "yorum_analiz_sayisi": analiz_sayi,
                "arastirma": self.db.arastirma(self.aid)["durum"]}

    # ---- ana akış
    def calistir(self):
        uyku.uykuyu_engelle()
        self.db.arastirma_durum(self.aid, "calisiyor")
        self.db.yarim_siteleri_sifirla(self.aid)
        try:
            if self.tarayici_fabrikasi is None:
                from .tarayici import Tarayici
                self.tarayici_fabrikasi = lambda: Tarayici(gorunur=self.ayarlar.get("gorunur_tarayici", True))
            self.tr = self.tarayici_fabrikasi().ac()
            try:
                self._siteleri_gez()
                self._kontrol()
                self._yorumlari_topla()
                self._kontrol()
            finally:
                try:
                    self.tr.kapat()
                except Exception:
                    pass
            self._analiz_yap()
            self.db.arastirma_durum(self.aid, "tamamlandi", bitis=True)
            self._mesaj("Araştırma tamamlandı.")
        except Durduruldu:
            self.db.arastirma_durum(self.aid, "durduruldu")
            self._mesaj("Araştırma durduruldu. Daha sonra kaldığı yerden devam edebilir.")
        except Exception as e:
            self.db.hata_yaz(self.aid, "", "motor", traceback.format_exc())
            self.db.arastirma_durum(self.aid, "durduruldu")
            self._mesaj(f"Beklenmeyen hata: {e}. Araştırma durduruldu, devam edilebilir.")
        finally:
            uyku.uykuya_izin_ver()
            self._ilerleme()

    def _siteleri_gez(self):
        for sd in self.db.site_durumlari(self.aid):
            self._kontrol()
            if sd["durum"] in ("tamamlandi", "engellendi", "atlandi", "kismen"):
                continue  # daha önce işlendi: baştan başlama
            site = next((s for s in self.db.siteler() if s["ad"] == sd["site"]), None) or {"ad": sd["site"], "ana": ""}
            self.simdiki_site = site["ad"]
            self.db.site_durum_yaz(self.aid, site["ad"], "calisiyor", "Araştırılıyor")
            self._mesaj(f"{site['ad']} araştırılıyor...")
            self._ilerleme()
            try:
                if site["ad"] == "Otel Kendi Siteleri":
                    self._resmi_siteler()
                else:
                    self._site_gez(site)
            except Durduruldu:
                self.db.site_durum_yaz(self.aid, site["ad"], "bekliyor", "Durduruldu")
                raise
            except Exception as e:
                self.db.hata_yaz(self.aid, site["ad"], "site", traceback.format_exc())
                self.db.site_durum_yaz(self.aid, site["ad"], "hata", f"Hata: {e}")
                self._mesaj(f"{site['ad']} hata verdi, sonraki siteye geçiliyor.")
            self.simdiki_site = ""
            self._ilerleme()

    # ---- bir site
    def _site_gez(self, site: dict):
        tamam = self.db.tamamlanan_bolgeler(self.aid, site["ad"])
        sorunlar, toplam_teklif, engel = [], 0, None
        for bolge in self.ayarlar["bolgeler"]:
            self._kontrol()
            if bolge in tamam:
                continue
            durum, adet, mesaj = self._bolge_gez(site, bolge)
            if durum == "engel":
                engel = mesaj
                break
            toplam_teklif += adet
            if durum == "hata":
                sorunlar.append(f"{bolge}: {mesaj}")
            else:
                tamam.append(bolge)
                self.db.site_durum_yaz(self.aid, site["ad"], "calisiyor", f"{bolge}: {adet} teklif", bolge_tamam=tamam)
            self._ilerleme()
        if engel:
            self.db.hata_yaz(self.aid, site["ad"], "engel", engel)
            self.db.site_durum_yaz(self.aid, site["ad"], "engellendi", f"{engel} - güvenlik önlemi aşılmaya çalışılmadı", bolge_tamam=tamam)
            self._mesaj(f"{site['ad']}: {engel}. Atlandı.")
        elif sorunlar and not tamam:
            self.db.site_durum_yaz(self.aid, site["ad"], "hata", "; ".join(sorunlar)[:500])
        elif sorunlar:
            self.db.site_durum_yaz(self.aid, site["ad"], "kismen", "Bazı bölgeler alınamadı: " + "; ".join(sorunlar)[:400], bolge_tamam=tamam)
        else:
            self.db.site_durum_yaz(self.aid, site["ad"], "tamamlandi", f"{toplam_teklif} yeni teklif kaydedildi", bolge_tamam=tamam)

    def _bolge_gez(self, site: dict, bolge: str):
        """(durum, yeni_teklif_sayisi, mesaj): durum 'ok' | 'hata' | 'engel'."""
        adresler = siteler.arama_adresleri(site, bolge, self.ayarlar)
        if not adresler:
            return "hata", 0, "Site adresi tanımlı değil"
        kartlar, son_url, son_html = [], None, ""
        for url in adresler:
            self._kontrol()
            try:
                kod, html = self.tr.git(url)
            except Exception as e:
                self.db.hata_yaz(self.aid, site["ad"], "yukleme", f"{url}: {e}")
                continue
            self.tr.cerez_kapat()
            html = self.tr.sayfa.content()
            e = cikarici.engel_var_mi(html, kod)
            if e:
                return "engel", 0, e
            kartlar = cikarici.kartlari_cikar(html, self.tr.sayfa.url, site["ad"])
            if kartlar:
                son_url, son_html = self.tr.sayfa.url, html
                break
        if not kartlar:
            return "hata", 0, "Sayfada otel/fiyat bulunamadı (site yapısı değişmiş olabilir)"
        yeni = self._kaydet(site, bolge, kartlar, son_html)
        # tüm sonuçları yükle
        bos_tur = 0
        for _ in range(int(self.ayarlar.get("max_sayfa", 15))):
            self._kontrol()
            self.tr.kaydir_yukle(3)
            basti = self.tr.daha_fazla_tikla()
            html = self.tr.sayfa.content()
            e = cikarici.engel_var_mi(html)
            if e:
                break
            k = cikarici.kartlari_cikar(html, self.tr.sayfa.url, site["ad"])
            n = self._kaydet(site, bolge, k, html)
            yeni += n
            bos_tur = bos_tur + 1 if n == 0 and not basti else 0
            if bos_tur >= 2:
                break
        return "ok", yeni, ""

    def _tarih_gorunuyor_mu(self, html: str) -> bool:
        g = date.fromisoformat(self.ayarlar["giris"])
        aylar = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
        t = html.lower()
        adaylar = [g.strftime("%d.%m.%Y"), g.isoformat(), g.strftime("%d/%m/%Y"), f"{g.day} {aylar[g.month - 1]}"]
        return any(a in t for a in adaylar)

    def _kaydet(self, site, bolge, kartlar, html) -> int:
        gece = sonuc.gece_sayisi(self.ayarlar)
        ya = int(self.ayarlar["yetiskin"])
        tarih_ok = self._tarih_gorunuyor_mu(html)
        yeni = 0
        for k in kartlar:
            toplam, dogru, not_ = cikarici.toplam_fiyat_hesapla(k["fiyat_ham"], k["birim"], gece, ya)
            if not tarih_ok:
                dogru = False
                not_ += " Sayfada seçilen tarih görülemedi; tarih doğrulanamadı."
            t = {"site": site["ad"], "otel_adi": k["otel_adi"], "norm_ad": otel_norm(k["otel_adi"]),
                 "bolge": bolge, "fiyat": round(toplam, 2), "pansiyon": k["pansiyon"], "oda": k["oda"],
                 "baglanti": k["baglanti"], "iptal_kosulu": k["iptal_kosulu"], "odeme_kosulu": k["odeme_kosulu"],
                 "vergi_dahil": k["vergi_dahil"], "ozellik_metni": k["ozellik_metni"], "puan": k["puan"],
                 "dogrulandi": dogru, "not": not_}
            if self.db.teklif_ekle(self.aid, t):
                yeni += 1
        return yeni

    # ---- otellerin kendi siteleri
    def _resmi_siteler(self):
        s = sonuc.sonuclari_hesapla(self.db, self.aid, yorum_analizi_yap=False)
        adaylar = [o["ad"] for o in s["uygun"]][: int(self.ayarlar.get("max_resmi_site", 15))]
        if not adaylar:
            self.db.site_durum_yaz(self.aid, "Otel Kendi Siteleri", "atlandi", "Önceki sitelerden bütçeye uygun otel bulunamadı")
            return
        bulunan = 0
        for ad in adaylar:
            self._kontrol()
            try:
                import urllib.parse
                q = urllib.parse.quote_plus(f"{ad} resmi site")
                self.tr.git(f"https://duckduckgo.com/html/?q={q}")
                html = self.tr.sayfa.content()
                if cikarici.engel_var_mi(html):
                    self.db.site_durum_yaz(self.aid, "Otel Kendi Siteleri", "engellendi", "Arama motoru erişimi engelledi")
                    return
                from bs4 import BeautifulSoup
                a = BeautifulSoup(html, "lxml").select_one("a.result__a")
                if not a:
                    continue
                href = a.get("href", "")
                m = re.search(r"uddg=([^&]+)", href)
                url = urllib.parse.unquote(m.group(1)) if m else href
                if any(x in url for x in ("booking.com", "tripadvisor", "etstur", "jollytur", "tatilbudur", "setur", "otelz")):
                    continue
                kod, h = self.tr.git(url)
                k = cikarici.kartlari_cikar(h, url, "Otel Resmi Sitesi")
                for kk in k[:3]:
                    kk["otel_adi"] = ad
                if k:
                    bulunan += self._kaydet({"ad": "Otel Resmi Sitesi"}, "", k[:3], h)
            except Exception as e:
                self.db.hata_yaz(self.aid, "Otel Kendi Siteleri", "resmi", f"{ad}: {e}")
        mesaj = f"{len(adaylar)} otel için resmi site arandı, {bulunan} fiyat bulundu (çoğu resmi site fiyatı göstermez)"
        self.db.site_durum_yaz(self.aid, "Otel Kendi Siteleri", "tamamlandi", mesaj)

    # ---- yorumlar
    def _yorumlari_topla(self):
        s = sonuc.sonuclari_hesapla(self.db, self.aid, yorum_analizi_yap=False)
        analizli = self.db.analizler(self.aid)
        sinir = int(self.ayarlar.get("max_yorum_otel", 40))
        for o in s["uygun"][:sinir]:
            self._kontrol()
            if o["norm_ad"] in analizli:
                continue
            self.simdiki_site = f"Yorumlar: {o['ad']}"
            self._ilerleme()
            linkler, gorulen = [], set()
            for t in sorted(o["tum_teklifler"], key=lambda x: x["fiyat"]):
                if t.get("baglanti") and t["site"] not in gorulen:
                    gorulen.add(t["site"])
                    linkler.append(t)
            toplanan = 0
            for t in linkler[:3]:
                self._kontrol()
                try:
                    kod, html = self.tr.git(t["baglanti"])
                    self.tr.cerez_kapat()
                    if cikarici.engel_var_mi(self.tr.sayfa.content(), kod):
                        continue
                    self._yorum_sekmesi_ac()
                    self.tr.kaydir_yukle(3)
                    for y in cikarici.yorumlari_cikar(self.tr.sayfa.content()):
                        if self.db.yorum_ekle(self.aid, o["norm_ad"], t["site"], t["baglanti"], y["metin"], y["tarih"], y["puan"]):
                            toplanan += 1
                except Durduruldu:
                    raise
                except Exception as e:
                    self.db.hata_yaz(self.aid, t["site"], "yorum", f"{o['ad']}: {e}")
            yy = self.db.yorumlar(self.aid, o["norm_ad"])
            a = yorum_analiz.analiz_et(yy)
            self._ai_ekle(o["ad"], yy, a)
            self.db.analiz_yaz(self.aid, o["norm_ad"], a)
            self._ilerleme()
        self.simdiki_site = ""

    def _yorum_sekmesi_ac(self):
        for ad in ("Yorumlar", "Misafir Yorumları", "Müşteri Yorumları", "Değerlendirmeler", "Reviews", "Tüm yorumları oku"):
            try:
                for loc in (self.tr.sayfa.get_by_role("tab", name=ad), self.tr.sayfa.get_by_role("link", name=ad),
                            self.tr.sayfa.get_by_role("button", name=ad)):
                    if loc.count() and loc.first.is_visible():
                        loc.first.click(timeout=3000)
                        self.tr.bekle_yuklensin(1.5)
                        return
            except Exception:
                continue

    def _ai_ekle(self, ad, yorumlar, a):
        if not yorumlar or not self.ayarlar.get("yapay_zeka", True):
            return
        r = yapay_zeka.yorum_ozetle(ad, [y["metin"] for y in yorumlar])
        if r:
            a["ai_olumlu"], a["ai_olumsuz"] = r["olumlu"], r["olumsuz"]
            a["ai_aile"], a["ai_genel"] = r["aile"], r["genel"]
            a["yontem"] = "kural tabanlı + yerel yapay zekâ"

    def _analiz_yap(self):
        """Yorumu hiç toplanamayan oteller için 'erişilemedi' analizi yaz."""
        s = sonuc.sonuclari_hesapla(self.db, self.aid, yorum_analizi_yap=False)
        analizli = self.db.analizler(self.aid)
        for o in s["uygun"]:
            if o["norm_ad"] not in analizli:
                self.db.analiz_yaz(self.aid, o["norm_ad"], yorum_analiz.analiz_et(self.db.yorumlar(self.aid, o["norm_ad"])))
