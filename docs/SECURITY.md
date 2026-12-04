# Reliability güvenlik sınırları

Temel sözleşmeler [SECURITY.md](../SECURITY.md), [PRIVACY.md](../PRIVACY.md) ve [BACKUP_RECOVERY.md](../BACKUP_RECOVERY.md) içinde korunur. Kanonik SQLite/FTS plaintext; binary vault ve yönetilen yedekler şifrelidir. Güvenilir Python handler'ları OS sandbox değildir.

OpenTelemetry API pini CVE-2026-126360 için hash doğrulamalı1.45.2'ye güncellendi ([resmî advisory](https://github.com/advisories/GHSA-mf5v-w3w3-f6cg)). Runtime snapshot, çalışan sürecin yüklediği sürümü diskte kurulu sürümden ayırır. Bir sürüm düzeltmesi tüm sistem için güvenlik garantisi değildir; eski process yeniden başlamadan diskteki güncelleme loaded module kanıtı sayılmaz.

Owner credential rotasyonu servis kilidi altında, servis kapalıyken yapılır. Güçlü rastgele anahtar öncesinde eski credential vault-AEAD ile şifrelenip authenticate edilir; stale rollback reddedilir. Restricted client tokenları değişmez, eski owner session'ları yeni anahtarla geçersizleşir. Yerel recovery bağımsız afet yedeği değildir; eski anahtara geri dönüş eski oturumları yeniden geçerli kılabilir. Kimlik bilgisi değerleri çıktı verilmez.

Hook yolu izole Python ile başlar; yalnız loopback servisine gider, proxy/redirect izlemez ve bearer öncesinde beklenen servis instance'ını kontrol eder. Bu kontrol OS düzeyinde kriptografik process authentication değildir. Hook restricted token ister ve owner tokenı kabul etmez. Global kişisel tercihler otomatik profile'a eklenmez; yetkili global POLICY korunur. Ham prompt/final output receipt metadata'sına yazılmaz. Seçilen scoped memory yine Codex model bağlamına geçer; host sağlayıcısına aktarılabilir. Yanlış etiketli secret veya değiştirilmiş yerel venv/kod için mutlak koruma iddiası yoktur.

Non-managed hook'lar kullanıcı host review/trust gerektirir. Dosyanın mevcut olması güven veya gerçek execution kanıtı değildir. Tek kullanımlık CLI fixture güven bayrakları production trust yerine kullanılmaz. Yeni/değişmiş tanımlar tekrar incelenmelidir.

Receipt ve prevention transition özel server audit ile doğrulanır; aynı isimde model event'i yeterli değildir. Proposal/validator digest, expected revision, development split ve owner approval kontrolleri korunur. Owner credential'a erişebilen tam yetkili filesystem ajanına karşı ayrı fiziksel insan onayı sınırı yoktur. Model çıkarımı kritik user rule'a otomatik yükseltilmez; validation/holdout hataları learning'e alınmaz.

Doğrulanan kapsam ve gerçek Desktop/sentetik test ayrımı [public durum özetinde](../reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md). Makine yolları, oturum/bellek kimlikleri, ham süreç logları, credential ve veritabanları public dağıtıma alınmaz.
