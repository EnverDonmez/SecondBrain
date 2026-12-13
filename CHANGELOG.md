# Değişiklik günlüğü

## Unreleased — 2026-12-09 / 2026-12-11

- Kaynaklı tam hatırlama (`exact_fact`): yalnız kullanıcı beyanlı kayıtlardan tek değer; çelişki, kanıt yokluğu, eksik pencere ya da bütçe aşımında "Bellekte doğrulayamadım." ile çekimser kalır. Keşfedilen kanonik yazımla bir kez yeniden denenir.
- Codex için ilk kullanımda önerilen, kullanıcıya ait otomatik tercih hatırlatma kancası (yalnız global `USER_PREFERENCE`, 1400 bayt sınırı, kısıtlı anahtar).
- Salt okur önizlemeler: oturumun bellek yazımları (`session-writes`) ve tipli beyan eşdeğerliği (`statement-preview`, 3 alan).
- Göç 011 sıkıştırılmış FTS düzeni (SQLite destekliyorsa; `SB_COMPACT_FTS=0` ile kapatılır), göç 012 gece bölüm incelemesinin ilerleme kaydı; yedekler taşınabilir FTS düzeniyle alınır.
- Codex `PostCompact` kanca yanıtı uyumluluğu, POSIX'te kapanmış bağlantılardan sonra loopback servisin yeniden başlatılması, `filelock` sabitlemesi.

## Unreleased — 2026-12-04

- Mevcut Python/SQLite kanonik deposu üzerinde isteğe bağlı reliability katmanı: yapılandırılmış POLICY, P0–P3 öncelikleri, zorunlu bağlam, workflow/capability kontrolleri ve sınırlı düzeltme döngüsü.
- JSON/alan eşitliği, görsel boyutu, SHA-256 ve orijinal PNG kompozisyon validator'ları. Kritik FAIL/UNVERIFIED çıktısı yalnız kontrollü runner/API cevabında withheld edilir; dış istemci final cevabı advisory'dir.
- Codex lifecycle hook üretimi, izole Python başlangıcı, loopback servis kimliği denetimi, proxy/redirect kapatma ve girdi sınırları. Otomatik bağlam profili global kişisel tercihleri dışlar; yetkili global POLICY korunur.
- Server audit ile doğrulanan receipt/observation; kararlı revision dedup, Stop replay, kapsam/yetki ve erase closure. Migration 010 gözlem olaylarını türev arama indeksinden ve context clock'tan ayırır.
- MCP, kapsam adı, kimlik doğrulama ve clearance hatalarını ayrı bildirir. Tanınmayan sunucu hata ayrıntıları istemciye aktarılmaz.
- Development-only prevention aday akışı: pozitif/negatif fixture kanıtı, validator/proposal digest, revision kontrolü, owner approval, model scope, kesinti kurtarma ve suspend/rollback.
- Servis kilidi altında güçlü owner credential rotasyonu, şifreli geri dönüş paketi ve stale rollback reddi. `doctor`, `usage`, `policy-review` ve startup runtime kanıtları.
- OpenTelemetry API 1.45.2 ve doğrulanmış wheel hash'i. Mevcut Apache-2.0/MIT notices korunur; yeni runtime framework veya kanonik depo eklenmedi.
- Gerçek Codex Desktop'ta izole sentetik pozitif/negatif kabulü: UserPromptSubmit, POLICY bağlamı, Stop PASS/FAIL ve auditli receipt eşleşmesi. Uyarı görünümü: More actions → Hook stats → Stop. Programatik mesaj gönderimi normal Desktop yazma alanıyla eşdeğer değildir.

### Doğrulama sınırları

Son kayıtlı ana paket 326 test geçti; ayrı yerel Desktop tanı suite'i 9 test geçti. Bunlar LLM başarı oranları değildir. CLI inference testleri loopback protokol fixture'ıdır; Desktop kabulü de sentetik bir iş akışı testidir. H1–H6, gerçek model karşılaştırması, bütün compaction/reopen senaryoları ve akademik üstünlük sonucu henüz yoktur.

Ham oturum raporları, kişisel bellek, yerel hook/config yedekleri ve bakım kayıtları public sürüm kapsamına alınmaz. Yayınlanabilir ayrıntılar: [durum özeti](reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md).
