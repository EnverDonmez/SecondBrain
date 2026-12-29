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

### Continuing project work

For an ongoing project, give regular checkpoints a stable topic such as
`project/atlas`. When durable state changes, save an assistant checkpoint with
`profile/atlas` and the common search terms. Include the complete current
snapshot, its evidence and unresolved steps. Keep the key stable and specific.
The newest visible snapshot replaces earlier snapshots for that key during
profile expansion. Earlier sources stay available for historical reads.
Check both `checkpoint_saved` (stored as supplied) and `source_searchable`
(available to search). Neither confirms the truth of an assistant summary.

A focused query such as `Atlas nerede kaldık?` combines recent summaries with
lexical results. A matching checkpoint with one project key can bring in its
latest profile even if the profile does not repeat the query. Selection respects
scope, clearance, time bounds and the packet budget. No profile is inferred from
an ambiguous key. A short message without a topic, such as `evet hocam bu haldeyiz`,
can only resume the latest visible handoff per scope. Check relevance against
the current task or image. The hook cannot see image contents.

Owners who also want global assistant summaries on relevant prompts can run
`second-brain setup-codex-default --projects` and inspect the changed entry in
`/hooks` before approving it. Ordinary messages can now retrieve one matching
summary without an explicit request to resume. If no summary matches and user
statements point to one subject, the hook retries once with that subject.
It falls back to matching preferences when no summary qualifies. The injected
JSON stays within 1,400 UTF-8 bytes. Ambiguous continuation prompts can still
bring in an unrelated recent summary. Private scopes are excluded.
The hook still skips sensitive prompts and no-memory
requests. Existing preference-only installations do not opt in automatically.
Disable the entry in `/hooks` to stop automatic lookup.

### Local episode hygiene

Task context keeps its existing relevance order and budget. When a source
slot is taken by a recognized empty lifecycle notice, exact replay, or a
source already represented by an approved memory, SecondBrain can look
slightly further down the same authorized search (at most 12 candidates).
Only stable upstream IDs with identical scoped content and timestamps
are replay candidates. Separate events, attachments, changed content,
unknown provenance and competing claims are kept. The original sources
remain available through explicit conversation browsing and reads; no
records or approved memories are deleted, rewritten, or promoted.

When the local API service is running, a background review checks the previous
local calendar day after 03:00 and at least 45 minutes without recorded
ingestion. It catches up missed days from the last recorded review in chronological
order. Each transaction scans at most 128 episodes and saves its cursor and counts.
A restart resumes the last batch; late imports and source changes requeue only
affected days. A fresh database starts with the previous day. Completed reports
retain counts, not copied source text; only unfinished batches retain keyed replay
fingerprints. A manual preview without a completed report is capped at 2,000
episodes and flags truncation. The service does not wake a powered-off computer,
capture desktop activity, or make model calls.
Reports need not match the omissions for any particular search, whose candidate
window and approved memories vary. Inspect them with:

```text
second-brain --data data memory-review
second-brain --data data memory-review --day YYYY-MM-DD
```

Set `SB_EPISODE_HYGIENE=0` and restart the service to restore the old task
source selection and stop reports, or set `SB_NIGHTLY_REVIEW=0` to disable
only scheduled reporting. The manual preview remains available. The design
preserves originals like [Claude Dreams](https://platform.claude.com/docs/en/managed-agents/dreams),
borrows the separation between capture and maintenance from
[LightMem](https://arxiv.org/abs/2510.18866), and follows the separation of
technical signals and durable memory in [OpenClaw](https://docs.openclaw.ai/concepts/memory-architecture).

### Compact, portable full-text storage

On SQLite runtimes supporting contentless-delete indexes with stored unindexed
IDs (SQLite 3.47 or later, feature-probed), the full-text indexes keep search
terms and stable source IDs, not copies of the indexed text. Sources,
timestamps, confidence and history are unchanged. Older engines use the
classic layout with new or portable databases. Do not copy a live SQLite file
to an older engine; use a SecondBrain encrypted backup, which exports the
classic portable index layout. To return to the classic layout locally, use
`SB_COMPACT_FTS=0` before starting the service. The space becomes reusable
after index conversion even if SQLite has not shortened the file yet.


Explicit, scoped user statements can attach later evidence to an existing current
memory without creating a new assertion. Besides literal equality this accepts only
recognized equivalents in typed database-engine and reply-language fields; it does
not use embedding similarity to merge truths. Explicit corrections, authority or
visibility changes, a prior expiry, and conflicting or qualified statements are
not equated. Older periods stay separately recallable.
