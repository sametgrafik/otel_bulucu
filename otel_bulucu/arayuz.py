"""Türkçe, sade PySide6 arayüzü."""
import json
import os
import sys
import traceback
import webbrowser
from datetime import date, timedelta

from PySide6.QtCore import QDate, QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateEdit, QDoubleSpinBox,
                               QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser,
                               QTextEdit, QVBoxLayout, QWidget)

from . import config, rapor, siteler, sonuc, yapay_zeka
from .db import DB
from .motor import Arastirma

DURUM_TR = {"bekliyor": "Sırada", "calisiyor": "Araştırılıyor", "tamamlandi": "Tamamlandı", "hata": "Hata",
            "engellendi": "Engellendi", "atlandi": "Atlandı", "kismen": "Kısmen tamamlandı"}


def ayar_yolu():
    return config.veri_klasoru() / "ayarlar.json"


class Isci(QThread):
    ilerleme = Signal()
    mesaj = Signal(str)
    bitti = Signal(int, str)

    def __init__(self, db_yolu, aid):
        super().__init__()
        self.db_yolu, self.aid, self.motor = db_yolu, aid, None

    def run(self):
        db = DB(self.db_yolu)  # iş parçacığına özel bağlantı
        try:
            self.motor = Arastirma(db, self.aid, ilerleme=lambda d: self.ilerleme.emit(), mesaj=lambda m: self.mesaj.emit(m))
            self.motor.calistir()
            durum = db.arastirma(self.aid)["durum"]
            if durum == "tamamlandi":
                self.mesaj.emit("Rapor oluşturuluyor (PDF ve HTML)...")
                r = rapor.kaydet(db, self.aid)
                self.mesaj.emit(f"Rapor kaydedildi: {r['html']}" + (f" | PDF oluşturulamadı: {r['pdf_hata']}" if r["pdf_hata"] else ""))
            self.bitti.emit(self.aid, durum)
        except Exception:
            self.mesaj.emit("Hata: " + traceback.format_exc()[-400:])
            self.bitti.emit(self.aid, "hata")
        finally:
            db.kapat()

    def durdur(self):
        if self.motor:
            self.motor.durdur()


def tablo(basliklar):
    t = QTableWidget(0, len(basliklar))
    t.setHorizontalHeaderLabels(basliklar)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    t.horizontalHeader().setStretchLastSection(True)
    t.setAlternatingRowColors(True)
    return t


def doldur(t: QTableWidget, satirlar):
    t.setRowCount(len(satirlar))
    for i, s in enumerate(satirlar):
        for j, v in enumerate(s):
            t.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
    t.resizeColumnsToContents()


