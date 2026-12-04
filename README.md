# Operasyonel Risk Platformu (ORP)

**Şirketin mevcut verisinden, yaşanmadan önce operasyonel sorunları tahmin eden; "ya şöyle olursa"
sorusunu dijital ikizde cevaplayan ve yapay zekâ destekli çözüm önerisi sunan, sektörden bağımsız
karar destek platformu.**

Sürüm 0.1.0 · Çalışan prototip (MVP çekirdeği) · Python 3.11+ (3.13 ile test edildi)

---

## Ne yapar?

| Adım | Soru | Nasıl |
|---|---|---|
| 1. Tahmin | Hangi sipariş gecikecek, hangi makine arızalanacak, hangi ürün stoksuz kalacak? | LightGBM risk modeli veya Monte Carlo dijital ikiz |
| 2. Açıklama | Neden riskli? | Satır bazlı SHAP katkıları + sektör uzman notları |
| 3. Simülasyon | Tedarikçi 7 gün gecikirse / takımı değiştirirsek ne olur? | Senaryo kolları → tüm kayıtlar yeniden hesaplanır |
| 4. Öneri | Ne yapmalıyım, etkisi ne olur? | Kolların dijital ikizde denenmesi (karşı-olgusal arama), en küçük etkili müdahale |
| 5. Anlatım | Yöneticiye tek paragraf | Yerel dil modeli (Ollama) sadece anlatır; **sayıları model üretir, LLM uydurmaz** |

Hazır gelen üç alan (sektör):

| Alan | Problem | Mod | Veri (Kaggle) | Test sonucu |
|---|---|---|---|---|
| `lojistik` | Sevkiyat gecikme riski | ML | DataCo Smart Supply Chain (172.765 kalem) | ROC-AUC 0,78 · PR-AUC 0,86 |
| `uretim` | Makine arıza riski | ML | Machine Predictive Maintenance / AI4I (10.000 kayıt) | ROC-AUC 0,96 · ilk %10'da 8,7× isabet |
| `tedarik` | Stok tükenme riski | Dijital ikiz (Monte Carlo) | Supply Chain Analysis (100 SKU) | Etiket yok → simülasyon |

