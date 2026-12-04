# SaaS iş modeli

Durum: TASLAK · Fiyatlar pilot görüşmelerinde doğrulanacak, burada rakam verilmemiştir.

## 1. Değer önerisi (tek cümle)

> "Excel'inizi yükleyin; hangi sipariş gecikecek, hangi makine duracak, hangi ürün tükenecek —
> nedeni, ne yapmanız gerektiği ve kaç TL kurtaracağınızla birlikte, ilk gün görün."

## 2. Hedef müşteri

| Segment | Acı noktası | Giriş alanı |
|---|---|---|
| Üretim KOBİ'si (20–250 çalışan) | Plansız duruş, bakım maliyeti | `uretim` |
| Lojistik / dağıtım firması | Geciken teslimat, müşteri kaybı | `lojistik` |
| Toptan ticaret / e-ticaret | Stoksuzluk, fazla stok | `tedarik` |

İlk 12 ay: tek bölge + tek segment ile odaklanma (pilot firmaların sektörü).

## 3. Paketler (fiyat [teyit])

| Paket | İçerik | Fiyatlandırma ekseni |
|---|---|---|
| Deneme | 14 gün, 1 alan, dosya yükleme, genel model | Ücretsiz |
| Başlangıç | 1 alan, haftalık risk raporu, simülasyon | Aylık sabit |
| Profesyonel | 3 alan, firma modeli (transfer), öneri + LLM özeti, 5 kullanıcı | Aylık + kayıt hacmi |
| Kurumsal | ERP bağlayıcısı, yerel kurulum, SLA, özel alan tanımı | Yıllık sözleşme |

## 4. Gelir dışı metrikler (ürün sağlığı)

- İlk değere ulaşma süresi (yüklemeden ilk risk raporuna): hedef < 10 dk
- Haftalık aktif firma oranı
- "Uygulandı" işaretlenen öneri oranı
- Önlenen kayıp (firmanın beyanı + sistem tahmini)

## 5. Müşteri kazanımı

1. **Pilotlar → referans vaka:** "X firması 3 ayda Y gecikmeyi önceden gördü."
2. **Ücretsiz risk taraması:** Firmanın tek bir Excel'i ile 1 sayfalık rapor (satış görüşmesinin girişi).
3. **Mali müşavir / danışman kanalı:** KOBİ'ye zaten dokunan aracılarla iş birliği.
4. **İçerik:** Sektörel "gecikme/arıza maliyeti" kısa analizleri.

## 6. Rekabet ve konum

| Rakip tipi | Güçlü | Zayıf (bizim fırsat) |
|---|---|---|
| Büyük platformlar (endüstriyel dijital ikiz, bulut IoT) | Kapsam, marka | Pahalı, uzun entegrasyon, bol veri ister |
| ERP içi raporlama | Veriye yakın | Geriye bakar; tahmin ve simülasyon yok |
| Genel BI araçları | Esnek görselleştirme | Model, öneri ve "ne yapmalı" yok |
| Danışmanlık | Derin uzmanlık | Tek seferlik, ölçeklenmez |

Konum: **"KOBİ için, az veriyle, ilk gün çalışan operasyonel risk erken uyarısı."**

## 7. Yol haritası

| Dönem | Ürün |
|---|---|
| Şimdi (v0.1) | 3 alan, dosya yükleme, risk + simülasyon + öneri, API, arayüz |
| 0–3 ay | Pilotlar, kolon eşleme iyileştirme, haftalık e-posta raporu, kullanıcı girişi |
| 3–6 ay | PostgreSQL + nesne deposu, arka plan iş kuyruğu, abonelik/ödeme, ilk ERP bağlayıcısı |
| 6–12 ay | Model sürümleme ve drift izleme, yeni alanlar (kalite/fire, tahsilat riski), yerel kurulum paketi |

## 8. Hukuki / KVKK

- Kişisel veri işlenmez (müşteri adı, e-posta vb. yüklemede alınmaz; eşleme dışı kolonlar atılır).
- Veri işleme sözleşmesi, saklama süresi, silme talebi ucu (yol haritasında).
- Veri Türkiye'de barındırılır; isteyen firmaya yerel kurulum.
