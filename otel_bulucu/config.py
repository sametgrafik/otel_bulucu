"""Ayarlar, sabitler ve veri yolları."""
import os
import sys
from pathlib import Path

UYGULAMA_ADI = "Otel Bulucu AI"


def veri_klasoru() -> Path:
    """Veritabanı ve raporların saklandığı klasör (kullanıcının Belgeler klasörü altında)."""
    ozel = os.environ.get("OTEL_BULUCU_VERI")
    if ozel:
        p = Path(ozel)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA", str(Path.home()))) / "OtelBuluciAI"
    else:
        p = Path.home() / ".otel_bulucu_ai"
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_yolu() -> Path:
    return veri_klasoru() / "otel_bulucu.db"


def rapor_klasoru() -> Path:
    p = veri_klasoru() / "raporlar"
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_yolu() -> Path:
    return veri_klasoru() / "program.log"


BOLGELER = ["Antalya", "Muğla", "İzmir", "Aydın", "Mersin", "Balıkesir", "Çanakkale"]

OZELLIKLER = [
    "Her şey dahil", "Alkollü her şey dahil", "Ultra her şey dahil",
    "Denize sıfır", "Denize yakın", "Özel plaj", "Açık havuz", "Kapalı havuz",
    "Aquapark", "Animasyon", "Canlı müzik", "Günlük etkinlikler",
    "Akşam etkinlikleri", "Çocuk aktiviteleri", "Çocuk havuzu", "Aile dostu",
    "Eğlence programları", "Plaj özellikleri",
]

# Her özelliği otel metninde ararken kullanılacak anahtar sözcükler (küçük harf).
OZELLIK_ANAHTARLARI = {
    "Her şey dahil": ["her şey dahil", "herşey dahil", "all inclusive", "ultra her şey"],
    "Alkollü her şey dahil": ["alkollü", "alkol dahil", "yerli ve yabancı alkol", "alcohol"],
    "Ultra her şey dahil": ["ultra her şey", "ultra herşey", "ultra all inclusive", "ultra all"],
    "Denize sıfır": ["denize sıfır", "deniz kıyısında", "beachfront", "plaja sıfır"],
    "Denize yakın": ["denize yakın", "denize yürüme", "plaja yakın", "denize sıfır"],
    "Özel plaj": ["özel plaj", "private beach", "kendi plaj"],
    "Açık havuz": ["açık havuz", "outdoor pool", "havuz"],
    "Kapalı havuz": ["kapalı havuz", "indoor pool", "ısıtmalı kapalı"],
    "Aquapark": ["aquapark", "aqua park", "su kaydırağı", "kaydırak", "waterslide"],
    "Animasyon": ["animasyon", "animation", "entertainment team"],
    "Canlı müzik": ["canlı müzik", "live music", "canlı performans"],
    "Günlük etkinlikler": ["günlük etkinlik", "gün boyu aktivite", "gündüz aktivite", "günlük aktivite"],
    "Akşam etkinlikleri": ["akşam etkinlik", "akşam show", "gece show", "akşam eğlence", "gece eğlence"],
    "Çocuk aktiviteleri": ["çocuk aktivite", "çocuk kulübü", "mini club", "miniclub", "kids club", "çocuk animasyon"],
    "Çocuk havuzu": ["çocuk havuzu", "kids pool", "bebek havuzu"],
    "Aile dostu": ["aile", "family", "çocuk dostu"],
    "Eğlence programları": ["eğlence program", "show", "gösteri", "disko", "disco", "eğlence"],
    "Plaj özellikleri": ["plaj", "beach", "şezlong", "şemsiye"],
}

VARSAYILAN_BUTCE = 60000

# Siteler: ad, taban adres, arama adres kalıbı (doğrulanmamış), varsayılan sıra
VARSAYILAN_SITELER = [
    {"ad": "ETS Tur", "alan": "etstur.com", "ana": "https://www.etstur.com", "sira": 1},
    {"ad": "Jolly Tur", "alan": "jollytur.com", "ana": "https://www.jollytur.com", "sira": 2},
    {"ad": "Tatilbudur", "alan": "tatilbudur.com", "ana": "https://www.tatilbudur.com", "sira": 3},
    {"ad": "Setur", "alan": "setur.com.tr", "ana": "https://www.setur.com.tr", "sira": 4},
    {"ad": "Booking.com", "alan": "booking.com", "ana": "https://www.booking.com", "sira": 5},
    {"ad": "Otelz", "alan": "otelz.com", "ana": "https://www.otelz.com", "sira": 6},
    {"ad": "Otel Kendi Siteleri", "alan": "", "ana": "", "sira": 7},
]
