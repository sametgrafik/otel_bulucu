"""PDF ve HTML sonuç raporu."""
import html as _h
import re
from datetime import datetime

from . import config, siteler as _siteler
from .metin import sade


def e(x) -> str:
    return _h.escape("" if x is None else str(x))


def tl(x) -> str:
    return f"{x:,.0f}".replace(",", ".") + " TL"


CSS = """
body{font-family:'Segoe UI',Arial,sans-serif;margin:24px;color:#222;line-height:1.45}
h1{font-size:24px;margin-bottom:4px} h2{border-bottom:2px solid #1a5fb4;padding-bottom:4px;margin-top:28px}
.otel{border:1px solid #bbb;border-radius:6px;padding:12px 16px;margin:14px 0;page-break-inside:avoid}
.otel h3{margin:0 0 6px 0;color:#1a5fb4} .k{color:#555;font-weight:600}
table{border-collapse:collapse;width:100%;margin:6px 0} td,th{border:1px solid #ccc;padding:4px 8px;text-align:left;font-size:13px}
th{background:#eef3fa} .uyari{background:#fff4d6;border:1px solid #e0b84a;padding:4px 8px;border-radius:4px;margin:4px 0}
.ok{color:#1b7a2f} .kotu{color:#b3261e} .kucuk{font-size:12px;color:#555} a{color:#1a5fb4}
"""


def _ayar_ozeti(a: dict) -> str:
    cocuk = f"{a['cocuk']} çocuk (yaşlar: {', '.join(map(str, a.get('cocuk_yaslari', []))) or '-'})" if a["cocuk"] else "çocuk yok"
    return (f"Bölgeler: {', '.join(a['bolgeler'])} | Tarih: {a['giris']} - {a['cikis']} | "
            f"{a['yetiskin']} yetişkin, {cocuk} | Bütçe (toplam): {tl(a['butce'])} | "
            f"Özellikler: {', '.join(a.get('ozellikler', [])) or 'seçilmedi'}")


