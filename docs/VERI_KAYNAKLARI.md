# Veri kaynakları

Tüm veriler Kaggle'dan `kagglehub` ile hesap gerektirmeden indirilir (`python -m orp indir`).
Ham dosyalar `data/raw/` altındadır ve git'e eklenmez.

| Alan | Kaggle veri seti | Dosya | Boyut | Lisans |
|---|---|---|---|---|
| lojistik | [shashwatwork/dataco-smart-supply-chain-for-big-data-analysis](https://www.kaggle.com/datasets/shashwatwork/dataco-smart-supply-chain-for-big-data-analysis) | DataCoSupplyChainDataset.csv | 96 MB, 180.519 satır | [teyit: Kaggle sayfası] |
| tedarik | [harshsingh2209/supply-chain-analysis](https://www.kaggle.com/datasets/harshsingh2209/supply-chain-analysis) | supply_chain_data.csv | 100 satır | [teyit: Kaggle sayfası] |
| uretim | [shivamb/machine-predictive-maintenance-classification](https://www.kaggle.com/datasets/shivamb/machine-predictive-maintenance-classification) | predictive_maintenance.csv | 10.000 satır | Kaynak: UCI "AI4I 2020 Predictive Maintenance Dataset" [teyit: lisans] |

> Ticari kullanım ve yayınlarda atıf için her veri setinin lisansı Kaggle sayfasından
> teyit edilmelidir. Ürünün kendisi bu verilere bağımlı değildir; yalnızca genel modelin ilk
> eğitimi ve demo için kullanılır. Pilot sonrası genel model, izinli firma verisiyle yeniden eğitilir.

## Kişisel veri temizliği

DataCo veri setinde (sentetik de olsa) müşteri adı, soyadı, e-posta, şifre ve açık adres kolonları
bulunur. Bunlar `orp/domains/lojistik.py` içindeki `COLUMN_MAP`'e **bilinçli olarak alınmaz**; işlenmiş
veride ve modellerde yer almaz.

## Hazırlama kararları

| Alan | Karar | Neden |
|---|---|---|
| lojistik | "Shipping canceled" satırları çıkarıldı (7.754) | İptal edilen sevkiyatın gecikme etiketi anlamsız |
| lojistik | Gerçek teslim günü, teslim durumu, sipariş durumu özellik olarak **kullanılmaz** | Hedefi sızdırır (bilgi sızıntısı) |
| lojistik | Taahhüt edilen gün özellik değil | Gönderim modunun birebir karşılığı |
| lojistik | Zamana göre test ayrımı (son %20) | Gerçek kullanımda gelecek tahmin edilir |
| uretim | `Target` hedef; `Failure Type` kullanılmaz | Arıza tipi hedefi sızdırır |
| uretim | Türetilmiş: sıcaklık farkı, güç, aşınma × tork | Fiziksel arıza mekanizmalarıyla uyumlu |
| tedarik | Satış dönemi 180 gün varsayıldı | Veri setinde belirtilmemiş |
| tedarik | Tedarikçi değişkenliği muayene sonucundan türetildi | Teslim süresi geçmişi yok |
