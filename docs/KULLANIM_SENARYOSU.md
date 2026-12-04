# Örnek kullanım senaryosu

**Firma:** Orta ölçekli bir metal parça üreticisi (60 çalışan, 25 CNC tezgâhı) ve kendi dağıtımını yapıyor.
**Kullanıcı:** Üretim/operasyon müdürü. Her pazartesi sabahı 15 dakikasını platforma ayırıyor.

Aşağıdaki sayılar demo verisiyle bu bilgisayarda üretilmiştir.

---

## 1. Kurulum (bir kez)

```powershell
cd operasyon-risk-platformu
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m orp kur
```

Firma için müşteri hesabı açılır:

```powershell
.\.venv\Scripts\python -m orp musteri ornek-metal "Örnek Metal A.Ş."
```

Çıktıdaki API anahtarı saklanır; arayüzde ve API'de bununla giriş yapılır.

## 2. Veriyi yükleme

Müdür, bakım sisteminden ya da ERP'den son 3 ayın tezgâh kayıtlarını Excel olarak alır. Kolonlar
şöyle olabilir: `Kayıt No, Tezgah, Kalite, Ortam Sıcaklığı, Proses Sıcaklığı, Devir, Tork, Takım Aşınması, Arıza`.

Arayüzde: **Alan → Üretim**, **Veri yükle ve eğit** → dosyayı seç.
Platform kolonları otomatik eşler (ör. "Takım Aşınması" → `takim_asinmasi_dk`, "Arıza" → `ariza`).
Yanlış eşleşen varsa listeden düzeltilir → **Kaydet**.

Ardından **Modeli eğit** ("Genel modelden transfer" açık). Firmanın sadece birkaç yüz kaydı olsa bile
model, diğer verilerle eğitilmiş genel modelin üzerine kurulduğu için ilk gün kullanılabilir.
Platform, firmanın test verisinde genel model daha iyiyse onu korur.

## 3. Pazartesi sabahı: risk panosu

**Risk panosu** sayfası (demo üretim verisi, 2.000 kayıt):

| Gösterge | Değer |
|---|---|
| Ortalama arıza riski | %1,6 |
| Yüksek riskli kayıt | 28 |
| Beklenen kayıp | ≈ 786.000 TL (arıza başına 25.000 TL varsayımıyla) |

Faktör grafiği riski en çok belirleyenleri gösterir: **takım aşınması, devir, sıcaklık farkı, tork**.
"En riskli kayıtlar" tablosunda ilk sırada: tezgâh L55372, risk %99,96 (devir 1.229 rpm, tork 65,2 Nm,
takım aşınması 209 dk).

## 4. "Ya şöyle olursa?"

Müdür sorar: *"Bütün tezgâhlarda takımları şimdi değiştirsek ne olur?"*
**Ya şöyle olursa?** → "Takım aşınması ayarla" → 0 dk:

| | Önce | Sonra |
|---|---|---|
| Ortalama risk | %1,6 | %0,6 |
| Yüksek riskli | 28 | 12 |
| Beklenen kayıp | ≈ 786.000 TL | ≈ 303.000 TL |

Takım değişimi yüksek riskli kayıtların yarısından fazlasını temizliyor ama hepsini değil. Geri kalanların
nedeni başka.

## 5. Öneri al

**Öneriler** → "Tüm yüksek riskli kayıtlar" → **Öneri üret**:

> Arıza riski: ortalama %98 (28 kayıt, 28 yüksek riskli). Beklenen kayıp ≈ 686.593 TL.
> Başlıca nedenler: aşınma × tork yükü; güç; tork.
> • Yükü azaltıp torku 47,5 Nm'ye çekin → risk %98 → %8.
> • Takımı değiştirin (aşınma 160 dk seviyesine iner) → risk %98 → %35.
> • Devri 1200 rpm'e ayarlayın → risk %98 → %73.
> İlk iki aksiyon birlikte uygulanırsa risk %1'e, beklenen kayıp ≈ 10.305 TL'ye iner.

"Dil modeliyle anlatım" açılırsa aynı sayılar yerel dil modeliyle yönetici özetine çevrilir
(veri bilgisayardan çıkmaz). Sayıları her zaman model üretir.

Müdürün kararı: Bu hafta yüksek riskli tezgâhlarda yük/tork reçetesi kontrolü ve takım değişimi planlanır.

## 6. Diğer alanlar aynı akışla çalışır

**Tedarik (stok tükenme):** Ürün listesini (stok kodu, stok, satış adedi, temin süresi, tedarikçi) yükle.
Etiket gerekmez; dijital ikiz simüle eder. Örnek demo sonucu:

| Senaryo | Ortalama stok tükenme riski | Beklenen kayıp |
|---|---|---|
| Bugün | %63 | ≈ 285.000 TL |
| Tedarikçiler 7 gün gecikirse | %69 | ≈ 363.000 TL |
| Emniyet stoğu %50 artırılırsa | %52 | ≈ 224.000 TL |

Öneri: *"Stoğu %180 artırın + tedarik süresini %50 kısaltın → yüksek riskli ürünlerde risk %97 → %47."*

**Lojistik (gecikme):** Sipariş listesini yükle. Demo sonucu: 3.000 siparişte ortalama gecikme riski
%59. Öneri motoru, "First Class" siparişlerin taahhüt edilen 1 günde hiç teslim edilemediğini ortaya
çıkarır: ya gönderim modu ya da müşteriye verilen teslim sözü değişmeli.

## 7. Başka sistemlerden kullanım (API)

ERP ya da bir otomasyon her gece veriyi gönderip sonuç alabilir:

```powershell
$h = @{ "X-API-Key" = "<firma anahtarı>" }
Invoke-RestMethod http://localhost:8000/v1/uretim/risks?limit=10 -Headers $h
```

```powershell
$h = @{ "X-API-Key" = "<firma anahtarı>" }
$body = @{ llm = $false } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/v1/uretim/recommend -Method Post -Headers $h -Body $body -ContentType "application/json"
```

Tüm uç noktalar: `http://localhost:8000/docs`.
