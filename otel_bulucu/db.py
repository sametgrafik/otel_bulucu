"""SQLite veritabanı: her bulunan veri anında kaydedilir."""
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from . import config

SEMA = """
CREATE TABLE IF NOT EXISTS arastirma (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  olusturma TEXT, ayarlar TEXT, durum TEXT DEFAULT 'hazir', bitis TEXT
);
CREATE TABLE IF NOT EXISTS site_durum (
  arastirma_id INTEGER, site TEXT, sira INTEGER,
  durum TEXT DEFAULT 'bekliyor', mesaj TEXT, bolge_tamam TEXT DEFAULT '[]',
  baslangic TEXT, bitis TEXT,
  PRIMARY KEY (arastirma_id, site)
);
CREATE TABLE IF NOT EXISTS teklif (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  arastirma_id INTEGER, site TEXT, otel_adi TEXT, norm_ad TEXT, bolge TEXT, sehir TEXT,
  fiyat REAL, para TEXT DEFAULT 'TL', pansiyon TEXT, oda TEXT, baglanti TEXT,
  iptal_kosulu TEXT, odeme_kosulu TEXT, vergi_dahil INTEGER, ozellik_metni TEXT,
  puan REAL, kontrol_zamani TEXT, dogrulandi INTEGER DEFAULT 0, not_ TEXT,
  UNIQUE (arastirma_id, site, norm_ad, pansiyon, oda, fiyat)
);
CREATE TABLE IF NOT EXISTS yorum (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  arastirma_id INTEGER, norm_ad TEXT, kaynak TEXT, baglanti TEXT,
  metin TEXT, tarih TEXT, puan REAL,
  UNIQUE (arastirma_id, norm_ad, metin)
);
CREATE TABLE IF NOT EXISTS analiz (
  arastirma_id INTEGER, norm_ad TEXT, veri TEXT,
  PRIMARY KEY (arastirma_id, norm_ad)
);
CREATE TABLE IF NOT EXISTS hata (
  id INTEGER PRIMARY KEY AUTOINCREMENT, arastirma_id INTEGER, site TEXT,
  zaman TEXT, tur TEXT, mesaj TEXT
);
CREATE TABLE IF NOT EXISTS site_ayar (
  ad TEXT PRIMARY KEY, alan TEXT, ana TEXT, sira INTEGER, aktif INTEGER DEFAULT 1
);
"""