def _otel_html(o: dict) -> str:
    t, a = o["en_ucuz"], o["analiz"]
    diger = "".join(
        f"<tr><td>{e(x['site'])}</td><td>{tl(x['fiyat'])}</td><td>{e(x.get('pansiyon'))}</td>"
        f"<td>{e(x.get('iptal_kosulu') or '-')}</td><td>{e(x.get('odeme_kosulu') or '-')}</td>"
        f"<td><a href='{e(x.get('baglanti'))}'>Aç</a></td><td class='kucuk'>{e(x.get('kontrol_zamani'))}</td></tr>"
        for x in o["fiyatlar_diger"])
    kaynaklar = "".join(f"<li><a href='{e(k['baglanti'])}'>{e(k['kaynak'])}</a></li>" for k in a.get("kaynaklar", [])) or "<li>Yorum kaynağı yok</li>"
    uyari = "" if o["dogrulandi"] else f"<div class='uyari'>⚠ Fiyat doğrulanamadı: {e(t.get('not_') or t.get('not') or '')}</div>"
    ozel = ", ".join(o["ozellik_ok"]) or "-"
    bilinmez = f" <span class='kucuk'>(doğrulanamayan: {e(', '.join(o['ozellik_bilinmez']))})</span>" if o["ozellik_bilinmez"] else ""
    ai = ""
    if a.get("ai_genel"):
        ai = f"<p><span class='k'>Yapay zekâ değerlendirmesi (yerel model, yalnızca yorumlara dayalı):</span> {e(a['ai_genel'])}</p>"
    else:
        ai = f"<p><span class='k'>Yapay zekâ değerlendirmesi:</span> Yerel yapay zekâ kullanılamadı; kural tabanlı analiz uygulandı. {e(a['genel'])}</p>"
    olumlu = e(a.get("ai_olumlu") or a["ozet_olumlu"])
    olumsuz = e(a.get("ai_olumsuz") or a["ozet_olumsuz"])
    yorum_bilgi = (f"{a['yorum_sayisi']} yorum, tarih aralığı: {e(a['tarih_araligi'])}; son 1 yıl: {a.get('yeni_sayisi', 0)}, daha eski: {a.get('eski_sayisi', 0)}"
                   if not a.get("erisilemedi") else "Yorumlara erişilemedi")
    return f"""
<div class="otel"><h3>{o['sira']}. {e(o['ad'])}</h3>
<p><span class="k">Bölge:</span> {e(o['bolge'])} &nbsp; <span class="k">Toplam fiyat:</span> <b>{tl(t['fiyat'])}</b>
 &nbsp; <span class="k">En ucuz satış sitesi:</span> {e(t['site'])} &nbsp; <span class="k">Puan:</span> {o['puan']}/100</p>
{uyari}
<p><span class="k">En ucuz geçerli rezervasyon bağlantısı:</span> <a href="{e(t['baglanti'])}">{e(t['baglanti'])}</a><br>
<span class="k">Fiyatın kontrol edildiği zaman:</span> {e(t.get('kontrol_zamani'))}</p>
<p><span class="k">Pansiyon:</span> {e(o['en_ucuz_tur'])} &nbsp; <span class="k">Oda:</span> {e(t.get('oda') or 'Bilgi alınamadı')}
 &nbsp; <span class="k">İptal:</span> {e(t.get('iptal_kosulu') or 'Bilgi yok')} &nbsp; <span class="k">Ödeme:</span> {e(t.get('odeme_kosulu') or 'Bilgi yok')}</p>
<p><span class="k">Karşılanan özellikler:</span> {e(ozel)}{bilinmez}</p>
<table><tr><th>Site</th><th>Fiyat</th><th>Pansiyon</th><th>İptal</th><th>Ödeme</th><th>Bağlantı</th><th>Kontrol</th></tr>{diger}</table>
<p class="kucuk">Yalnızca aynı pansiyon türündeki teklifler karşılaştırıldı.</p>
<p class="ok"><span class="k">OLUMLU YORUMLAR:</span> {olumlu}</p>
<p class="kotu"><span class="k">OLUMSUZ YORUMLAR:</span> {olumsuz}</p>
<p><span class="k">GENEL YORUM DEĞERLENDİRMESİ:</span> {e(a['genel'])}</p>
<p><span class="k">AİLE TATİLİNE UYGUNLUK:</span> {e(a.get('ai_aile') or a['aile'])}</p>
<p><span class="k">DİKKAT EDİLMESİ GEREKENLER:</span> {e(a['dikkat'])}</p>
{ai}
<p><span class="k">Neden bu sırada:</span> {e(o['neden'])}</p>
<p class="kucuk"><span class="k">Yorum bilgisi:</span> {yorum_bilgi}</p>
<details open><summary class="kucuk">Yorum kaynakları</summary><ul>{kaynaklar}</ul></details></div>"""


