"""Gerçek Chromium ile test. Siteler yerine yerel sahte sayfalar kullanılır (ağ isteği yakalanır).
BU, GERÇEK SİTE TESTİ DEĞİLDİR; yalnızca tarayıcı etkileşiminin (kaydırma, 'daha fazla' düğmesi, rapor PDF) çalıştığını gösterir."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OTEL_BULUCU_VERI"] = tempfile.mkdtemp()

from otel_bulucu import motor, sonuc
from otel_bulucu.db import DB
from otel_bulucu.tarayici import Tarayici
from tests.sahte import kart, otel_sayfasi
from tests.test_akis import AYAR, IYI

LISTE = """<html><body><div id=l>%s</div>
<button id=b onclick="ekle()">Daha Fazla Göster</button>
<script>
let n=0;
function ekle(){n++;
 const d=document.createElement('div');
 d.innerHTML=`<div class=kart><a href="/otel/ek-otel-${n}"><h3>Ek Otel ${n}</h3></a><p>Her Şey Dahil çocuk havuzu</p><div>Toplam 7 gece ${40+n}.000 TL</div></div>`;
 document.getElementById('l').appendChild(d);
 if(n>=2) document.getElementById('b').style.display='none';}
</script></body></html>"""


class MockluTarayici(Tarayici):
    def ac(self):
        super().ac()

        def isleyici(route):
            url = route.request.url
            if "antalya-otelleri" in url:
                html = LISTE % kart("Ilk Otel", "Toplam 7 gece 45.000 TL", extra="çocuk havuzu")
            elif "/otel/" in url:
                html = otel_sayfasi(IYI)
            else:
                html = "<html></html>"
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)

        self.ctx.route("**/*", isleyici)
        return self


def test_gercek_tarayici_daha_fazla_ve_yorum(tmp_path):
    db = DB(tmp_path / "g.db")
    ayar = dict(AYAR, max_sayfa=6)
    aid = db.arastirma_olustur(ayar, [s for s in db.siteler() if s["ad"] == "ETS Tur"])
    motor.Arastirma(db, aid, tarayici_fabrikasi=lambda: MockluTarayici(gorunur=False)).calistir()
    adlar = {t["otel_adi"] for t in db.teklifler(aid)}
    assert {"Ilk Otel", "Ek Otel 1", "Ek Otel 2"} <= adlar, adlar
    s = sonuc.sonuclari_hesapla(db, aid)
    assert s["istatistik"]["yorum_analizi_tamam"] >= 3
    assert db.site_durumlari(aid)[0]["durum"] == "tamamlandi"
