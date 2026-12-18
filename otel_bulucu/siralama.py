"""Otelleri toplam fiyat, yorum ve özellik uyumuna göre sıralar."""


def puanla(fiyat: float, butce: float, skor_yorum: float | None, ozellik_orani: float,
           yorum_sayisi: int, aile_cocuk: bool) -> tuple[float, dict]:
    # fiyat-performans: bütçenin altında ne kadar tasarruf (ama ucuz = en iyi değil)
    oran = fiyat / butce if butce else 1
    fiyat_puani = 100 * (1 - min(1.0, oran)) * 0.5 + 50 * (1 if oran <= 1 else 0)
    yorum_p = skor_yorum if skor_yorum is not None else 40  # yorum yoksa hafif ceza
    guven = min(1.0, yorum_sayisi / 10)
    yorum_p = 50 + (yorum_p - 50) * (0.5 + 0.5 * guven)
    ozellik_p = ozellik_orani * 100
    # Çocuklu ailede özellik uyumu (çocuk havuzu, aktivite vb.) daha ağır basar
    a_oz = 0.30 if aile_cocuk else 0.20
    toplam = (0.55 - a_oz) * yorum_p + a_oz * ozellik_p + 0.25 * fiyat_puani + 0.20 * yorum_p
    return round(toplam, 1), {"fiyat": round(fiyat_puani, 1), "yorum": round(yorum_p, 1),
                              "ozellik": round(ozellik_p, 1)}
