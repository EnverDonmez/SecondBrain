# Second Brain — kişisel bilgi veritabanı

4 Aralık 2026 — Unreleased: isteğe bağlı [güvenilirlik katmanı](docs/ARCHITECTURE.md), [istemci hook'ları](docs/CLIENT_ADAPTERS.md), [server-attested makbuzlar](docs/OBSERVABILITY.md) ve [kanıta dayalı önlem adayları](docs/ERROR_LEARNING.md) eklendi. Owner anahtarı için servis kilidi altında şifreli geri dönüş destekli rotasyon; `doctor`, `usage` ve `policy-review` tanıları bulunur. OpenTelemetry API pini hash doğrulamalı 1.45.2'ye güncellendi.

İzole sentetik projede gerçek Codex Desktop yazma alanı üzerinden otomatik bağlam, pozitif Stop PASS ve kasıtlı yanlış çıktıda Stop FAIL doğrulandı. Uyarı yanıtın **More actions → Hook stats → Stop** penceresinde görülebilir. Dış Desktop cevabı **advisory** kalır; teslimat engeli yalnız kendi runner/validation HTTP cevabında uygulanır. Bu kabul testi bir gerçek LLM başarı oranı, genel doğruluk garantisi veya akademik benchmark değildir. [Yayınlanabilir durum özeti](reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md) · [Aşamalı plan](docs/ROADMAP.md) · [Araştırma](research/LITERATURE_REVIEW.md) · [Sentetik demo](benchmarks/runners/README.md).

Second Brain, konuştuğun AI'nın proje kararlarını, tercihlerini ve kaynaklarını oturumlar arasında bulmasını sağlar. Dört MCP aracı yerel SQLite deposuna bağlanır. Sen Özet, Yapılanlar ve Hafıza ekranlarından değişiklikleri izlersin. [Günlük kullanım](USER_GUIDE.md) · [Mimari](ARCHITECTURE.md) · [10 Kasım güncelleme raporu](reports/UPDATE_2026-11-10.md)

## Başlat

Python 3.12+ kurulu yeni bir Windows bilgisayarda önce bağımlılıkları kur:

```powershell
.\scripts\Setup.ps1
```

Ardından uygulamayı başlat:

```powershell
.\scripts\Start.ps1 -Background
```

[Yerel uygulama](http://127.0.0.1:8765) adresini aç. Giriş anahtarı `data/owner.token` dosyasındadır. Bu sahip anahtarını modellere verme. Yeni bilgisayarda önce `scripts/Setup.ps1` çalıştır. Varsayılan kurulum model indirmeyen çekirdektir; yerel medya ve semantik motorlar için `-Full` kullan. Tanılama: `.\.venv\Scripts\python.exe -m second_brain doctor`.

## Çalışan kapsam

- Ham olaylar, şifreli orijinaller, içerik hash'leri ve idempotent ChatGPT ZIP/JSON import.
- Kaynaklı aday → inceleme → onay akışı; dış belge ve model çıkarımı için ayrı güven sınıfları.
- Valid/known time sorguları, geç bildirilen düzeltmeler, çelişki ve sürüm geçmişi.
- SQLite FTS5, bağımsız rank-bm25, birleşik arama ve yerel çok dilli CPU embedding.
- Gerçek Mem0 2.2.1 + yerel Qdrant projection; LLM çıkarımı ve telemetri kapalı.
- Uzun belgelerin tamamında örtüşen parçalarla semantik arama; onay sonrası kalıcı indeksleme işi.
- Gerçek yerel görsel/PDF OCR, ses dökümü ve zamanlı video kare OCR; orijinaller ve aday inceleme sınırı korunur.
- Bütçeli “Beynimi tara”, profil/proje bağlamı ve stdio MCP araçları.
- Codex, Claude Code, Gemini CLI, Cursor hook normalizasyonu; Codex App Server item adaptörü.
- Kalıcı iş kuyruğu, lease/retry/dead-letter, checkpoint ve yeniden indeksleme.
- Skill ZIP sürümleri, enable/disable, rollback için eski sürümü seçme, bağımlılık/yetenek denetimi.
- Şifreli yedek, bütünlük kontrolü, geri yükleme, silme günlüğü replay ve yönetilen eski yedeklerin silinmesi.
- Türkçe responsive yönetim arayüzü, açık/koyu tema ve İngilizce arayüz altyapısı.

## Doğrulama ve sınırlar

Yayınlanabilir araştırma ve sentetik test özetleri `reports/` altındadır. Kişisel bellek, makineye bağlı hook dosyaları, ham oturum kanıtları ve yerel proje durumu public Git kapsamına alınmaz. [Beta kapsamı](BETA.md) · [Veritabanı sözleşmesi](MEMORY_DATABASE.md)

Gerçek protokol, veritabanı, dosya ve yerel model testleri çalıştırıldı. Testler kişisel konuşmalar yerine sentetik veri kullanır. [Test raporu](reports/tests.xml), [benchmark](BENCHMARK_RESULTS.md), [gereksinim öz denetimi](REQUIREMENTS_AUDIT.md) ve [bilinen sınırlar](KNOWN_LIMITATIONS.md) teslimin parçasıdır.

ChatGPT'nin tüm normal sohbetlerini pasif yakalama desteklenmiyor. MCP ve hook bağlantıları kullanıcı tarafından yapılandırılmalı; değişen hook tanımları host güven incelemesinden geçmelidir. Örnekler `integrations/` altındadır; bütün istemcilerde doğrulanmış otomasyon iddia edilmez. Gerçek compaction/reopen kapsamının tamamı, Graphiti backend'i, yerel üretken LLM adaptörü ve karşılaştırmalı gerçek model deneyleri henüz tamamlanmadı. Yerel OCR/ses/video testlerinin kalite sınırları [medya belgesinde](MEDIA_PIPELINE.md) açıklanır.

Kanonik SQLite ve FTS alanları **plaintext** tutulur. Ham binary dosyalar AES-GCM, yedekler parola türetilmiş anahtarla şifrelenir. Tam cihaz koruması için işletim sistemi disk şifrelemesi gerekir. Bu uygulama kimlik bilgisi kasası değildir.

## Belgeler

[Kurulum](INSTALLATION.md) · [Kullanım](USER_GUIDE.md) · [Mimari](ARCHITECTURE.md) · [Yapılandırma](CONFIGURATION.md) · [API](API_REFERENCE.md) · [MCP](MCP_REFERENCE.md) · [Şema](MEMORY_SCHEMA.md) · [Capture](CAPTURE_ADAPTERS.md) · [Motorlar](MEMORY_ENGINES.md) · [Skills](SKILL_SYSTEM.md) · [Güvenlik](SECURITY.md) · [Gizlilik](PRIVACY.md) · [Kurtarma](BACKUP_RECOVERY.md) · [Kaynaklar](SOURCE_REGISTRY.md) · [Lisans](LICENSE_AUDIT.md)


### First use in Codex (Windows)

After installing and connecting SecondBrain to Codex, say “SecondBrain’i kullan”.
On this first explicit request, the client obtains a one-time offer from
`brain.prepare_context(setup_offer="codex_first_use")` and relays the two
options in the active conversation. Ordinary, manual use is the default; no
reply changes any permission. This flow does not require a new MCP tool.

For automatic use, the **owner**, not the assistant, runs
`second-brain setup-codex-default` in a terminal. This stages a read-only hook
for relevant general preferences only. The owner then opens `/hooks` in the
Codex CLI and trusts **Checking relevant SecondBrain preferences**. Codex has
the final approval; SecondBrain has no model-facing action to trust or enable
the hook and does not interpret a chat “yes” as activation. If you choose manual
use, skip setup; if a hook was already staged, leave it untrusted or disable
the entry in `/hooks`. Codex configurations and other projects are preserved.
This protects the supported integration, not a model running with unrestricted
access to the owner's OS account or configuration files.
