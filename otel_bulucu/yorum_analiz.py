"""Müşteri yorumlarını kural tabanlı okuyup olumlu/olumsuz konuları çıkarır.

Yapay zekâ modeli yoksa da çalışır. Sadece gerçek yorum metinlerine dayanır.
"""
import re
from collections import Counter
from datetime import datetime, timedelta

from .metin import kucuk

KONULAR = {
    "Yemek": ["yemek", "yemekler", "lezzet", "restoran", "büfe", "açık büfe", "kahvaltı", "food", "meal", "buffet"],
    "Yemek çeşitliliği": ["çeşit", "çeşitlilik", "variety"],
    "Temizlik": ["temiz", "hijyen", "kirli", "pis", "clean", "dirty", "toz", "leke"],
    "Oda": ["oda", "odalar", "yatak", "banyo", "klima", "balkon", "room", "eski", "bakımsız", "tadilat"],
    "Personel": ["personel", "çalışan", "garson", "resepsiyon", "güleryüz", "ilgili", "staff", "ilgisiz", "kaba"],
    "Deniz/Plaj": ["deniz", "plaj", "kumsal", "iskele", "beach", "sea", "şezlong", "taş", "yosun"],
    "Havuz": ["havuz", "pool", "kaydırak", "aquapark"],
    "Animasyon": ["animasyon", "animasyoncu", "animation", "show", "gösteri", "eğlence"],
    "Canlı müzik": ["canlı müzik", "müzik", "live music", "konser"],
    "Akşam etkinlikleri": ["akşam", "gece show", "disko", "gece eğlence"],
    "Çocuk aktiviteleri": ["çocuk", "mini club", "miniclub", "kids", "çocuklar için", "çocuk kulübü", "bebek"],
    "Fiyat/performans": ["fiyat performans", "fiyat/performans", "ederini", "değer", "pahalı", "ucuz", "value for money"],
    "Gürültü": ["gürültü", "ses", "gürültülü", "noise", "uyuyamadık"],
    "Ek ücret": ["ek ücret", "ekstra ücret", "ücretli", "extra", "ayrıca ücret", "fazladan", "para aldı", "depozito"],
    "Kalabalık": ["kalabalık", "sıra", "yer bulamad", "crowded", "şezlong kavga"],
    "Hizmet": ["hizmet", "servis", "service", "bekle", "ilgisiz"],
}

OLUMLU = ["güzel", "harika", "mükemmel", "süper", "memnun", "lezzetli", "temiz", "tavsiye ederim", "tavsiye ederiz",
          "çok iyi", "iyiydi", "başarılı", "ilgili", "güleryüzlü", "keyifli", "bayıldık", "muhteşem", "rahat",
          "kaliteli", "bol", "çeşitli", "great", "excellent", "good", "perfect", "amazing", "wonderful", "love",
          "sorunsuz", "eğlenceli", "geniş", "bakımlı", "değer", "fiyat performans"]
OLUMSUZ = ["kötü", "berbat", "rezalet", "kirli", "pis", "eski", "bakımsız", "ilgisiz", "kaba", "yetersiz", "şikayet",
           "şikâyet", "tavsiye etmem", "tavsiye etmiyorum", "memnun kalmadık", "memnun değil", "hayal kırıklığı",
           "pahalı", "gürültülü", "kalabalık", "soğuk", "bayat", "az", "sıra bekle", "problem", "sorun", "ücretli",
           "ekstra ücret", "kandırıl", "bad", "poor", "dirty", "terrible", "worst", "awful", "disappointing",
           "uyuyamad", "yetmiyor", "yetersiz", "bozuk", "çalışmıyor", "tadı yok", "tatsız", "yosun", "taşlı"]
OLUMSUZLAMA = ["değil", "yok ", "yoktu", "değildi", "olmadı", "olmuyor", "hiç"]


def _cumleler(metin: str):
    return [c.strip() for c in re.split(r"[.!?\n;]+", metin) if len(c.strip()) > 3]