def simdi() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class DB:
    def __init__(self, yol: Path | str | None = None):
        self.yol = str(yol or config.db_yolu())
        self._kilit = threading.RLock()
        self.con = sqlite3.connect(self.yol, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(SEMA)
        self._varsayilan_siteler()

    # ---- genel
    def _calistir(self, sql, args=()):
        with self._kilit:
            cur = self.con.execute(sql, args)
            self.con.commit()
            return cur

    def _sorgu(self, sql, args=()):
        with self._kilit:
            return [dict(r) for r in self.con.execute(sql, args).fetchall()]

    def kapat(self):
        with self._kilit:
            self.con.close()

    # ---- siteler
    def _varsayilan_siteler(self):
        if not self._sorgu("SELECT 1 FROM site_ayar LIMIT 1"):
            for s in config.VARSAYILAN_SITELER:
                self._calistir("INSERT INTO site_ayar(ad,alan,ana,sira,aktif) VALUES(?,?,?,?,1)",
                               (s["ad"], s["alan"], s["ana"], s["sira"]))

    def siteler(self, sadece_aktif=False):
        sql = "SELECT * FROM site_ayar" + (" WHERE aktif=1" if sadece_aktif else "") + " ORDER BY sira, ad"
        return self._sorgu(sql)

    def site_kaydet(self, ad, alan, ana, sira, aktif=True):
        self._calistir("INSERT OR REPLACE INTO site_ayar(ad,alan,ana,sira,aktif) VALUES(?,?,?,?,?)",
                       (ad, alan, ana, sira, 1 if aktif else 0))

    def site_sil(self, ad):
        self._calistir("DELETE FROM site_ayar WHERE ad=?", (ad,))

    # ---- araştırma
    def arastirma_olustur(self, ayarlar: dict, siteler: list[dict]) -> int:
        cur = self._calistir("INSERT INTO arastirma(olusturma,ayarlar,durum) VALUES(?,?,'hazir')",
                             (simdi(), json.dumps(ayarlar, ensure_ascii=False)))
        aid = cur.lastrowid
        for i, s in enumerate(siteler, 1):
            self._calistir("INSERT INTO site_durum(arastirma_id,site,sira) VALUES(?,?,?)", (aid, s["ad"], i))
        return aid

    def arastirma(self, aid):
        r = self._sorgu("SELECT * FROM arastirma WHERE id=?", (aid,))
        if not r:
            return None
        r = r[0]
        r["ayarlar"] = json.loads(r["ayarlar"])
        return r

    def arastirmalar(self):
        return self._sorgu("SELECT id, olusturma, durum, bitis, ayarlar FROM arastirma ORDER BY id DESC")

    def son_yarim_arastirma(self):
        r = self._sorgu("SELECT id FROM arastirma WHERE durum IN ('calisiyor','durduruldu','hazir') ORDER BY id DESC LIMIT 1")
        return r[0]["id"] if r else None

    def arastirma_durum(self, aid, durum, bitis=False):
        self._calistir("UPDATE arastirma SET durum=?, bitis=? WHERE id=?",
                       (durum, simdi() if bitis else None, aid))

    def site_durumlari(self, aid):
        return self._sorgu("SELECT * FROM site_durum WHERE arastirma_id=? ORDER BY sira", (aid,))

    def site_durum_yaz(self, aid, site, durum, mesaj="", bolge_tamam=None):
        alanlar, args = ["durum=?", "mesaj=?"], [durum, mesaj]
        if bolge_tamam is not None:
            alanlar.append("bolge_tamam=?")
            args.append(json.dumps(bolge_tamam, ensure_ascii=False))
        if durum == "calisiyor":
            alanlar.append("baslangic=?")
            args.append(simdi())
        if durum in ("tamamlandi", "hata", "engellendi", "atlandi"):
            alanlar.append("bitis=?")
            args.append(simdi())
        args += [aid, site]
        self._calistir(f"UPDATE site_durum SET {', '.join(alanlar)} WHERE arastirma_id=? AND site=?", args)

    def tamamlanan_bolgeler(self, aid, site):
        r = self._sorgu("SELECT bolge_tamam FROM site_durum WHERE arastirma_id=? AND site=?", (aid, site))
        return json.loads(r[0]["bolge_tamam"]) if r else []

    def yarim_siteleri_sifirla(self, aid):
        """Program kapanınca 'calisiyor' kalan siteleri tekrar bekliyor yap (bölge ilerlemesi korunur)."""
        self._calistir("UPDATE site_durum SET durum='bekliyor' WHERE arastirma_id=? AND durum='calisiyor'", (aid,))

    # ---- teklif / yorum
    def teklif_ekle(self, aid, t: dict) -> bool:
        try:
            self._calistir(
                """INSERT INTO teklif(arastirma_id,site,otel_adi,norm_ad,bolge,sehir,fiyat,para,pansiyon,oda,baglanti,
                   iptal_kosulu,odeme_kosulu,vergi_dahil,ozellik_metni,puan,kontrol_zamani,dogrulandi,not_)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (aid, t["site"], t["otel_adi"], t["norm_ad"], t.get("bolge", ""), t.get("sehir", ""),
                 t.get("fiyat"), t.get("para", "TL"), t.get("pansiyon", ""), t.get("oda", ""), t.get("baglanti", ""),
                 t.get("iptal_kosulu", ""), t.get("odeme_kosulu", ""), t.get("vergi_dahil"),
                 t.get("ozellik_metni", ""), t.get("puan"), t.get("kontrol_zamani") or simdi(),
                 1 if t.get("dogrulandi") else 0, t.get("not", "")))
            return True
        except sqlite3.IntegrityError:
            return False

    def teklifler(self, aid):
        return self._sorgu("SELECT * FROM teklif WHERE arastirma_id=?", (aid,))

    def yorum_ekle(self, aid, norm_ad, kaynak, baglanti, metin, tarih=None, puan=None) -> bool:
        try:
            self._calistir("INSERT INTO yorum(arastirma_id,norm_ad,kaynak,baglanti,metin,tarih,puan) VALUES(?,?,?,?,?,?,?)",
                           (aid, norm_ad, kaynak, baglanti, metin, tarih, puan))
            return True
        except sqlite3.IntegrityError:
            return False

    def yorumlar(self, aid, norm_ad=None):
        if norm_ad:
            return self._sorgu("SELECT * FROM yorum WHERE arastirma_id=? AND norm_ad=?", (aid, norm_ad))
        return self._sorgu("SELECT * FROM yorum WHERE arastirma_id=?", (aid,))

    def analiz_yaz(self, aid, norm_ad, veri: dict):
        self._calistir("INSERT OR REPLACE INTO analiz(arastirma_id,norm_ad,veri) VALUES(?,?,?)",
                       (aid, norm_ad, json.dumps(veri, ensure_ascii=False)))

    def analizler(self, aid) -> dict:
        return {r["norm_ad"]: json.loads(r["veri"])
                for r in self._sorgu("SELECT norm_ad, veri FROM analiz WHERE arastirma_id=?", (aid,))}

    def hata_yaz(self, aid, site, tur, mesaj):
        self._calistir("INSERT INTO hata(arastirma_id,site,zaman,tur,mesaj) VALUES(?,?,?,?,?)",
                       (aid, site, simdi(), tur, str(mesaj)[:1000]))

    def hatalar(self, aid):
        return self._sorgu("SELECT * FROM hata WHERE arastirma_id=? ORDER BY id", (aid,))
