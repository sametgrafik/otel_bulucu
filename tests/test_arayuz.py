import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OTEL_BULUCU_VERI"] = tempfile.mkdtemp()

from PySide6.QtWidgets import QApplication

from otel_bulucu import motor
from otel_bulucu.arayuz import Ana
from tests.sahte import SahteTarayici
from tests.test_akis import AYAR, siteler_icerik

app = QApplication.instance() or QApplication([])


def test_arayuz_aciliyor_ve_ayar_okuma(tmp_path):
    w = Ana(tmp_path / "u.db")
    assert w.sekmeler.count() == 9
    assert w.butce.value() == 60000
    w.bolge_kutulari["Antalya"].setChecked(True)
    w.bolge_kutulari["Muğla"].setChecked(True)
    w.diger_bolge.setText("Bodrum, Kuşadası")
    w.yetiskin.setValue(2)
    w.cocuk.setValue(2)
    w.cocuk_yas.setText("4, 9")
    w.ozellik_kutulari["Aquapark"].setChecked(True)
    w.butce.setValue(75000)
    a = w.ayarlari_oku()
    assert a["bolgeler"] == ["Antalya", "Muğla", "Bodrum", "Kuşadası"]
    assert a["cocuk_yaslari"] == [4, 9] and a["butce"] == 75000 and a["ozellikler"] == ["Aquapark"]
    assert w.ayarlari_dogrula(a) is None
    w.cocuk_yas.setText("4")
    assert "yaşları" in w.ayarlari_dogrula(w.ayarlari_oku())
    # tek başlat düğmesi
    assert w.btn_baslat.text() == "ARAŞTIRMAYI BAŞLAT"


def test_arayuz_sonuc_gosteriyor(tmp_path):
    w = Ana(tmp_path / "u2.db")
    aid = w.db.arastirma_olustur(AYAR, [s for s in w.db.siteler() if s["ad"] in ("ETS Tur", "Jolly Tur")])
    motor.Arastirma(w.db, aid, tarayici_fabrikasi=lambda: SahteTarayici(siteler_icerik())).calistir()
    w.aktif_aid = aid
    w.yenile()
    assert w.tbl_sira.rowCount() >= 1
    assert w.tbl_fiyat.rowCount() >= 3
    assert "Bulunan otel" in w.lbl_sayilar.text()
    w.yorum_liste.setCurrentRow(0)
    assert "OLUMLU YORUMLAR" in w.yorum_metin.toHtml() or "OLUMLU" in w.yorum_metin.toPlainText()
    assert w.tbl_gecmis.rowCount() == 1
    # site sırası kaydı
    w.site_liste.setCurrentRow(1)
    w._site_tasi(-1)
    assert w.db.siteler()[0]["ad"] == "Jolly Tur"
