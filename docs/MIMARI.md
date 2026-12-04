# Teknik mimari

## 1. Tasarım ilkeleri

1. **Sektörden bağımsız çekirdek.** Model, simülasyon, öneri, API ve arayüz hiçbir sektörü bilmez;
   sektör bilgisi `DomainSpec` içinde veri olarak durur.
2. **Sayıyı model üretir, LLM sadece anlatır.** Dil modeli kapalıyken de sistem tam çalışır.
3. **Az veriyle ilk gün değer.** Yeni firma, genel modelle hemen skor alır; verisi biriktikçe
   kendi modeline (ince ayar) geçer. Daha iyi olmayan model kaydedilmez.
4. **Veri firmanın.** Varsayılan LLM yereldir; müşteri verisi ayrı klasör/şema; tüm işlemler denetim kaydında.

## 2. Bileşenler

```mermaid
flowchart LR
  subgraph Giris[Veri girişi]
    X[Excel / CSV] --> M[Kolon eşleme<br/>eş anlamlı + bulanık]
    K[Kaggle açık veri] --> P[Hazırlama<br/>kişisel veri temizliği]
  end
  M --> C[(Kanonik tablo<br/>müşteri klasörü)]
  P --> G[(Genel veri)]
  G --> GM[Genel model]
  C --> FT[İnce ayar] 
  GM --> FT --> TM[Firma modeli]
  C --> D[DomainSpec.derive]
  D --> R{Risk motoru}
  TM --> R
  GM -. firma modeli yoksa .-> R
  MC[Monte Carlo ikiz] --> R
  R --> W[What-if<br/>senaryo kolları]
  W --> A[Karşı-olgusal arama<br/>en küçük etkili müdahale]
  R --> S[SHAP nedenler]
  A --> L[LLM anlatım<br/>Ollama / Anthropic / yok]
  S --> L
  L --> UI[Arayüz / API]
```

| Katman | Dosya | Not |
|---|---|---|
| Sektör tanımı | `orp/domains/*.py` | özellikler, hedef, kollar, eş anlamlılar, uzman notları |
| Kolon eşleme | `orp/data/mapping.py` | Türkçe karakter normalize, birebir → bulanık eşleşme, tip dönüşümü |
| Risk modeli | `orp/ml/model.py` | LightGBM; zaman varsa zamana göre test ayrımı; AUC, PR-AUC, Brier, lift |
| Açıklama | `contributions()` | LightGBM yerleşik TreeSHAP (`pred_contrib`) |
| Transfer | `train(init_bundle=...)` | genel modelin ağaçlarının üzerine düşük öğrenme oranıyla ek ağaç |
| Dijital ikiz | `orp/twin/simulator.py` | kanonik tablo → kollar → türetme → skor |
| Tedarik ikizi | `orp/twin/supply.py` | Gamma temin süresi × Poisson talep, 2 fazlı ufuk, kayıp adet |
| Öneri | `orp/advisor/recommend.py` | her kol için ızgara; kazancın %90'ını sağlayan en küçük değişiklik |
| Servis | `orp/service.py` | API ve arayüzün ortak iş mantığı |
| API | `orp/api/main.py` | FastAPI, API anahtarı, müşteri izolasyonu, denetim kaydı |
| Arayüz | `orp/ui/app.py` | Streamlit, 5 sayfa |

## 3. Çok müşterili (multi-tenant) yapı

- Her müşterinin verisi ve modeli: `storage/tenants/<id>/<alan>/` (kimlik regex ile doğrulanır, yol enjeksiyonu yok).
- API anahtarı veritabanında **SHA-256 özeti** olarak tutulur; düz anahtar sadece oluşturulurken bir kez gösterilir.
- Müşteri bir başkasının verisine erişemez (testlerde doğrulanır: `test_musteri_verisi_izole`).
- Tüm yükleme/eğitim/simülasyon/öneri işlemleri `audit` tablosuna yazılır.

## 4. Üretime geçiş için yapılacaklar

| Konu | Prototip | Üretim |
|---|---|---|
| Veritabanı | SQLite | PostgreSQL (`ORP_DB_URL`), satır seviyesinde müşteri ayrımı |
| Dosya deposu | Yerel klasör | S3 uyumlu nesne deposu (Türkiye bölgesi), sunucu tarafı şifreleme |
| Kimlik | API anahtarı | + kullanıcı girişi (OIDC), rol (yönetici/analist/izleyici), anahtar rotasyonu |
| Ağ | HTTP | HTTPS (ters vekil), hız sınırı, CORS kısıtı |
| İş kuyruğu | Senkron | Eğitim ve büyük simülasyonlar için arka plan kuyruğu (RQ/Celery) |
| Gözlemleme | Yok | OpenTelemetry (FastAPI'de hazır, şu an kapalı), hata izleme |
| Dağıtım | Yerel | Docker + tek VM → gerekirse Kubernetes |
| KVKK | Kişisel veri alınmaz | Aydınlatma metni, veri işleme sözleşmesi, saklama süresi, silme talebi ucu |
| Model yönetimi | Tek sürüm | Sürümleme, veri kayması (drift) izleme, otomatik yeniden eğitim |
| ERP bağlantısı | Dosya yükleme | Yaygın ERP'ler için zamanlanmış çekme bağlayıcıları |

## 5. Performans (bu bilgisayarda ölçülen)

| İşlem | Süre |
|---|---|
| Genel modeller (lojistik 140 bin + üretim 8 bin satır) | ~7 sn |
| 3.000 kayıt risk skoru | < 1 sn |
| Tedarik ikizi, 100 SKU × 4.000 senaryo | ~0,2 sn |
| Öneri araması (500 kayıt) | ~1 sn |
| Yerel LLM anlatımı (qwen3.5:9b, CPU) | ~30–60 sn |