class Ana(QMainWindow):
    def __init__(self, db_yolu=None):
        super().__init__()
        self.setWindowTitle(f"{config.UYGULAMA_ADI}")
        self.resize(1200, 780)
        self.db_yolu = str(db_yolu or config.db_yolu())
        self.db = DB(self.db_yolu)
        self.isci = None
        self.aktif_aid = None
        self._kur()
        self._ayar_yukle()
        self._siteler_yukle()
        self.zamanlayici = QTimer(self)
        self.zamanlayici.timeout.connect(self.yenile)
        self.zamanlayici.start(3000)
        self._yarim_kontrol()
        self._ai_durum_guncelle()

    # ------------------------------------------------------------------ yerleşim
    def _kur(self):
        merkez = QWidget()
        ana = QVBoxLayout(merkez)
        ust = QHBoxLayout()
        self.btn_baslat = QPushButton("ARAŞTIRMAYI BAŞLAT")
        self.btn_baslat.setMinimumHeight(44)
        f = QFont()
        f.setPointSize(12)
        f.setBold(True)
        self.btn_baslat.setFont(f)
        self.btn_baslat.clicked.connect(self.baslat)
        self.btn_durdur = QPushButton("Durdur")
        self.btn_durdur.setMinimumHeight(44)
        self.btn_durdur.setEnabled(False)
        self.btn_durdur.clicked.connect(self.durdur)
        self.lbl_ai = QLabel("")
        self.lbl_ai.setWordWrap(True)
        ust.addWidget(self.btn_baslat, 3)
        ust.addWidget(self.btn_durdur, 1)
        ust.addWidget(self.lbl_ai, 4)
        ana.addLayout(ust)
        self.sekmeler = QTabWidget()
        ana.addWidget(self.sekmeler, 1)
        self.setCentralWidget(merkez)
        self._sekme_ayarlar()
        self._sekme_siteler()
        self._sekme_panel()
        self._sekme_oteller()
        self._sekme_fiyat()
        self._sekme_yorum()
        self._sekme_siralama()
        self._sekme_raporlar()
        self._sekme_gecmis()

    def _sekme_ayarlar(self):
        w = QWidget()
        g = QGridLayout(w)
        kutu = QGroupBox("Tatil bölgeleri")
        kl = QVBoxLayout(kutu)
        self.bolge_kutulari = {}
        for b in config.BOLGELER:
            c = QCheckBox(b)
            self.bolge_kutulari[b] = c
            kl.addWidget(c)
        self.diger_bolge = QLineEdit()
        self.diger_bolge.setPlaceholderText("Diğer bölgeler (virgülle ayırın, örn: Bodrum, Kuşadası)")
        kl.addWidget(self.diger_bolge)
        g.addWidget(kutu, 0, 0, 2, 1)

        kutu2 = QGroupBox("Tarih, kişi ve bütçe")
        fl = QFormLayout(kutu2)
        bugun = date.today() + timedelta(days=60)
        self.giris = QDateEdit(QDate(bugun.year, bugun.month, bugun.day))
        self.cikis = QDateEdit(QDate(bugun.year, bugun.month, bugun.day).addDays(7))
        for d in (self.giris, self.cikis):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd.MM.yyyy")
        self.yetiskin = QSpinBox()
        self.yetiskin.setRange(1, 10)
        self.yetiskin.setValue(2)
        self.cocuk = QSpinBox()
        self.cocuk.setRange(0, 6)
        self.cocuk_yas = QLineEdit()
        self.cocuk_yas.setPlaceholderText("Çocuk yaşları, virgülle: 4, 9")
        self.butce = QDoubleSpinBox()
        self.butce.setRange(1000, 10_000_000)
        self.butce.setDecimals(0)
        self.butce.setSingleStep(5000)
        self.butce.setSuffix(" TL")
        self.butce.setValue(config.VARSAYILAN_BUTCE)
        fl.addRow("Giriş tarihi", self.giris)
        fl.addRow("Çıkış tarihi", self.cikis)
        fl.addRow("Yetişkin sayısı", self.yetiskin)
        fl.addRow("Çocuk sayısı", self.cocuk)
        fl.addRow("Çocukların yaşları", self.cocuk_yas)
        fl.addRow("Toplam bütçe (konaklamanın toplam fiyatı)", self.butce)
        g.addWidget(kutu2, 0, 1)

        kutu3 = QGroupBox("Otel özellikleri (birden fazla seçilebilir)")
        gl = QGridLayout(kutu3)
        self.ozellik_kutulari = {}
        for i, o in enumerate(config.OZELLIKLER):
            c = QCheckBox(o)
            self.ozellik_kutulari[o] = c
            gl.addWidget(c, i % 9, i // 9)
        g.addWidget(kutu3, 1, 1)
        self.gorunur = QCheckBox("Tarayıcı penceresini görünür aç (önerilir)")
        self.gorunur.setChecked(True)
        self.yz_kutu = QCheckBox("Yerel yapay zekâ kullan (kurulabilirse)")
        self.yz_kutu.setChecked(True)
        alt = QVBoxLayout()
        alt.addWidget(self.gorunur)
        alt.addWidget(self.yz_kutu)
        g.addLayout(alt, 2, 0, 1, 2)
        self.sekmeler.addTab(w, "1. Otel arama ayarları")

    def _sekme_siteler(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.addWidget(QLabel("Siteler yukarıdan aşağıya sırayla araştırılır. Kutuyu kaldırarak siteyi devre dışı bırakabilirsiniz."))
        self.site_liste = QListWidget()
        l.addWidget(self.site_liste)
        h = QHBoxLayout()
        for ad, fn in (("Yukarı", lambda: self._site_tasi(-1)), ("Aşağı", lambda: self._site_tasi(1)),
                       ("Siteyi sil", self._site_sil)):
            b = QPushButton(ad)
            b.clicked.connect(fn)
            h.addWidget(b)
        l.addLayout(h)
        ekle = QHBoxLayout()
        self.yeni_site_ad = QLineEdit()
        self.yeni_site_ad.setPlaceholderText("Site adı")
        self.yeni_site_url = QLineEdit()
        self.yeni_site_url.setPlaceholderText("Adres, örn: https://www.ornek.com")
        b = QPushButton("Site ekle")
        b.clicked.connect(self._site_ekle)
        ekle.addWidget(self.yeni_site_ad)
        ekle.addWidget(self.yeni_site_url, 2)
        ekle.addWidget(b)
        l.addLayout(ekle)
        self.sekmeler.addTab(w, "2. Site seçimi ve sıra")

    def _sekme_panel(self):
        w = QWidget()
        l = QVBoxLayout(w)
        self.lbl_durum = QLabel("Araştırma başlamadı.")
        f = QFont()
        f.setPointSize(11)
        f.setBold(True)
        self.lbl_durum.setFont(f)
        self.lbl_site = QLabel("")
        self.pb = QProgressBar()
        self.lbl_sayilar = QLabel("")
        self.lbl_sayilar.setWordWrap(True)
        self.tbl_siteler = tablo(["Site", "Durum", "Ayrıntı", "Entegrasyon durumu"])
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        for x in (self.lbl_durum, self.lbl_site, self.pb, self.lbl_sayilar, self.tbl_siteler, self.log):
            l.addWidget(x)
        l.setStretch(4, 2)
        l.setStretch(5, 2)
        self.sekmeler.addTab(w, "3. Araştırma kontrol paneli")

    def _sekme_oteller(self):
        self.tbl_oteller = tablo(["Otel", "Bölge", "Site sayısı", "En düşük fiyat", "Durum"])
        self.sekmeler.addTab(self.tbl_oteller, "4. Bulunan oteller")

    def _sekme_fiyat(self):
        self.tbl_fiyat = tablo(["Otel", "Site", "Pansiyon", "Fiyat", "İptal", "Ödeme", "Doğrulandı", "Kontrol zamanı", "Bağlantı"])
        self.tbl_fiyat.cellDoubleClicked.connect(lambda r, c: self._ac_baglanti(self.tbl_fiyat, r, 8))
        w = QWidget()
        l = QVBoxLayout(w)
        l.addWidget(QLabel("Aynı oteller farklı sitelerde eşleştirilir. Yalnızca aynı pansiyon türleri kıyaslanır. Bağlantıyı açmak için çift tıklayın."))
        l.addWidget(self.tbl_fiyat)
        self.sekmeler.addTab(w, "5. Fiyat karşılaştırması")

    def _sekme_yorum(self):
        sp = QSplitter()
        self.yorum_liste = QListWidget()
        self.yorum_metin = QTextBrowser()
        self.yorum_metin.setOpenExternalLinks(True)
        self.yorum_liste.currentRowChanged.connect(self._yorum_goster)
        sp.addWidget(self.yorum_liste)
        sp.addWidget(self.yorum_metin)
        sp.setStretchFactor(1, 3)
        self.sekmeler.addTab(sp, "6. Yorum analizleri")
        self._son_sonuc = None

    def _sekme_siralama(self):
        self.tbl_sira = tablo(["Sıra", "Otel", "Toplam fiyat", "En ucuz site", "Puan", "Neden bu sırada", "Fiyat"])
        self.tbl_sira.cellDoubleClicked.connect(lambda r, c: self._sira_ac(r))
        self.sekmeler.addTab(self.tbl_sira, "7. Sonuç sıralaması")

    def _sekme_raporlar(self):
        w = QWidget()
        l = QVBoxLayout(w)
        self.rapor_liste = QListWidget()
        self.rapor_liste.itemDoubleClicked.connect(lambda it: QDesktopServices.openUrl(QUrl.fromLocalFile(it.data(Qt.UserRole))))
        h = QHBoxLayout()
        b1 = QPushButton("Seçili raporu aç")
        b1.clicked.connect(lambda: self.rapor_liste.currentItem() and QDesktopServices.openUrl(QUrl.fromLocalFile(self.rapor_liste.currentItem().data(Qt.UserRole))))
        b2 = QPushButton("Şimdiki araştırma için rapor oluştur")
        b2.clicked.connect(self.rapor_olustur)
        b3 = QPushButton("Rapor klasörünü aç")
        b3.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(config.rapor_klasoru()))))
        for b in (b1, b2, b3):
            h.addWidget(b)
        l.addWidget(self.rapor_liste)
        l.addLayout(h)
        self.sekmeler.addTab(w, "8. PDF ve HTML raporları")

    def _sekme_gecmis(self):
        w = QWidget()
        l = QVBoxLayout(w)
        self.tbl_gecmis = tablo(["No", "Tarih", "Durum", "Bölgeler", "Bütçe"])
        l.addWidget(self.tbl_gecmis)
        h = QHBoxLayout()
        b = QPushButton("Seçili araştırmayı göster")
        b.clicked.connect(self.gecmis_yukle)
        b2 = QPushButton("Seçili araştırmayı devam ettir")
        b2.clicked.connect(self.gecmis_devam)
        h.addWidget(b)
        h.addWidget(b2)
        l.addLayout(h)
        self.sekmeler.addTab(w, "9. Araştırma geçmişi")

    # ------------------------------------------------------------------ ayarlar
    def ayarlari_oku(self) -> dict:
        bolgeler = [b for b, c in self.bolge_kutulari.items() if c.isChecked()]
        bolgeler += [x.strip() for x in self.diger_bolge.text().split(",") if x.strip()]
        yaslar = []
        for p in self.cocuk_yas.text().replace(";", ",").split(","):
            p = p.strip()
            if p.isdigit():
                yaslar.append(int(p))
        g, c = self.giris.date().toPython(), self.cikis.date().toPython()
        return {"bolgeler": bolgeler, "giris": g.isoformat(), "cikis": c.isoformat(),
                "yetiskin": self.yetiskin.value(), "cocuk": self.cocuk.value(), "cocuk_yaslari": yaslar,
                "butce": self.butce.value(), "ozellikler": [o for o, k in self.ozellik_kutulari.items() if k.isChecked()],
                "gorunur_tarayici": self.gorunur.isChecked(), "yapay_zeka": self.yz_kutu.isChecked(),
                "max_sayfa": 15, "max_yorum_otel": 40}

    def ayarlari_dogrula(self, a: dict) -> str | None:
        if not a["bolgeler"]:
            return "Lütfen en az bir tatil bölgesi seçin."
        if date.fromisoformat(a["cikis"]) <= date.fromisoformat(a["giris"]):
            return "Çıkış tarihi giriş tarihinden sonra olmalı."
        if a["cocuk"] and len(a["cocuk_yaslari"]) != a["cocuk"]:
            return f"{a['cocuk']} çocuk için yaşları yazın (virgülle ayırarak)."
        if a["cocuk"] == 0:
            a["cocuk_yaslari"] = []
        if not any(s["aktif"] for s in self.db.siteler()):
            return "En az bir site seçili olmalı."
        return None

    def _ayar_yukle(self):
        try:
            a = json.loads(ayar_yolu().read_text(encoding="utf-8"))
        except Exception:
            return
        self._forma_yaz(a)

    def _forma_yaz(self, a):
        for b, c in self.bolge_kutulari.items():
            c.setChecked(b in a.get("bolgeler", []))
        self.diger_bolge.setText(", ".join(b for b in a.get("bolgeler", []) if b not in self.bolge_kutulari))
        try:
            g, c = date.fromisoformat(a["giris"]), date.fromisoformat(a["cikis"])
            if g >= date.today():
                self.giris.setDate(QDate(g.year, g.month, g.day))
                self.cikis.setDate(QDate(c.year, c.month, c.day))
        except Exception:
            pass
        self.yetiskin.setValue(a.get("yetiskin", 2))
        self.cocuk.setValue(a.get("cocuk", 0))
        self.cocuk_yas.setText(", ".join(map(str, a.get("cocuk_yaslari", []))))
        self.butce.setValue(a.get("butce", config.VARSAYILAN_BUTCE))
        for o, k in self.ozellik_kutulari.items():
            k.setChecked(o in a.get("ozellikler", []))
        self.gorunur.setChecked(a.get("gorunur_tarayici", True))
        self.yz_kutu.setChecked(a.get("yapay_zeka", True))

    # ------------------------------------------------------------------ siteler
    def _siteler_yukle(self):
        self.site_liste.clear()
        for s in self.db.siteler():
            it = QListWidgetItem(s["ad"] + (f"   ({s['ana']})" if s["ana"] else ""))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if s["aktif"] else Qt.Unchecked)
            it.setData(Qt.UserRole, s["ad"])
            self.site_liste.addItem(it)

    def _siteleri_kaydet(self):
        eski = {s["ad"]: s for s in self.db.siteler()}
        for i in range(self.site_liste.count()):
            it = self.site_liste.item(i)
            s = eski[it.data(Qt.UserRole)]
            self.db.site_kaydet(s["ad"], s["alan"], s["ana"], i + 1, it.checkState() == Qt.Checked)

    def _site_tasi(self, yon):
        r = self.site_liste.currentRow()
        y = r + yon
        if r < 0 or not (0 <= y < self.site_liste.count()):
            return
        it = self.site_liste.takeItem(r)
        self.site_liste.insertItem(y, it)
        self.site_liste.setCurrentRow(y)
        self._siteleri_kaydet()

    def _site_sil(self):
        it = self.site_liste.currentItem()
        if it and QMessageBox.question(self, "Siteyi sil", f"{it.data(Qt.UserRole)} silinsin mi?") == QMessageBox.Yes:
            self.db.site_sil(it.data(Qt.UserRole))
            self._siteler_yukle()

    def _site_ekle(self):
        ad, url = self.yeni_site_ad.text().strip(), self.yeni_site_url.text().strip()
        if not ad or not url.startswith("http"):
            QMessageBox.information(self, "Site ekle", "Site adı ve http(s) ile başlayan adres yazın.")
            return
        from urllib.parse import urlparse
        self.db.site_kaydet(ad, urlparse(url).netloc, url.rstrip("/"), len(self.db.siteler()) + 1, True)
        self.yeni_site_ad.clear()
        self.yeni_site_url.clear()
        self._siteler_yukle()

    # ------------------------------------------------------------------ araştırma
    def _yarim_kontrol(self):
        aid = self.db.son_yarim_arastirma()
        if aid:
            self.aktif_aid = aid
            self.mesaj_yaz("Yarım kalmış bir araştırma bulundu. 'ARAŞTIRMAYI BAŞLAT' ile kaldığı yerden devam edebilir veya yeni araştırma başlatabilirsiniz.")
            self.yenile()

    def baslat(self):
        if self.isci and self.isci.isRunning():
            return
        self._siteleri_kaydet()
        yarim = self.db.son_yarim_arastirma()
        if yarim and (self.db.arastirma(yarim)["durum"] in ("durduruldu", "calisiyor")):
            m = QMessageBox(self)
            m.setWindowTitle("Yarım kalan araştırma")
            m.setText("Yarım kalmış bir araştırma var. Ne yapmak istersiniz?")
            devam = m.addButton("Kaldığı yerden devam et", QMessageBox.AcceptRole)
            yeni = m.addButton("Yeni araştırma başlat", QMessageBox.DestructiveRole)
            m.addButton("Vazgeç", QMessageBox.RejectRole)
            m.exec()
            if m.clickedButton() == devam:
                return self._calistir(yarim)
            if m.clickedButton() != yeni:
                return
        a = self.ayarlari_oku()
        hata = self.ayarlari_dogrula(a)
        if hata:
            QMessageBox.warning(self, "Eksik bilgi", hata)
            self.sekmeler.setCurrentIndex(0)
            return
        ayar_yolu().write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        aid = self.db.arastirma_olustur(a, self.db.siteler(sadece_aktif=True))
        self._calistir(aid)

    def _calistir(self, aid):
        self.aktif_aid = aid
        self.isci = Isci(self.db_yolu, aid)
        self.isci.ilerleme.connect(self.yenile)
        self.isci.mesaj.connect(self.mesaj_yaz)
        self.isci.bitti.connect(self._bitti)
        self.btn_baslat.setEnabled(False)
        self.btn_durdur.setEnabled(True)
        self.sekmeler.setCurrentIndex(2)
        self.isci.start()
        self.mesaj_yaz("Araştırma başladı.")

    def durdur(self):
        if self.isci:
            self.btn_durdur.setEnabled(False)
            self.mesaj_yaz("Durduruluyor, lütfen bekleyin...")
            self.isci.durdur()

    def _bitti(self, aid, durum):
        self.btn_baslat.setEnabled(True)
        self.btn_durdur.setEnabled(False)
        self.yenile()
        self._rapor_listesi()
        if durum == "tamamlandi":
            QMessageBox.information(self, "Araştırma bitti", "Araştırma tamamlandı. Sonuçları 7. sekmede ve raporlarda görebilirsiniz.")

    def mesaj_yaz(self, m):
        from datetime import datetime
        self.log.append(f"[{datetime.now():%H:%M:%S}] {m}")

    def _ai_durum_guncelle(self):
        if yapay_zeka.kullanilabilir():
            self.lbl_ai.setText("Yerel yapay zekâ: hazır")
        else:
            self.lbl_ai.setText("Yerel yapay zekâ: hazır değil (analiz kural tabanlı yapılır). İlk araştırmada otomatik kurulum denenir.")
            if self.yz_kutu.isChecked() and not getattr(self, "_ai_denendi", False):
                self._ai_denendi = True
                yapay_zeka.arka_planda_hazirla(lambda m: self.lbl_ai.setText("Yapay zekâ: " + m))

    # ------------------------------------------------------------------ yenileme
    def yenile(self):
        aid = self.aktif_aid
        self._rapor_listesi()
        self._gecmis_yenile()
        if not aid:
            return
        ar = self.db.arastirma(aid)
        if not ar:
            return
        sd = self.db.site_durumlari(aid)
        durum_tr = {"hazir": "Hazır", "calisiyor": "Araştırma devam ediyor", "durduruldu": "Durduruldu (devam ettirilebilir)",
                    "tamamlandi": "Araştırma tamamlandı"}.get(ar["durum"], ar["durum"])
        self.lbl_durum.setText(f"Araştırma no {aid}: {durum_tr}")
        calisan = next((x["site"] for x in sd if x["durum"] == "calisiyor"), "")
        sirada = [x["site"] for x in sd if x["durum"] == "bekliyor"]
        self.lbl_site.setText(f"Şu an: {calisan or '-'}    |    Sırada: {', '.join(sirada) if sirada else '-'}")
        bitti = sum(1 for x in sd if x["durum"] in ("tamamlandi", "hata", "engellendi", "atlandi", "kismen"))
        self.pb.setValue(int(100 * bitti / max(1, len(sd))) if ar["durum"] != "tamamlandi" else 100)
        s = sonuc.sonuclari_hesapla(self.db, aid)
        self._son_sonuc = s
        i = s["istatistik"]
        self.lbl_sayilar.setText(
            f"Bulunan otel: {i['bulunan_otel']}   |   Bütçeye uygun: {i['uygun_otel']}   |   Elenen: {i['elenen_otel']}   |   "
            f"Fiyat karşılaştırması yapılan: {i['fiyat_karsilastirma']}   |   Yorum analizi tamamlanan: {len(self.db.analizler(aid))}   |   "
            f"Tamamlanma: %{self.pb.value()}")
        doldur(self.tbl_siteler, [(x["site"], DURUM_TR.get(x["durum"], x["durum"]), x["mesaj"], siteler.dogrulama_metni(x["site"])) for x in sd])
        # bulunan oteller
        tum = eslestirme_grup(self.db, aid)
        doldur(self.tbl_oteller, tum)
        # fiyat karşılaştırma
        satir = []
        for o in s["uygun"] + s["elenen_butce"] + s["elenen_ozellik"]:
            for t in sorted(o["tum_teklifler"], key=lambda x: x["fiyat"]):
                satir.append((o["ad"], t["site"], t["pansiyon"], f"{t['fiyat']:,.0f} TL".replace(",", "."), t["iptal_kosulu"],
                              t["odeme_kosulu"], "Evet" if t["dogrulandi"] else "HAYIR", t["kontrol_zamani"], t["baglanti"]))
        doldur(self.tbl_fiyat, satir)
        # yorumlar
        self._yorum_listesi(s)
        # sıralama
        doldur(self.tbl_sira, [(o["sira"], o["ad"], f"{o['en_ucuz']['fiyat']:,.0f} TL".replace(",", "."), o["en_ucuz"]["site"], o["puan"], o["neden"],
                               "Doğrulandı" if o["dogrulandi"] else "Doğrulanamadı") for o in s["uygun"]])

    def _yorum_listesi(self, s):
        sec = self.yorum_liste.currentRow()
        self.yorum_liste.blockSignals(True)
        self.yorum_liste.clear()
        for o in s["uygun"]:
            self.yorum_liste.addItem(f"{o['sira']}. {o['ad']} ({o['analiz'].get('yorum_sayisi', 0)} yorum)")
        self.yorum_liste.blockSignals(False)
        if 0 <= sec < self.yorum_liste.count():
            self.yorum_liste.setCurrentRow(sec)

    def _yorum_goster(self, r):
        if not self._son_sonuc or r < 0 or r >= len(self._son_sonuc["uygun"]):
            return
        from html import escape as e
        o = self._son_sonuc["uygun"][r]
        a = o["analiz"]
        kay = "".join(f"<li><a href='{e(k['baglanti'])}'>{e(k['kaynak'])}</a></li>" for k in a.get("kaynaklar", []))
        self.yorum_metin.setHtml(
            f"<h2>{e(o['ad'])}</h2><p><b>İncelenen yorum:</b> {a['yorum_sayisi']} &nbsp; <b>Tarih aralığı:</b> {e(a['tarih_araligi'])}</p>"
            f"<h3 style='color:green'>OLUMLU YORUMLAR</h3><p>{e(a.get('ai_olumlu') or a['ozet_olumlu'])}</p>"
            f"<h3 style='color:#b3261e'>OLUMSUZ YORUMLAR</h3><p>{e(a.get('ai_olumsuz') or a['ozet_olumsuz'])}</p>"
            f"<h3>GENEL YORUM DEĞERLENDİRMESİ</h3><p>{e(a['genel'])}</p>"
            f"<h3>AİLE TATİLİNE UYGUNLUK</h3><p>{e(a.get('ai_aile') or a['aile'])}</p>"
            f"<h3>DİKKAT EDİLMESİ GEREKENLER</h3><p>{e(a['dikkat'])}</p><h3>Kaynaklar</h3><ul>{kay or '<li>Yok</li>'}</ul>")

    def _ac_baglanti(self, tablo_, r, c):
        it = tablo_.item(r, c)
        if it and it.text().startswith("http"):
            webbrowser.open(it.text())

    def _sira_ac(self, r):
        if self._son_sonuc and r < len(self._son_sonuc["uygun"]):
            u = self._son_sonuc["uygun"][r]["en_ucuz"].get("baglanti")
            if u:
                webbrowser.open(u)

    # ------------------------------------------------------------------ raporlar / geçmiş
    def _rapor_listesi(self):
        liste = sorted(config.rapor_klasoru().glob("otel_raporu_*"), reverse=True)
        mevcut = [self.rapor_liste.item(i).data(Qt.UserRole) for i in range(self.rapor_liste.count())]
        if mevcut == [str(p) for p in liste]:
            return
        self.rapor_liste.clear()
        for p in liste:
            it = QListWidgetItem(p.name)
            it.setData(Qt.UserRole, str(p))
            self.rapor_liste.addItem(it)

    def rapor_olustur(self):
        if not self.aktif_aid:
            QMessageBox.information(self, "Rapor", "Önce bir araştırma başlatın veya geçmişten seçin.")
            return
        self.mesaj_yaz("Rapor oluşturuluyor...")
        QApplication.processEvents()
        r = rapor.kaydet(self.db, self.aktif_aid)
        self.mesaj_yaz(f"Rapor: {r['html']}" + (f" (PDF oluşturulamadı: {r['pdf_hata']})" if r["pdf_hata"] else ""))
        self._rapor_listesi()

    def _gecmis_yenile(self):
        ar = self.db.arastirmalar()
        satir = []
        for a in ar:
            ay = json.loads(a["ayarlar"])
            satir.append((a["id"], a["olusturma"], a["durum"], ", ".join(ay["bolgeler"]), f"{ay['butce']:,.0f} TL"))
        doldur(self.tbl_gecmis, satir)

    def _secili_gecmis(self):
        r = self.tbl_gecmis.currentRow()
        return int(self.tbl_gecmis.item(r, 0).text()) if r >= 0 else None

    def gecmis_yukle(self):
        aid = self._secili_gecmis()
        if aid:
            self.aktif_aid = aid
            self._forma_yaz(self.db.arastirma(aid)["ayarlar"])
            self.yenile()
            self.sekmeler.setCurrentIndex(6)

    def gecmis_devam(self):
        aid = self._secili_gecmis()
        if aid and not (self.isci and self.isci.isRunning()):
            self.db.arastirma_durum(aid, "durduruldu")
            self._calistir(aid)

    def closeEvent(self, ev):
        if self.isci and self.isci.isRunning():
            if QMessageBox.question(self, "Çıkış", "Araştırma sürüyor. Çıkarsanız araştırma durdurulur ve daha sonra kaldığı yerden devam edebilir. Çıkılsın mı?") != QMessageBox.Yes:
                ev.ignore()
                return
            self.isci.durdur()
            self.isci.wait(60000)
        ev.accept()


def eslestirme_grup(db, aid):
    from . import eslestirme
    gr = eslestirme.otelleri_grupla([t for t in db.teklifler(aid) if t.get("fiyat")])
    satir = []
    for ad, g in gr.items():
        en = min(g, key=lambda x: x["fiyat"])
        durum = "Doğrulandı" if en["dogrulandi"] else "Fiyat doğrulanamadı"
        satir.append((g[0]["otel_adi"], g[0]["bolge"], len({t["site"] for t in g}), f"{en['fiyat']:,.0f} TL".replace(",", "."), durum))
    return sorted(satir, key=lambda x: x[0])


def calistir():
    import logging
    logging.basicConfig(filename=str(config.log_yolu()), level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if getattr(sys, "frozen", False):
        os.environ["OTEL_BULUCU_PAKETLI"] = "1"
    app = QApplication(sys.argv)
    app.setApplicationName(config.UYGULAMA_ADI)
    w = Ana()
    w.show()
    return app.exec()
