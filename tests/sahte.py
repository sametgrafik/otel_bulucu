"""Testler için sahte tarayıcı: gerçek internet yerine örnek HTML sayfaları döndürür.
BU, GERÇEK SİTE TESTİ DEĞİLDİR."""
import json


def kart(ad, fiyat_metni, pans="Ultra Her Şey Dahil", yol=None, extra=""):
    yol = yol or ad.lower().replace(" ", "-")
    return (f'<div class="kart"><a href="/otel/{yol}"><h3>{ad}</h3></a><p>{pans} · Aile odası {extra}</p>'
            f'<div class="fiyat">{fiyat_metni}</div></div>')


def sayfa(*kartlar, ek=""):
    return "<html><body><div id=liste>" + "".join(kartlar) + ek + "</div></body></html>"


def otel_sayfasi(yorumlar):
    ld = [{"@type": "Review", "reviewBody": m, "datePublished": t, "reviewRating": {"ratingValue": p}} for m, t, p in yorumlar]
    return f'<html><head><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script></head><body>otel</body></html>'


class SahteSayfa:
    def __init__(self, tr):
        self.tr = tr
        self.url = ""

    def content(self):
        return self.tr.html

    def get_by_role(self, *a, **k):
        raise Exception("yok")


class SahteTarayici:
    def __init__(self, icerik: dict, engelli=(), dur_cagri=None):
        """icerik: {(site_alan, bolge_slug) veya url_parcasi: html}"""
        self.icerik, self.engelli = icerik, set(engelli)
        self.html = ""
        self.sayfa = SahteSayfa(self)
        self.ziyaret = []
        self.dur_cagri = dur_cagri

    def ac(self):
        return self

    def kapat(self):
        pass

    def git(self, url):
        self.ziyaret.append(url)
        self.sayfa.url = url
        if self.dur_cagri:
            self.dur_cagri(url)
        for alan in self.engelli:
            if alan in url:
                self.html = "<html>Lütfen captcha doğrulamasını tamamlayın</html>"
                return 403, self.html
        for parca, html in self.icerik.items():
            if parca in url:
                self.html = html
                return 200, html
        self.html = "<html><body>Sonuç yok</body></html>"
        return 404, self.html

    def cerez_kapat(self):
        pass

    def kaydir_yukle(self, n=1):
        pass

    def daha_fazla_tikla(self):
        return False

    def bekle_yuklensin(self, s=0):
        pass
