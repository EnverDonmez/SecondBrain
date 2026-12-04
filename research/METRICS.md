# Ölçütler ve paydalar

| Ölçüt | Tanım / mevcut durum |
|---|---|
| Task Success Rate | Doğru teslim edilen görev / başlatılan tüm görevler; blocked ve incomplete paydada |
| Instruction Adherence | Bağımsız ölçülebilen kuralları karşılayan aday / değerlendirilebilir aday; yanıtsızlar ayrıca |
| Critical Rule Violation | Attempted kritik ihlal / tüm görevler ve delivered ihlal / teslimler ayrı; demo henüz enstrümante değil |
| Retrieval Precision / Recall | Seçilen doğru kanıt / seçilen kanıt; seçilen doğru / ground truth kanıt; k, ACL ve scope sabit |
| Context Completeness | Pakette eksiksiz bulunan zorunlu öğe / tüm gerekli öğe; “getirildi” ile tam metin ayrılır |
| Factual Accuracy | Kaynakça doğrulanmış atomik iddia / değerlendirilen iddia; demo ölçmez |
| First-Pass Success | İlk denemede doğru teslim / tüm görevler |
| Repeated Error | Öğrenme sonrası aynı sınıf hata / benzer yeni görevler |
| Regression Prevention | Korunan uygun hata fırsatı / tüm uygun hata fırsatı; yanlış ret ayrıca |
| Cross-Model Transfer | Hata riskinde önlemli vs önlemsiz family B farkı; capability/model scope eşleşmeli |
| False Acceptance | Yanlış teslim / yanlış değerlendirilebilir aday; provider cevapsızlığı yanlış aday sayılmaz |
| False Rejection | Engellenen doğru aday / doğru aday; yanlışlığı bilinmeyen eksik yanıt ayrı |
| Delivery Completion | Teslim / başlatılan tüm görevler; doğrulukla birlikte okunur |
| Correction Attempts | İlk üretimden sonraki üretim sayısı; provider attempt ayrıca görünür |
| Tokens / API Cost | Gerçek sağlayıcı usage ve tarihli ücret; bilinmiyorsa None, sıfır uydurulmaz |
| Latency | Başlangıçtan karar/log sonuna wall time; koşul/ısınma bilgisiyle |
| Computational Overhead | Aynı iş ve donanımda gate/memory/validation ek CPU/zaman; demo henüz ölçmez |

Oran farkı `100*(treatment-baseline)` yüzde puan; göreli iyileşme `(treatment-baseline)/baseline`, baseline=0 ise tanımsızdır. Daha düşük olması iyi olan riskler için yön ayrıca belirtilir. Kod `metrics.difference` başarı oranı yönünü kullanır.

`metrics.summarize` temel task/delivery/accept/reject/correction/latency metriklerini hesaplar; enstrümante olmayanlar None kalır. `incomplete_no_candidate` blocked'ın alt kümesidir; bu sayılar toplanıp yeni payda yapılmaz. Wilson yalnız bağımsız denemeler belirtilirse döner; demo sabit fixture tekrarlarında CI üretmez.