def cumle_duygusu(cumle: str) -> int:
    """+1 olumlu, -1 olumsuz, 0 belirsiz (basit kural tabanlı)."""
    c = " " + kucuk(cumle) + " "
    o = sum(1 for k in OLUMLU if k in c)
    n = sum(1 for k in OLUMSUZ if k in c)
    olumsuzlama = any(k in c for k in OLUMSUZLAMA)
    if olumsuzlama and o and not n:
        # "temiz değil", "lezzetli değildi" -> olumsuz
        return -1
    if olumsuzlama and n and not o:
        # "sorun yoktu", "kirli değildi" -> olumlu
        if any(k in c for k in ("sorun yok", "problem yok", "şikayet yok", "kirli değil", "pis değil", "kötü değil")):
            return 1
    if o > n:
        return 1
    if n > o:
        return -1
    return 0


def _tarih(s):
    if not s:
        return None
    for bicim in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s[:19] if "T" in bicim else s[:10], bicim)
        except ValueError:
            continue
    return None


def analiz_et(yorumlar: list[dict], simdi: datetime | None = None) -> dict:
    """Bir otelin yorum listesinden özet çıkarır."""
    simdi = simdi or datetime.now()
    if not yorumlar:
        return {"yorum_sayisi": 0, "erisilemedi": True,
                "olumlu": [], "olumsuz": [], "tekrar_olumlu": [], "tekrar_olumsuz": [],
                "tarih_araligi": "", "kaynaklar": [], "yeni_sayisi": 0, "eski_sayisi": 0,
                "ozet_olumlu": "Yorumlara erişilemedi; yorum bilgisi doğrulanamadı.",
                "ozet_olumsuz": "Yorumlara erişilemedi; yorum bilgisi doğrulanamadı.",
                "genel": "Yorum bulunamadığı için değerlendirme yapılamadı.",
                "aile": "Yorum bulunamadığı için aile uygunluğu doğrulanamadı.",
                "dikkat": "Yorumlara erişilemediği için olası sorunlar bilinmiyor.",
                "skor": None}
    sinir = simdi - timedelta(days=365)
    olumlu_say, olumsuz_say = Counter(), Counter()
    yeni_o, yeni_n = Counter(), Counter()
    tarihler, kaynaklar = [], {}
    yeni_sayi = eski_sayi = 0
    toplam_o = toplam_n = 0
    cocuk_o, cocuk_n = Counter(), Counter()
    for y in yorumlar:
        t = _tarih(y.get("tarih"))
        yeni = (t is None) or t >= sinir
        if t:
            tarihler.append(t)
        if y.get("kaynak"):
            kaynaklar[y["kaynak"]] = y.get("baglanti") or kaynaklar.get(y["kaynak"], "")
        if yeni:
            yeni_sayi += 1
        else:
            eski_sayi += 1
        konular_o, konular_n = set(), set()
        for c in _cumleler(y["metin"]):
            d = cumle_duygusu(c)
            if d == 0:
                continue
            cl = kucuk(c)
            for konu, anah in KONULAR.items():
                if any(a in cl for a in anah):
                    (konular_o if d > 0 else konular_n).add(konu)
        # puan da destek olsun
        p = y.get("puan")
        if p is not None and not konular_o and not konular_n:
            pass
        for k in konular_o:
            olumlu_say[k] += 1
            if yeni:
                yeni_o[k] += 1
        for k in konular_n:
            olumsuz_say[k] += 1
            if yeni:
                yeni_n[k] += 1
        if "Çocuk aktiviteleri" in konular_o:
            cocuk_o["x"] += 1
        if "Çocuk aktiviteleri" in konular_n:
            cocuk_n["x"] += 1
        if konular_o:
            toplam_o += 1
        if konular_n:
            toplam_n += 1

    n = len(yorumlar)
    # Tekrarlanan: en az 2 yorumda geçen konular (yorum sayısı çok azsa 1)
    esik = 2 if n >= 3 else 1
    tekrar_o = [(k, v) for k, v in olumlu_say.most_common() if v >= esik]
    tekrar_n = [(k, v) for k, v in olumsuz_say.most_common() if v >= esik]
    tek_n = [(k, v) for k, v in olumsuz_say.most_common() if v < esik]

    def cumle(liste, bos):
        if not liste:
            return bos
        return "; ".join(f"{k} ({v} yorumda)" for k, v in liste[:6])

    olumlu_ozet = cumle(tekrar_o, "Tekrarlanan belirgin bir olumlu konu bulunamadı.")
    olumsuz_ozet = cumle(tekrar_n, "Tekrarlanan belirgin bir şikâyet bulunamadı.")
    if tek_n and not tekrar_n:
        olumsuz_ozet += " Tek tek dile getirilen: " + ", ".join(k for k, _ in tek_n[:5]) + " (genel sorun olarak değerlendirilmedi)."

    # Skor: olumlu/olumsuz denge + puanlar
    puanlar = [y["puan"] for y in yorumlar if y.get("puan") is not None]
    denge = (sum(olumlu_say.values()) - sum(olumsuz_say.values())) / max(1, sum(olumlu_say.values()) + sum(olumsuz_say.values()))
    skor = 50 + 35 * denge
    if puanlar:
        ort = sum(puanlar) / len(puanlar)
        ort10 = ort if ort <= 10 else ort / 10
        skor = 0.5 * skor + 0.5 * (ort10 * 10)
    skor = max(0, min(100, skor))
    if n < 5:
        skor = 50 + (skor - 50) * (n / 5)  # az yorum = güvenilirlik düşük, 50'ye yaklaştır

    guclu = [k for k, _ in tekrar_o[:3]]
    zayif = [k for k, _ in tekrar_n[:3]]
    genel = f"{n} yorum incelendi. "
    genel += ("Güçlü yönler: " + ", ".join(guclu) + ". ") if guclu else "Belirgin güçlü yön tekrarı yok. "
    genel += ("Zayıf yönler: " + ", ".join(zayif) + ".") if zayif else "Belirgin zayıf yön tekrarı yok."
    if n < 5:
        genel += " (Yorum sayısı az, değerlendirme güvenilir olmayabilir.)"

    if cocuk_o["x"] or cocuk_n["x"]:
        aile = f"Çocuk aktiviteleri hakkında {cocuk_o['x']} olumlu, {cocuk_n['x']} olumsuz yorum var."
    else:
        aile = "Çocuklu aileler hakkında yorumlarda yeterli bilgi bulunamadı."
    dikkat = ", ".join(f"{k} ({v} yorum)" for k, v in tekrar_n[:5]) or "Tekrarlanan belirgin bir sorun bulunamadı."

    tar_arali = ""
    if tarihler:
        tar_arali = f"{min(tarihler):%d.%m.%Y} - {max(tarihler):%d.%m.%Y}"
    elif n:
        tar_arali = "Yorum tarihleri sitelerden alınamadı"

    return {
        "yorum_sayisi": n, "erisilemedi": False,
        "olumlu": dict(olumlu_say), "olumsuz": dict(olumsuz_say),
        "tekrar_olumlu": tekrar_o, "tekrar_olumsuz": tekrar_n,
        "yeni_olumlu": dict(yeni_o), "yeni_olumsuz": dict(yeni_n),
        "yeni_sayisi": yeni_sayi, "eski_sayisi": eski_sayi,
        "tarih_araligi": tar_arali,
        "kaynaklar": [{"kaynak": k, "baglanti": v} for k, v in kaynaklar.items()],
        "ozet_olumlu": olumlu_ozet, "ozet_olumsuz": olumsuz_ozet,
        "genel": genel, "aile": aile, "dikkat": dikkat,
        "skor": round(skor, 1), "yontem": "kural tabanlı",
    }
