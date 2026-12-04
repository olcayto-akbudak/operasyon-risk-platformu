# Transfer öğrenme deneyi sonuçları

Tarih: 2026-12-04 · Betik: `scripts/transfer_deneyi.py` · Ham sonuç: `docs/deney_sonuclari.csv`

Ölçüt: yeni firmanın görülmemiş test verisinde ROC-AUC (ortalama; firmalar × 3 tekrar).

| Alan | Yeni firmanın veri sayısı (n) | Yerel model | Genel model (sıfır veri) | Transfer (genel + ince ayar) | Transfer − yerel | Yerel kurulamayan deneme |
|---|---|---|---|---|---|---|
| lojistik | 100 | 0.539 | 0.776 | 0.761 | +0.222 | 0 |
| lojistik | 300 | 0.62 | 0.776 | 0.754 | +0.134 | 0 |
| lojistik | 1000 | 0.732 | 0.776 | 0.763 | +0.031 | 0 |
| lojistik | 3000 | 0.756 | 0.776 | 0.771 | +0.015 | 0 |
| uretim | 300 | 0.823 | 0.927 | 0.927 | +0.104 | 0 |
| uretim | 1000 | 0.958 | 0.959 | 0.963 | +0.005 | 0 |
| uretim | 2000 | 0.959 | 0.959 | 0.97 | +0.011 | 0 |

## Yorum
- **Yerel kurulamayan deneme**: n satırda hiç arıza/olay örneği olmadığı için firmanın kendi verisiyle model kurulamayan durumlar. Transfer yaklaşımında bu firmalar yine de genel modelle risk skoru alır.
- Kaggle veri setleri sentetik/yarı-sentetiktir ve 'firmalar' aynı üreteçten geldiği için firmalar arası fark gerçek hayattakinden küçüktür. Asıl doğrulama, pilot firmaların gerçek verisiyle bu betiğin aynen tekrar çalıştırılmasıdır.
- İnce ayarın genel modeli geçemediği durumlar için platform, eğitimde firmanın test verisinde iki modeli karşılaştırır ve daha iyi olanı seçer (`service.train_tenant`).
