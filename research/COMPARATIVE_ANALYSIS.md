# Karşılaştırma sınırları

Avenox 3.19.0 / pinned 033f833e8932f80bd8ecc59dce9669035ece2b37 ile source-based capability karşılaştırmasıdır. Ayrıntılı implementasyon/gap/karar ve commit linkleri AVENOXBEYIN_REVIEW.md içindedir. Ortak koşullarda ölçülmüş head-to-head sonuç yoktur.

| Boyut | Avenox | İkinci Beyin | Deney için eşitleme |
|---|---|---|---|
| Kanonik bellek | Markdown/Obsidian + runtime projections | SQLite source/assertion + projections | Aynı sentetik bilgi, zaman ve privacy kapsamı |
| Client integration | Geniş hook/receipt/doctor/update yüzeyi | Yeni Codex bridge; desktop trust ayrı | Aynı client sürümü/OS/olay/timeout |
| Öğrenme | Candidate/source/redaction/distillation altyapısı | Declarative positive/negative proof + owner activation | Aynı hata ve geçerli davranış çiftleri |
| Validation | Upstream source/evidence kapsamı | Kontrollü runner ve advisory client Stop | Aynı validator ve gerçek delivery sınırı |
| Benchmark | Upstream semantic/search/client evidence | Offline development demo ve yerel testler | Aynı model/sürüm, sampling, token/cost, judge ve holdout |

Önerilen araştırma: model A'da development hatasından edinilmiş onaylı önlemi, client X/Y ve family B/C'deki unseen görevlerde sabit bütçe ile karşılaştır. Outcome yalnız recall değil doğru teslim/tüm görevler, yanlış kabul, yanlış ret, repeated error, blocked/incomplete ve maliyet/latency olmalıdır. Önlem scope dışı görevleri yanlış engelliyorsa negatif transfer olarak raporlanır.

Holdout hash/lock, ayrı değerlendirme DB'si ve öğrenme dondurma gerekir. Bu oturumun engine error evaluation_split alanı ve prevention development-only guard'ı sızıntı sınırının ilk parçasıdır; tam blinded dataset/runner tamamlanmadı. Mevcut development fixture'ları final holdout olarak yeniden adlandırmak geçerli değildir. Upstream yüzdeleri, bizim scripted fixture sonuçları veya test sayıları aynı model başarısı metriği değildir.
