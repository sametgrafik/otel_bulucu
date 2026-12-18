# Test Sonuçları (Otel Bulucu AI 1.0.0)

Tarih: 18.12.2026 · Ortam: Linux geliştirme ortamı (Windows 11 DEĞİL, gerçek otel sitelerine erişim YOK)

## A. Geçen testler: örnek veri / sahte sayfa testleri (16/16)
**Bunlar gerçek internet araştırması değildir.** Sahte sayfalarla programın mantığı denendi.

| Kontrol | Sonuç |
|---|---|
| Arayüz açılıyor, 9 sekme, tek "Araştırmayı başlat" düğmesi | Geçti |
| Tarih, yetişkin/çocuk sayısı, çocuk yaşları, bütçe ayarlardan doğru okunuyor ve arama adresine doğru giriyor | Geçti |
| Bütçe filtresi (bütçeyi aşan otel elenir) | Geçti |
| Otel özellik filtresi | Geçti |
| Siteler sırayla araştırılıyor | Geçti |
| Fiyatlar anında SQLite'a kaydediliyor | Geçti |
| Aynı otel farklı yazımlarla eşleştiriliyor | Geçti |
| En ucuz teklif doğru bulunuyor; farklı pansiyon türleri karıştırılmıyor | Geçti |
| Fiyat türü (toplam / kişi başı / gecelik) ayrımı; hesaplanan fiyat "doğrulanamadı" işaretleniyor | Geçti |
| CAPTCHA/erişim engeli tespit edilip site atlanıyor, diğer siteler devam ediyor | Geçti |
| Yorumlar okunuyor; olumlu/olumsuz ayrılıyor; tek şikâyet genel sorun sayılmıyor; yorum yoksa "erişilemedi" yazılıyor | Geçti |
| Sıralama (en ucuz = en iyi değil) | Geçti |
| Durdurma ve kaldığı yerden devam (biten site baştan taranmıyor) | Geçti |
| PDF ve HTML rapor oluşuyor, istenen bölümler var | Geçti |
| Gerçek Chromium ile kaydırma, "Daha Fazla Göster" düğmesi, yorum sayfası okuma (siteler yerel sahte sayfayla değiştirilerek) | Geçti |
| PyInstaller paketi Linux'ta üretilip açıldı | Geçti |

## B. Yapılamayan / doğrulanamayan işler (açıkça)
| Konu | Durum |
|---|---|
| **Windows EXE kurulum dosyası** | **Burada üretilemedi.** GitHub Actions hazırlandı (`.github/workflows/exe-olustur.yml`) ama hiç çalıştırılmadı. İlk çalıştırmada hata çıkabilir. |
| **Windows 11'de kurulum** | Denenmedi. |
| **ETS Tur, Jolly Tur, Tatilbudur, Setur, Booking.com, Otelz** | **Gerçek sitelerde test edilemedi.** Arama adresleri ve sayfa okuma yöntemi tahminidir. Sitelerin gerçek yapısıyla çalışmayabilir; çalışmazsa panelde "Hata" görünür. |
| Sitelerde form doldurma, tarih seçici, filtre düğmeleri | Uygulanmadı: tarih/kişi bilgisi arama adresi parametreleriyle gönderiliyor. Sitelerin bu parametreleri kabul edip etmediği doğrulanmadı. Sayfada seçilen tarih görünmezse fiyat "doğrulanamadı" işaretlenir. |
| Otel özelliklerinin sitelerdeki filtrelere uygulanması | Uygulanmadı. Özellikler, otel kartındaki metne göre programda süzülüyor; kartta bilgi yoksa "bilinmiyor" sayılır. |
| Otellerin kendi siteleri | Yalnızca arama motoruyla resmi site bulunup fiyat aranır. Çoğu resmi site fiyat göstermez. Gerçekte test edilmedi. |
| Yerel yapay zekâ (Ollama + qwen2.5:7b) otomatik kurulumu | Kodu yazıldı, Windows'ta **denenmedi**. Çalışmazsa program kural tabanlı analizle devam eder. Yapay zekâ özetleri bu ortamda sahte sunucuyla bile uçtan uca denenmedi. |
| Yorum analizi doğruluğu | Basit kural tabanlıdır (anahtar sözcük). İnce Türkçe anlam, alay vb. yanlış okunabilir. |
| Uykuyu engelleme (Windows) | Kodu var, Windows'ta denenmedi. |
| Bilgisayar yeniden başlayınca kurtarma | Veri SQLite'ta saklanıyor ve devam mantığı test edildi. Gerçek yeniden başlatma denenmedi. |
| Tamamen kapanan programdan "otomatik" devam | Kullanıcı programı açıp "devam et" der; kendiliğinden başlamaz. |