Sektör bağımsızlığı bir iddia değil, mimarinin kendisidir: çekirdek hiçbir sektörü bilmez, her sektör
tek bir `DomainSpec` dosyasıyla tanımlanır (bkz. [Yeni sektör eklemek](#yeni-sektör-eklemek)).

---

## Hızlı başlangıç (Windows PowerShell)

```powershell
cd operasyon-risk-platformu   # zip'i açtığınız ya da klonladığınız klasör
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m orp kur        # veriyi indirir, hazırlar, genel modelleri eğitir (~1 dk)
.\.venv\Scripts\python -m orp arayuz     # http://localhost:8501
```

API için ikinci bir terminalde:

```powershell
.\.venv\Scripts\python -m orp api        # http://localhost:8000/docs
```

Kaggle verisi `kagglehub` ile **hesap gerektirmeden** indirilir. Demo firması ve anahtarı
(`demo-anahtar`) kurulumda otomatik oluşur — sadece yerel geliştirme içindir.

### Tüm komutlar

| Komut | Ne yapar |
|---|---|
| `python -m orp indir` | Kaggle veri setlerini `data/raw/` altına indirir |
| `python -m orp hazirla` | Ham veriyi kanonik tablolara çevirir (`data/processed/*.parquet`) |
| `python -m orp kur` | indir + hazirla + genel modeller + demo firma |
| `python -m orp deney` | Transfer öğrenme deneyi → `docs/DENEY_SONUCLARI.md` |
| `python -m orp musteri acme "Acme A.Ş."` | Yeni müşteri açar, API anahtarını bir kez yazdırır |
| `python -m orp api` / `arayuz` | Sunucuları başlatır |
| `python -m pytest -q` | 19 test (birim, API uçtan uca, arayüz) |

### Dil modeli (isteğe bağlı)

Varsayılan: yerel **Ollama** (`qwen3.5:9b`) — veri bilgisayardan çıkmaz. Erişilemezse sistem
kural tabanlı metne düşer, hiçbir şey bozulmaz.

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `ORP_LLM_PROVIDER` | `ollama` | `ollama` · `anthropic` · `none` |
| `ORP_OLLAMA_MODEL` | `qwen3.5:9b` | Yerel model |
| `ANTHROPIC_API_KEY` | – | `anthropic` seçilirse |
| `ORP_LLM_TIMEOUT` | `180` | sn (CPU'da yerel model ~30–60 sn sürebilir) |
| `ORP_ADMIN_TOKEN` | `degistir-beni` | **Üretimde mutlaka değiştirin** |
| `ORP_DB_URL` | SQLite | Üretimde PostgreSQL bağlantısı |
| `ORP_STORAGE` | `./storage` | Model ve müşteri verisi klasörü |

---

## API örnekleri

Her istekte `X-API-Key` başlığı gerekir. Tam şema: `http://localhost:8000/docs`.

```powershell
$h = @{ "X-API-Key" = "demo-anahtar" }
Invoke-RestMethod http://localhost:8000/v1/uretim/risks?limit=5 -Headers $h
```

```powershell
$h = @{ "X-API-Key" = "demo-anahtar" }
$body = @{ degisiklik = @{ ek_gecikme_gun = 7 } } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/v1/tedarik/simulate -Method Post -Headers $h -Body $body -ContentType "application/json"
```

| Uç nokta | Açıklama |
|---|---|
| `POST /admin/tenants` | Yeni müşteri (`X-Admin-Token`) |
| `GET /v1/domains` | Alanlar, zorunlu kolonlar, senaryo kolları |
| `POST /v1/{alan}/upload` | CSV/Excel yükle; kolonlar otomatik eşlenir (`mapping` ile ezilebilir) |
| `POST /v1/{alan}/train?transfer=true` | Firma modelini genel modelden ince ayarla eğitir; daha iyi olanı seçer |
| `GET /v1/{alan}/risks` | Özet + en riskli kayıtlar |
| `POST /v1/{alan}/simulate` | `{"degisiklik": {...}, "kayitlar": [...]}` |
| `POST /v1/{alan}/recommend` | Nedenler, aksiyonlar, birlikte etki, yönetici özeti |
| `GET /v1/audit` | Firmanın işlem kaydı |

---

## Mimari

```
Excel/CSV ─► Kolon eşleme ─► Kanonik tablo ─► DomainSpec.derive ─┬─► LightGBM risk modeli ──┐
(müşteri)    (eş anlamlı +                    (türetilmiş          │   (genel → firma        │
              bulanık)                         özellikler)         │    ince ayarı)          ├─► Risk + kayıp (TL)
                                                                   └─► Monte Carlo ikiz ─────┘        │
                                                                                                      ▼
                         Senaryo kolları ─► Dijital ikiz (what-if) ─► Karşı-olgusal arama ─► Öneriler ─► LLM anlatım
```

```
orp/
  domains/      Sektör tanımları (lojistik, uretim, tedarik) — DomainSpec
  data/         Kaggle indirme, hazırlama, kolon eşleme
  ml/           Model (eğitim, tahmin, SHAP, transfer) ve müşteri bazlı model deposu
  twin/         Dijital ikiz: senaryo uygulama, what-if, tedarik Monte Carlo
  advisor/      Neden çıkarımı, aksiyon arama, LLM anlatımı
  api/          FastAPI + müşteri/denetim veritabanı
  ui/           Streamlit arayüzü
  service.py    API ve arayüzün ortak servis katmanı
scripts/        transfer_deneyi.py (Ar-Ge deneyi)
tests/          pytest
docs/           Mimari, teknolojiler, kullanım senaryosu, SaaS iş modeli, veri kaynakları, deney sonuçları
```

Ayrıntı: [docs/MIMARI.md](docs/MIMARI.md)

---

## Ar-Ge bulgusu: az veriyle transfer öğrenme

Yeni bir KOBİ'nin geçmiş verisi azdır. Diğer firmalarla eğitilen genel modelin üzerine ince ayar
yapınca, firmanın sadece kendi verisiyle kurulan modele göre (ROC-AUC):

| Alan | Firmanın veri sayısı | Yerel | Transfer | Fark |
|---|---|---|---|---|
| lojistik | 100 | 0,539 | 0,761 | **+0,222** |
| lojistik | 300 | 0,620 | 0,754 | +0,134 |
| üretim | 300 | 0,823 | 0,927 | **+0,104** |
| üretim | 2000 | 0,959 | 0,970 | +0,011 |

Tam tablo ve dürüst yorum: [docs/DENEY_SONUCLARI.md](docs/DENEY_SONUCLARI.md).

---

## Yeni sektör eklemek

1. `orp/domains/<sektor>.py` içinde bir `DomainSpec` yazın: kimlik kolonu, hedef, sayısal/kategorik
   özellikler, Türkçe etiketler, eş anlamlılar (kolon eşleme için), senaryo kolları, uzman notları.
2. `orp/domains/__init__.py` içindeki `DOMAINS` sözlüğüne ekleyin.
3. Etiketli geçmiş veri varsa `kind="ml"`, yoksa simülasyon modeli yazın (`twin/supply.py` örnek).

Model, API, arayüz, simülasyon ve öneri motoru değişmeden çalışır.

---

## Dokümanlar

| Doküman | İçerik |
|---|---|
| [docs/TEKNOLOJILER.md](docs/TEKNOLOJILER.md) | Kullanılan teknolojiler ve sürümleri |
| [docs/KULLANIM_SENARYOSU.md](docs/KULLANIM_SENARYOSU.md) | Adım adım örnek kullanım |
| [docs/SAAS_IS_MODELI.md](docs/SAAS_IS_MODELI.md) | Ürünleşme, paketler, müşteri kazanımı, yol haritası |
| [docs/MIMARI.md](docs/MIMARI.md) | Teknik mimari, güvenlik, ölçeklenme |
| [docs/VERI_KAYNAKLARI.md](docs/VERI_KAYNAKLARI.md) | Veri setleri, lisanslar, kişisel veri temizliği |
| [docs/DENEY_SONUCLARI.md](docs/DENEY_SONUCLARI.md) | Transfer öğrenme deneyi |

---

## Bilinen sınırlar (dürüst liste)

- **Kaggle verileri sentetik/yarı-sentetiktir.** DataCo'da gecikme büyük ölçüde gönderim moduna bağlıdır
  (First Class siparişlerin %100'ü gecikmiş görünür, çünkü 1 gün taahhüt edilip 2 günde teslim edilmiş).
  Gerçek performans ancak pilot firma verisiyle ölçülür.
- **Tedarik verisinde satış dönemi belirtilmemiş;** 180 gün varsayıldı (`orp/domains/tedarik.py`).
- **Kayıp TL hesapları göstergedir:** lojistikte satış tutarı × risk, üretimde arıza başına 25.000 TL
  varsayılan maliyet × risk. Firma bazında teyit edilmelidir.
- **Öneri motoru korelasyona dayanır, nedensellik iddiası yoktur.** "Gönderim modunu değiştirin" gibi
  öneriler modelin gördüğü ilişkiye dayanır; uygulamadan önce süreç sahibi değerlendirmelidir.
- **Güvenlik prototip seviyesindedir:** API anahtarı + müşteri bazlı klasör izolasyonu var; üretim için
  HTTPS, anahtar rotasyonu, hız sınırı, şifreli depolama, yedekleme gerekir (bkz. MIMARI.md).

---

## Lisans

Telif © 2026 olcayto-akbudak

Bu proje [GNU Affero Genel Kamu Lisansı v3.0 (AGPL-3.0)](LICENSE) ile lisanslanmıştır.

- Kodu kullanabilir, inceleyebilir, değiştirebilir ve dağıtabilirsiniz.
- Değiştirilmiş bir sürümü **ağ üzerinden hizmet olarak (SaaS) sunarsanız**, o sürümün kaynak kodunu
  kullanıcılarınıza aynı lisansla açmak zorundasınız.
- AGPL koşullarına uymadan kapalı kaynak/ticari kullanım isteyenler için ayrı ticari lisans
  telif sahibinden talep edilebilir.

Kaggle veri setleri bu lisansın kapsamında değildir; her birinin kendi lisansı geçerlidir
(bkz. [docs/VERI_KAYNAKLARI.md](docs/VERI_KAYNAKLARI.md)).
