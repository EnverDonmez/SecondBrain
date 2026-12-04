# Yerel model deneyine geçiş koşulları

30 Kasım 2026. Bu oturumda model indirilmedi, paid API/routing implementasyonu yapılmadı. Desktop üretim kabulü henüz ayrıca kanıtlanmalıdır; aşağıdakiler gelecek deney hazırlığıdır.

Hedef donanım kullanıcı beyanı: RTX 4080 16 GB VRAM, Ryzen 7 7800X3D, 32 GB RAM. Yerel modelin quantized weights, KV cache, context ve inference runtime toplam belleği birlikte ölçülmelidir. Dosyanın 16 GB'dan küçük olması VRAM'e sığma garantisi değildir; CPU offload latency ve RAM kullanımını değiştirir. Bu belge belirli bir model/quantization için fit veya başarı iddiasında bulunmaz.

Gerekli ModelAdapter: mevcut preflight/invoke sözleşmesi, açık name/version ve immutable model digest, local loopback transport, timeout/cancellation, bounded output/context, capability doğrulaması, gerçek token ölçümü ve maliyet bilinmiyorsa None. OpenAI-compatible endpoint ismi tek başına tool/vision/structured-output uyumluluğunu kanıtlamaz. Fixture adapter ve gerçek yerel runtime ayrı kaydedilir. Harici indirme veya ağ çağrısı opt-in ve açık bütçe gerektirir.

Deney manifesti GPU driver/runtime, OS, quantization, offload, context, sampling/seed, model license/hash, peak VRAM/RAM, cold/warm latency ve tokens/s içermelidir. Donanım telemetrisi gerçek ölçümden gelmeli; tahminler sonuç sütununa yazılmamalıdır. Test sırasında kişisel DB yerine ayrı sentetik fixture ve scoped token kullanılmalıdır.

Önce development harness ve validator bağımsızlığı tamamlanır. Sonra validation ile eşikler belirlenir, kilitli holdout yalnız final değerlendirmede açılır; final hataları prevention learning'e yazılmaz. Baseline/model+memory/model+workflow+validators aynı model/OS/token/context bütçesiyle paired çalıştırılır. Geçerli/geçersiz çıktı, context omission, provenance, compaction, rollback ve client advisory/enforced koşulları ayrı ölçülür. H1–H6 sonuçları gerçek model deneyi yapılıncaya kadar None/UNVERIFIED kalır.
