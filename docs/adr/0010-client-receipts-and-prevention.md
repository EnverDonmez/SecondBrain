# ADR 0010 — Client lifecycle, server receipts ve proof-bound prevention

Tarih 2026-11-30; ilk dilim için kabul.

**Problem:** Memory çağrısı, context injection, rule uygulaması ve teslimat farklı kanıtlar gerektiriyor. Modelin kendi yazdığı başarılı kayıt veya actor=owner beyanı yeterli değil. Gözlem olayları retrieval revision'ını sürekli değiştirebilir; yeni kural öğrenmesi test/approval olmadan güvenilir değil.

**Alternatifler:** Model talimatlarına güvenmek; yeni ayrı telemetry/prevention DB kurmak; mevcut events/audit üzerinde tipli client sözleşmesi ve server attestasyonu. İlk seçenek ölçülemez, ikincisi ACL/erasure/version kopyalaması yaratır. Üçüncü seçildi.

**Karar:** ModelAdapter ve Client Adapter ayrılır. Session/prompt/compaction bounded context, Stop observational validation sağlar. Dış client final delivery advisory; yalnız kendi controlled response enforced. Receipt roots ve observations canonical events'tedir; yalnız özel server audit'i güvenilir sayılır. Dedup timestamp'li token yerine stabil request/revision kimliğini kullanır. Migration 10 yalnız telemetry'nin türev index/clock etkisini ayırır.

**Promotion:** Canonical inferred candidate + source error audit; pozitif/negatif declared fixture; proposal/registry digest; optimistic revision; authenticated owner approval; ayrı namespace POLICY; ACTIVE attestation publication gate. Policy commit/publication interruption erken uygulama yapmaz; retry recovery ve suspend/rollback history korur.

**Trade-off:** Tek API process kilidi basittir, multi-process bağımsız writer çözümü değildir. Receipt client alanı client launch kanıtı değildir. Son 1000 event metrikleri tam tarihsel oran değildir. Preview/reader-only çağrıları no-capture sözleşmesini korur ve sayım dışı olabilir. Owner credential bağımsız fiziksel insan attestation'ı değildir. Registry code değişimi eski learned rule'u sessizce düşürmek yerine fail-closed görev engeller; review yükü yaratır.

**Risk ve değişim koşulu:** Hook trust/client sürümü, token retention, metadata gizliliği ve yanlış test etiketleri izlenmeli. Gerçek host consumption ACK varsa privacy-safe delta reuse değerlendirilebilir. Geniş workflow/processor harness veya fiziksel insan onayı gerektiğinde ayrı ADR; kanonik store değişimi gerekçelendirilmeden eklenmez. Çok process/retention ölçeği gerçek ölçümle gerekirse storage/index tasarımı yeniden incelenir.
