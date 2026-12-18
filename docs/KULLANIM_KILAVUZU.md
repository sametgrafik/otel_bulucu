# Otel Bulucu AI - Kullanım Kılavuzu

Bu kılavuz çok basit yazıldı. Kod veya terminal bilmeniz gerekmez.

## 1. EXE dosyasını nasıl elde ederim? (bir kez yapılır)

EXE dosyası Windows bilgisayarda otomatik üretilir. Bunun için ücretsiz GitHub hesabı yeterlidir.

1. https://github.com adresinde ücretsiz hesap açın.
2. Sağ üstte **+** işaretine basın, **New repository** seçin. Bir ad yazın (örnek: otelbulucu). **Create repository** düğmesine basın.
3. Açılan sayfada **uploading an existing file** bağlantısına basın.
4. Bu proje klasörünün **içindeki her şeyi** (`.github` klasörü dahil) pencereye sürükleyin. **Commit changes** düğmesine basın.
   - `.github` klasörü gizli görünebilir. Windows Gezgini'nde **Görünüm > Göster > Gizli öğeler** seçeneğini açın.
5. Üstteki **Actions** sekmesine girin. **Windows EXE olustur** yazısına basın, sağdaki **Run workflow** düğmesine basın.
6. Yaklaşık 15-25 dakika bekleyin. Yeşil tik çıkınca o çalışmaya basın.
7. En altta **Artifacts** bölümünden **OtelBuluciAI_Kurulum** dosyasını indirin. İçinden `OtelBuluciAI_Kurulum.exe` çıkar.

Kırmızı çarpı çıkarsa: çalışmanın içine girip hata yazısının ekran görüntüsünü bana gönderin.

## 2. Kurulum

1. `OtelBuluciAI_Kurulum.exe` dosyasına çift tıklayın.
2. Windows "Bilinmeyen yayıncı" uyarısı verebilir. **Ek bilgi > Yine de çalıştır** deyin. (Dosya imzalı değildir, bu yüzden uyarı çıkar.)
3. **İleri** düğmelerine basıp kurulumu bitirin. Masaüstünde **Otel Bulucu AI** kısayolu oluşur.

## 3. İlk açılış

- Program ilk açılışta ücretsiz yapay zekâ bileşenini internetten indirmeyi dener (birkaç GB, bir kez). Bu sırada programı kullanabilirsiniz.
- İndirme başarısız olursa program yine çalışır. Yorum analizi yapay zekâsız (kural tabanlı) yapılır.

## 4. Araştırma yapma

1. **1. Otel arama ayarları** sekmesinde bölgeleri, tarihleri, kişi sayısını, bütçeyi ve otel özelliklerini seçin.
   - Çocuk varsa yaşlarını virgülle yazın. Örnek: `4, 9`
   - Bütçe, konaklamanın **toplam** fiyatıdır.
2. İsterseniz **2. Site seçimi** sekmesinde siteleri açıp kapatın, sırayı değiştirin.
3. Üstteki büyük **ARAŞTIRMAYI BAŞLAT** düğmesine basın.
4. Bir tarayıcı penceresi açılır ve siteler sırayla gezilir. **Pencereyi kapatmayın, fareyi ve klavyeyi o pencerede kullanmayın.** Bilgisayar araştırma boyunca uykuya geçmez. Ekranı kapatabilirsiniz.
5. **3. Kontrol paneli** sekmesinden durumu izleyin.
6. Araştırma bitince PDF ve HTML rapor otomatik hazırlanır (**8. sekme**). Sonuçlar **7. sekmede** sıralıdır. Satıra çift tıklarsanız en ucuz satış bağlantısı açılır.

## 5. Durdurma ve devam etme

- **Durdur** düğmesi araştırmayı durdurur.
- Program kapanırsa veya bilgisayar yeniden başlarsa programı açın. **ARAŞTIRMAYI BAŞLAT** deyince "Kaldığı yerden devam et" seçeneği çıkar. Tamamlanan siteler baştan taranmaz.

## 6. Bilmeniz gerekenler

- **CAPTCHA, giriş isteği veya erişim engeli** çıkan site atlanır ve raporda yazılır. Program bu önlemleri aşmaya çalışmaz.
- Sitelerin tasarımı sık değişir. Bir sitede otel bulunamazsa panelde **Hata** görünür ve diğer sitelere devam edilir. Bu durumda ekran görüntüsünü ve `program.log` dosyasını bana gönderin.
- **"Fiyat doğrulanamadı"** yazan fiyatlarda sitenin toplam mı, kişi başı mı fiyat gösterdiği anlaşılamamıştır. Rezervasyondan önce bağlantıya girip kontrol edin.
- Program fiyat veya yorum uydurmaz. Yorum bulunamazsa "yorumlara erişilemedi" yazar.
- Dosyalar şurada saklanır: `C:\Users\<adınız>\AppData\Roaming\OtelBuluciAI`
  (veritabanı, raporlar ve `program.log` burada.)

## 7. Önemli dürüst not

Bu program gerçek internet sitelerinde **henüz test edilmemiştir** (geliştirme ortamından sitelere erişilemedi). Site entegrasyonları ilk gerçek çalıştırmada ortaya çıkacak sorunlar için düzeltme gerektirebilir. Bkz. `docs/TEST_SONUCLARI.md`.
