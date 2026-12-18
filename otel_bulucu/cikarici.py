"""Sayfa HTML'inden otel kartı, fiyat ve yorum çıkarma (tarayıcıdan bağımsız, test edilebilir).

Tüm siteler için ortak, sezgisel (heuristic) çalışır. Bir site yapısını değiştirirse
sonuç boş gelebilir; bu durumda program hatayı kaydeder, uydurma veri üretmez.
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .metin import fiyat_ayikla, kucuk, pansiyon_norm

FIYAT_RE = re.compile(r"(?:₺|TL|TRY)\s*\d[\d.,\s]*\d|\d[\d.,\s]*\d\s*(?:₺|TL|TRY)", re.I)

ENGEL_ISARETLERI = [
    ("captcha", "CAPTCHA / robot doğrulaması"), ("recaptcha", "CAPTCHA / robot doğrulaması"),
    ("hcaptcha", "CAPTCHA / robot doğrulaması"), ("are you a human", "Robot doğrulaması"),
    ("robot olmadığınızı", "Robot doğrulaması"), ("güvenlik doğrulaması", "Güvenlik doğrulaması"),
    ("access denied", "Erişim engellendi"), ("erişiminiz engellendi", "Erişim engellendi"),
    ("unusual traffic", "Olağandışı trafik engeli"), ("verify you are human", "Robot doğrulaması"),
    ("just a moment", "Bot koruması (Cloudflare)"), ("checking your browser", "Bot koruması"),
    ("giriş yapmanız gerekiyor", "Oturum açma isteniyor"), ("lütfen giriş yapın", "Oturum açma isteniyor"),
]


def engel_var_mi(html: str, durum_kodu: int | None = None) -> str | None:
    """Sayfada CAPTCHA/oturum/erişim engeli işareti varsa açıklamasını döndürür."""
    if durum_kodu in (403, 429):
        return f"Erişim engellendi (HTTP {durum_kodu})"
    t = kucuk(html[:200000])
    # sonuç listesi dolu ise engel sayma
    if len(FIYAT_RE.findall(html)) >= 3:
        return None
    for anahtar, aciklama in ENGEL_ISARETLERI:
        if anahtar in t:
            return aciklama
    return None


def _fiyat_dugumleri(soup):
    sonuc = []
    for el in soup.find_all(string=FIYAT_RE):
        if el.parent and el.parent.name in ("script", "style", "noscript"):
            continue
        f = fiyat_ayikla(FIYAT_RE.search(el).group(0))
        if f and f >= 500:
            sonuc.append((el.parent, f, str(el)))
    return sonuc


def _kart_bul(dugum, fiyat_dugum_set):
    """Düğümden yukarı çıkıp tek fiyat içeren, bağlantısı olan en büyük atayı (kart) bulur."""
    en_iyi = None
    cur = dugum
    for _ in range(8):
        if cur is None or cur.name in ("body", "html", "[document]"):
            break
        sayi = sum(1 for d in cur.find_all(True) if d in fiyat_dugum_set) + (1 if cur in fiyat_dugum_set else 0)
        if sayi > 1:
            break
        if cur.find("a", href=True) or cur.name == "a":
            en_iyi = cur
        cur = cur.parent
    return en_iyi


def _ad_bul(kart):
    for sel in ['[itemprop="name"]', "h1", "h2", "h3", "h4", '[data-testid="title"]',
                '[class*="hotel-name"]', '[class*="hotelName"]', '[class*="name"]', '[class*="title"]']:
        for el in kart.select(sel):
            t = el.get_text(" ", strip=True)
            if 3 <= len(t) <= 90 and not FIYAT_RE.search(t):
                return t
    for a in kart.find_all("a", href=True):
        t = (a.get("title") or a.get_text(" ", strip=True) or "").strip()
        if 3 <= len(t) <= 90 and not FIYAT_RE.search(t):
            return t
    return None


def _baglanti_bul(kart, ad, taban):
    en_iyi = None
    for a in ([kart] if kart.name == "a" else []) + kart.find_all("a", href=True):
        h = a.get("href", "")
        if h.startswith(("javascript:", "#", "tel:", "mailto:")):
            continue
        t = (a.get("title") or a.get_text(" ", strip=True) or "")
        if ad and kucuk(ad)[:12] in kucuk(t):
            return urljoin(taban, h)
        if en_iyi is None:
            en_iyi = urljoin(taban, h)
    return en_iyi


def _fiyat_birimi(metin: str) -> str:
    t = kucuk(metin)
    kisi = "kişi başı" in t or "kisi basi" in t or "per person" in t or "kişi başına" in t
    gece = "gecelik" in t or "gece başı" in t or "per night" in t or "/gece" in t or "1 gece" in t
    toplam = "toplam" in t or "total" in t or re.search(r"\d+\s*gece", t) and "kişi başı" not in t and not gece
    if toplam and not kisi:
        return "toplam"
    if kisi and gece:
        return "kisi_gece"
    if kisi:
        return "kisi"
    if gece:
        return "gece"
    return "bilinmiyor"


def toplam_fiyat_hesapla(fiyat: float, birim: str, gece: int, yetiskin: int):
    """(toplam, dogrulandi, not) döndürür. Hesaplanan değerler doğrulanmış sayılmaz."""
    if birim == "toplam":
        return fiyat, True, "Sitede toplam fiyat olarak görünüyor."
    if birim == "gece":
        return fiyat * gece, False, f"Gecelik fiyat ({fiyat:,.0f}) × {gece} gece hesaplandı; doğrulanmadı."
    if birim == "kisi":
        return fiyat * max(1, yetiskin), False, f"Kişi başı fiyat × {yetiskin} yetişkin hesaplandı (çocuk ücreti hariç); doğrulanmadı."
    if birim == "kisi_gece":
        return fiyat * gece * max(1, yetiskin), False, f"Kişi başı gecelik × {gece} gece × {yetiskin} yetişkin hesaplandı; doğrulanmadı."
    return fiyat, False, "Fiyatın toplam mı kişi/gece başı mı olduğu sayfadan anlaşılamadı; doğrulanmadı."


def kartlari_cikar(html: str, taban_url: str = "", site: str = "") -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    for s in soup(["script", "style", "noscript"]):
        s.decompose()
    dugumler = _fiyat_dugumleri(soup)
    fiyat_set = {d for d, _, _ in dugumler}
    gorulen, kartlar = set(), []
    for dugum, fiyat, ham in dugumler:
        kart = _kart_bul(dugum, fiyat_set)
        if kart is None or id(kart) in gorulen:
            continue
        gorulen.add(id(kart))
        ad = _ad_bul(kart)
        if not ad:
            continue
        metin = kart.get_text(" ", strip=True)
        # "eski fiyat / indirimli fiyat": karttaki en düşük makul fiyatı al
        fiyatlar = [f for d, f, _ in dugumler if d is dugum or d in kart.find_all(True)]
        fiyat_ham = ham
        puan = None
        pm = re.search(r"(?<![\d.,])(\d{1,2}[.,]\d)(?!\d)", metin)
        if pm:
            try:
                p = float(pm.group(1).replace(",", "."))
                puan = p if p <= 10 else None
            except ValueError:
                pass
        pans = ""
        for k in ("ultra her şey dahil", "alkollü her şey dahil", "her şey dahil", "all inclusive", "tam pansiyon",
                  "yarım pansiyon", "oda kahvaltı", "kahvaltı dahil", "sadece oda"):
            if k in kucuk(metin):
                pans = pansiyon_norm(k)
                break
        iptal = ""
        tm = kucuk(metin)
        if "ücretsiz iptal" in tm or "free cancellation" in tm:
            iptal = "Ücretsiz iptal"
        elif "iade edilemez" in tm or "iptal edilemez" in tm or "non-refundable" in tm:
            iptal = "İptal/iade yok"
        odeme = ""
        if "otelde ödeme" in tm or "pay at the property" in tm:
            odeme = "Otelde ödeme"
        elif "ön ödeme" in tm or "hemen öde" in tm:
            odeme = "Ön ödeme"
        elif "taksit" in tm:
            odeme = "Taksit seçeneği var"
        vergi = None
        if "vergiler dahil" in tm or "vergi dahil" in tm or "tüm vergiler" in tm:
            vergi = 1
        elif "vergi hariç" in tm or "ek vergi" in tm or "+ vergi" in tm or "taxes and charges" in tm:
            vergi = 0
        oda = ""
        om = re.search(r"((?:standart|standard|aile|deluxe|superior|süit|suit|family|economy|ekonomik|deniz manzaralı|bungalov)[^.,|]{0,40}(?:oda|room|suit|süit)?)", metin, re.I)
        if om:
            oda = om.group(1).strip()
        kartlar.append({
            "site": site, "otel_adi": ad, "fiyat_ham": fiyat, "fiyat_metni": fiyat_ham.strip(),
            "birim": _fiyat_birimi(metin), "pansiyon": pans, "oda": oda,
            "baglanti": _baglanti_bul(kart, ad, taban_url), "iptal_kosulu": iptal, "odeme_kosulu": odeme,
            "vergi_dahil": vergi, "ozellik_metni": metin[:1500], "puan": puan,
        })
    return kartlar


def sonraki_sayfa_secici(soup) -> str | None:
    return None


YORUM_SEC = ['[itemprop="reviewBody"]', '[data-testid="review-positive-text"]', '[data-testid="review-negative-text"]',
             '[class*="review-text"]', '[class*="reviewText"]', '[class*="review-content"]',
             '[class*="comment-text"]', '[class*="commentText"]', '[class*="yorum-metin"]',
             '[class*="yorum_metin"]', '[class*="comment-content"]', '[class*="user-review"]']


def yorumlari_cikar(html: str) -> list[dict]:
    """Otel sayfasındaki gerçek yorum metinlerini döndürür: [{metin, tarih, puan}]."""
    soup = BeautifulSoup(html, "lxml")
    sonuc, gorulen = [], set()

    def ekle(metin, tarih=None, puan=None):
        m = re.sub(r"\s+", " ", (metin or "")).strip()
        if len(m) < 15 or m in gorulen:
            return
        gorulen.add(m)
        sonuc.append({"metin": m[:2000], "tarih": tarih, "puan": puan})

    # 1) JSON-LD Review kayıtları
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            veri = json.loads(s.string or "")
        except Exception:
            continue
        yigin = [veri]
        while yigin:
            v = yigin.pop()
            if isinstance(v, list):
                yigin.extend(v)
            elif isinstance(v, dict):
                if v.get("@type") == "Review" and v.get("reviewBody"):
                    rp = None
                    try:
                        rp = float((v.get("reviewRating") or {}).get("ratingValue"))
                    except (TypeError, ValueError):
                        pass
                    ekle(v["reviewBody"], v.get("datePublished"), rp)
                yigin.extend(x for x in v.values() if isinstance(x, (list, dict)))
    # 2) HTML yorum blokları
    for sel in YORUM_SEC:
        for el in soup.select(sel):
            kutu = el
            tarih = None
            for _ in range(3):
                if kutu.parent is None:
                    break
                kutu = kutu.parent
                tel = kutu.find(["time"]) or kutu.select_one('[class*="date"], [class*="tarih"]')
                if tel:
                    tarih = tel.get("datetime") or tel.get_text(strip=True)
                    break
            tr = None
            if tarih:
                m = re.search(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4})", tarih)
                tr = m.group(1) if m else None
            ekle(el.get_text(" ", strip=True), tr, None)
    return sonuc
