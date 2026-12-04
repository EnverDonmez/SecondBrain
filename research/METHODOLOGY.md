# Yöntem

Analiz birimi kullanıcıya ait bağımsız görev/trajectory'dir. Tek görevin correction denemeleri veya aynı sabit fixture'ın tekrarları yeni bağımsız örnek değildir. Kullanıcı verisi yerine lisansı kontrol edilmiş anonim/sentetik veri; hata türü ve görev ailesi tabakaları kullanılır. Sonradan gerçek kişisel veri eklenmesi ayrıca yetkili olmalıdır.

İki deney rejimi ayrı raporlanır: (1) eşit token/maliyet/araç bütçesi; (2) her sistemin doğal correction/validation maliyeti. Model adı/sürümü, provider revision, sampling, seed desteği, araçlar, context/output sınırları, veri/config/code hash'leri ve evaluator sürümü saklanır. Judge modeli generation modelinden bağımsız seçilse bile evaluator bias sıfır kabul edilmez; deterministik kontroller ve kör insan alt örneğiyle kontrol edilir.

Development kurallar/validator geliştirmesi; validation seçim/kalibrasyon; final test kilitli holdout'tur. Test cevapları veya değerlendirme hataları training/prevention store'a yazılmaz. H4/H5 için yalnız training errors önleme dönüşür; holdout'ta öğrenme dondurulur. Yanlış genelleme/negatif transfer görevleri ayrıca eklenir.

Oranlar ve mutlak fark için paired bootstrap veya uygun paired binary test; bağımsız binomial örnek için Wilson interval; görev ailesi/model clustering'i varsa cluster bootstrap düşünülür. Gerekli örneklem pilot varyans ve minimum anlamlı etkiyle hesaplanır; küçük örnekte anlamlılık iddiası yoktur. Çoklu H1–H6 analizinde düzeltme ve keşifsel analiz ayrımı protokole yazılır.

Ölçülmemiş değer None/UNMEASURED; eksik yanıt, engellenen görev ve provider failure ayrı raporlanır. Latency yükleme/ısınma koşullarıyla, API maliyeti gerçek usage/fiyat sürümüyle hesaplanır. Bu oturum yalnız implementation test ve offline plumbing sağlar.
