# Kullanılan teknolojiler ve sürümleri

Ölçüm tarihi: 2026-12-04 · Geliştirme ortamı: Windows 11 Pro, Python 3.13.17.
Tüm Python paketleri `requirements.txt` içinde sabitlenmiştir (aynı sürümlerle kurulum garanti).

## Çalışma ortamı

| Teknoloji | Sürüm | Ne için |
|---|---|---|
| Python | 3.13.17 (3.11+ yeterli) | Ana dil |
| venv | Python ile gelir | Projeye özel sanal ortam (`.venv`) |
| Git | 2.56.0 | Sürüm kontrolü |
| SQLite | 3.50.4 (Python içinde) | Varsayılan veritabanı (müşteri, denetim kaydı) |
| Ollama | 0.40.19 | Yerel dil modeli sunucusu (isteğe bağlı) |
| qwen3.5:9b (Q4_K_M) | – | Yönetici özeti yazan yerel dil modeli (isteğe bağlı) |

## Veri ve makine öğrenmesi

| Paket | Sürüm | Ne için |
|---|---|---|
| pandas | 3.1.2 | Tablo işleme, kanonik veri |
| numpy | 2.5.5 | Sayısal hesap, Monte Carlo simülasyonu |
| pyarrow | 26.0.1 | Parquet dosya biçimi (işlenmiş veri, müşteri verisi) |
| scikit-learn | 1.9.1 | Eğitim/test ayrımı, metrikler (ROC-AUC, PR-AUC, Brier) |
| LightGBM | 4.7.0 | Risk modeli (gradyan artırmalı karar ağaçları), yerleşik SHAP katkıları, transfer için `init_model` |
| scipy | 1.18.1 | scikit-learn bağımlılığı |
| joblib | 1.6.0 | Model dosyalarını kaydetme/yükleme |
| kagglehub | 1.0.3 | Kaggle veri setlerini hesapsız indirme |
| openpyxl | 3.1.5 | Excel (.xlsx) okuma |

## Sunucu (API) ve veritabanı

| Paket | Sürüm | Ne için |
|---|---|---|
| FastAPI | 0.159.1 | REST API, otomatik `/docs` belgesi |
| Starlette | 1.10.0 | FastAPI'nin altındaki web çatısı |
| Uvicorn (standard) | 0.55.0 | ASGI sunucusu |
| Pydantic | 2.14.4 | İstek/yanıt doğrulama |
| python-multipart | 0.0.34 | Dosya yükleme |
| SQLAlchemy | 2.1.9 | Veritabanı katmanı (SQLite → PostgreSQL geçişi tek ayar) |
| requests | 2.34.2 | Dil modeli çağrıları (Ollama / Anthropic) |

> FastAPI 0.160+ sürümlerinde gelen yerleşik OpenTelemetry katmanı kurulu `opentelemetry-api` ile
> uyumsuz olduğu için FastAPI 0.159.1'de sabitlendi ve telemetri kapatıldı (`orp/api/main.py`).

## Arayüz

| Paket | Sürüm | Ne için |
|---|---|---|
| Streamlit | 1.68.0 | Web arayüzü (5 sayfa) |
| Plotly | 7.2.0 | Grafikler (risk dağılımı, faktörler, önce/sonra) |
| Altair | 6.3.0 | Streamlit bağımlılığı |

## Test

| Paket | Sürüm | Ne için |
|---|---|---|
| pytest | 9.2.0 | 19 test: birim, API uçtan uca, arayüz |
| httpx | 0.29.0 | FastAPI TestClient |
| streamlit.testing (AppTest) | Streamlit ile gelir | Arayüzü tarayıcısız test etme |

## Yöntemler

| Yöntem | Nerede |
|---|---|
| Gradyan artırmalı karar ağaçları (LightGBM) | `orp/ml/model.py` |
| TreeSHAP açıklama (`pred_contrib`) | `contributions()` |
| Transfer öğrenme (genel modelin üzerine ince ayar) | `train(init_bundle=...)` |
| Zamana göre doğrulama, tabakalı rastgele ayrım | `_split()` |
| Monte Carlo simülasyonu (Gamma temin süresi × Poisson talep) | `orp/twin/supply.py` |
| Karşı-olgusal arama (en küçük etkili müdahale) | `orp/advisor/recommend.py` |
| Bulanık kolon eşleme (difflib + eş anlamlılar) | `orp/data/mapping.py` |
| API anahtarı SHA-256 özetleme | `orp/api/db.py` |
