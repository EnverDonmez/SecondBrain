# Reliability ve Desktop kabul durumu — 4 Aralık 2026

Bu özet yalnız yayınlanabilir kapsam ve test sonucunu içerir. Kişisel bellek metni, gerçek kayıt/oturum kimlikleri, kullanıcı dizini, credential, servis PID'si, ham log ve özel veritabanı içermez. Yerel ham kanıtlar public dağıtıma dahil değildir.

| Yüzey | Doğrulanan kapsam | Sınır |
|---|---|---|
| Python/SQLite | Mevcut kanonik store, temporal/provenance ve ACL; migration 010 telemetry projection ayrımı | İkinci kanonik store yok |
| Reliability engine / validation HTTP cevabı | Kritik kontrollerde yalnız PASS ile kontrollü çıktı teslimi | Harici istemci final cevabının evrensel delivery gate'i değil |
| Codex Desktop | İzole sentetik projede gerçek yazma alanından UserPromptSubmit, POLICY bağlamı, doğru JSON + Stop PASS; kasıtlı yanlış JSON + Stop FAIL | Advisory; modelin genel doğruluğu veya bütün istemciler için garanti değil |
| Uyarı görünümü | Kullanıcı, negatif turun FAIL mesajını More actions → Hook stats → Stop içinde doğruladı | Her sürümde ayrı sohbet içi banner iddiası yok |
| CLI probe | Gerçek executable, iki yeni session, gerçek yerel API/hook süreçleri | Inference sentetik loopback protokol fixture'ı |
| Diğer istemciler | Claude Code/Gemini CLI/Cursor normalizer ve örnekleri | Gerçek host deployment doğrulanmış sayılmaz |

Son kayıtlı ana pytest paketi **326 passed**, bir beklenen yerel Qdrant index uyarısı. Ayrı yerel Desktop wrapper suite'i **9 passed**. Bu yayın kontrolü testleri gereksiz yere yeniden çalıştırmaz; bu sayılar tarihli geliştirme kanıtının özetidir. Ham XML/log çıktıları makine yolları veya yerel metadata taşıyabildiği için paylaşılmaz.

Desktop kabulünde katalog/trust, gerçek süreç, model girişindeki bağlam, canonical receipt ve özel server audit ayrı ayrı eşleştirildi. Yalnız doğru yanıt görmek otomatik bağlam kanıtı sayılmadı. Programatik `send_message_to_thread` ile gönderilen istemlerin UserPromptSubmit üretmediği, normal Desktop yazma alanının ürettiği gözlendi. Bu nedenle kabul, gerçek yazma alanı üzerinden tamamlandı. Önceki başarısız turun tek tarihsel nedeni eski loglarla kesinleştirilemedi; mevcut yapılandırma/güven ve çalışma durumu yeniden doğrulandı.

Kasıtlı yanlış Desktop final cevabı görünür kalır; validator bunun ihlal olduğunu raporlar. Kontrollü API/runner withholding sınırıyla karıştırılmamalıdır. Gerçek compaction/reopen kapsamının tamamı, yerel üretken model adaptörü, kilitli holdout ve H1–H6 deneyleri tamamlanmadı. **LLM başarı oranı, akademik üstünlük veya weights eğitimi sonucu yoktur.**

Mevcut AvenoxBeyin v3.12 Türkçe stemmer uyarlamasının MIT bildirimi NOTICE ve `second_brain/licenses/avenoxbeyin-MIT.txt` içinde korunur. v3.19 incelemesi tasarım/kaynak karşılaştırmasıdır; yeni runtime kod transplantı değildir. OpenTelemetry API güncellemesinin Apache-2.0 lisans metni mevcut üçüncü taraf lisans kaydıyla aynıdır.

Tekrar üretim: [test rehberi](../TESTING.md), [sentetik demo](../benchmarks/runners/README.md), [istemci sözleşmesi](../docs/CLIENT_ADAPTERS.md), [üretim kabul adımları](../docs/PRODUCTION_ACCEPTANCE.md). Yerel kullanıcı verisi ve mevcut güven ayarları yerine ayrı sentetik proje/scope ve kısıtlı token kullanılmalıdır. Yeni/değişen hook'lara kullanıcı host incelemesi gerekir; yayın dosyaları otomatik güven vermez.
