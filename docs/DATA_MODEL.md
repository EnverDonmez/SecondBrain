# Veri modeli ve uyumluluk

Oturum 2: kanonik şema 10'dur. Migration 010 yeni tablo açmaz; gözlem olaylarını conversational source clock/episode projection'dan ayırır. Kanonik geçmiş kayıtları silinmez. İlk dilimde migration gerekmemişti; önceki raporlar tarihsel kanıttır. Eski tüm kayıtlar korunur. Var olan alanların tam açıklaması `../MEMORY_SCHEMA.md` ve `../MEMORY_DATABASE.md` içindedir.

| Kavram | Mevcut fiziksel karşılık |
|---|---|
| Semantic / preference | USER_ASSERTED_FACT, EXTERNAL_KNOWLEDGE, USER_PREFERENCE |
| Episodic | events ve OBSERVED_EVENT |
| Procedural | PROCEDURE, SKILL |
| Project | PROJECT_STATE, DECISION, scope |
| Error | reliability.error tipli kaynak olay; LESSON ayrı aday hafıza |
| Artifact | assets + vault + event_assets |
| Working | Göreve ait geçici context/Product; otomatik kalıcı gerçek olmaz |
| Executable policy | POLICY, subject=reliability, predicate=executable_rule:<id>, value=Rule JSON |

Rule JSON `schema_version=1`, semantik kimlik, P0–P3, görev türleri, zorunlu sıralı adımlar/araçlar, yasak işlemler, capability adları ve kontrol listesi taşır. Asıl sürüm, kaynak, zaman, tenant/scope, onay ve hassasiyet MemoryRegistry'den gelir. Düzeltme geçmiş valid-time önekini koruduğunda sürüm birden fazla artabilir; artışın tam +1 olduğu varsayılmaz.

`reliability.run` payload'u durum, kontroller, adım izi, kural sürümleri, kanıt referansları, token/maliyet metadata'sı ve latency taşır. Ham query/model yanıtı, artifact byte'ları veya özel düşünme süreci loglanmaz. `reliability.error` kategori, model/sürüm, görev/run kimliği, beklenen davranış, sonuç kodları ve doğrulanmamış kök neden durumunu taşır. İçerik içermeyen kimlikler de hassas sayılır; log clearance'ı getirilen kural/kanıt seviyesine yükseltilir.

Yeni alanlar gerektiğinde ayrı additive migration, idempotency, fail injection ve yedekten geri dönüş testi gerekir. Eski uygulamayla yeni şemaya zorla downgrade yoktur. Bu dilimin geri alınması: yeni Python yüzeyini kullanmayı bırak; kayıtları ve geçmişi sakla. Destructive down-migration yapılmaz.