def html_olustur(s: dict, siteler_durum: list[dict], hatalar: list[dict]) -> str:
    ist, a = s["istatistik"], s["ayarlar"]
    ozet = "".join(
        f"<tr><td>{o['sira']}</td><td>{e(o['ad'])}</td><td>{tl(o['en_ucuz']['fiyat'])}</td><td>{e(o['en_ucuz']['site'])}</td>"
        f"<td>{o['puan']}</td><td>{'Doğrulandı' if o['dogrulandi'] else '<b>Doğrulanamadı</b>'}</td></tr>"
        for o in s["uygun"][:10])
    detay = "".join(_otel_html(o) for o in s["uygun"]) or "<p>Bütçeye ve seçilen özelliklere uyan otel bulunamadı.</p>"
    site_satir = "".join(
        f"<tr><td>{e(x['site'])}</td><td>{e(x['durum'])}</td><td>{e(x.get('mesaj'))}</td><td class='kucuk'>{e(_siteler.dogrulama_metni(x['site']))}</td></tr>"
        for x in siteler_durum)
    hata_satir = "".join(f"<tr><td>{e(h['zaman'])}</td><td>{e(h['site'])}</td><td>{e(h['tur'])}</td><td class='kucuk'>{e(h['mesaj'][:200])}</td></tr>" for h in hatalar[:50])
    elenen = "".join(f"<li>{e(o['ad'])} — {e(o['eleme_nedeni'])}</li>" for o in (s["elenen_butce"] + s["elenen_ozellik"])[:80])
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Otel Bulucu AI Raporu</title><style>{CSS}</style></head><body>
<h1>Otel Bulucu AI - Sonuç Raporu</h1>
<p class="kucuk">Oluşturulma: {datetime.now():%d.%m.%Y %H:%M} | Araştırma no: {s['arastirma_id']}</p>
<p>{e(_ayar_ozeti(a))}</p>
<p><b>{ist['bulunan_otel']}</b> otel bulundu, <b>{ist['uygun_otel']}</b> tanesi uygun, <b>{ist['elenen_otel']}</b> tanesi elendi,
<b>{ist['fiyat_karsilastirma']}</b> otelde birden çok sitede fiyat karşılaştırıldı, <b>{ist['yorum_analizi_tamam']}</b> otelin yorumu analiz edildi,
<b>{ist['dogrulanamayan_fiyat']}</b> uygun otelin fiyatı doğrulanamadı.</p>
<h2>En İyi Oteller (özet)</h2>
<table><tr><th>Sıra</th><th>Otel</th><th>Toplam fiyat</th><th>En ucuz site</th><th>Puan</th><th>Fiyat durumu</th></tr>{ozet}</table>
<h2>Otel Ayrıntıları</h2>{detay}
<h2>Elenen Oteller</h2><ul>{elenen or '<li>Yok</li>'}</ul>
<h2>Araştırılan Siteler ve Tamamlanamayan İşlemler</h2>
<table><tr><th>Site</th><th>Durum</th><th>Ayrıntı</th><th>Entegrasyon durumu</th></tr>{site_satir}</table>
<h2>Hata Kayıtları</h2><table><tr><th>Zaman</th><th>Site</th><th>Tür</th><th>Mesaj</th></tr>{hata_satir or '<tr><td colspan=4>Yok</td></tr>'}</table>
<p class="kucuk">Not: Bu rapordaki bilgiler yalnızca sitelerden okunan gerçek verilere dayanır. Doğrulanamayan bilgiler işaretlenmiştir.
Fiyatlar anlık değişebilir; rezervasyon öncesi bağlantıdan kontrol edin.</p></body></html>"""


def kaydet(db, aid: int, pdf_uret: bool = True) -> dict:
    from . import sonuc
    s = sonuc.sonuclari_hesapla(db, aid)
    html = html_olustur(s, db.site_durumlari(aid), db.hatalar(aid))
    damga = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_yol = config.rapor_klasoru() / f"otel_raporu_{aid}_{damga}.html"
    html_yol.write_text(html, encoding="utf-8")
    pdf_yol, pdf_hata = None, None
    if pdf_uret:
        pdf_yol = config.rapor_klasoru() / f"otel_raporu_{aid}_{damga}.pdf"
        try:
            _pdf_playwright(html_yol, pdf_yol)
        except Exception as ex1:
            try:
                _pdf_qt(html, pdf_yol)
            except Exception as ex2:
                pdf_yol, pdf_hata = None, f"{ex1} / {ex2}"
    return {"html": str(html_yol), "pdf": str(pdf_yol) if pdf_yol else None, "pdf_hata": pdf_hata, "sonuc": s}


def _pdf_playwright(html_yol, pdf_yol):
    from .tarayici import Tarayici
    with Tarayici(gorunur=False) as tr:
        tr.sayfa.goto(html_yol.as_uri())
        tr.sayfa.pdf(path=str(pdf_yol), format="A4", print_background=True,
                     margin={"top": "15mm", "bottom": "15mm", "left": "12mm", "right": "12mm"})


def _pdf_qt(html: str, pdf_yol):
    from PySide6.QtGui import QPageSize, QPdfWriter, QTextDocument
    w = QPdfWriter(str(pdf_yol))
    w.setPageSize(QPageSize(QPageSize.A4))
    d = QTextDocument()
    d.setHtml(html)
    d.print_(w)
