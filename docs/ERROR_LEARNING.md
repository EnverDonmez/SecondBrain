# Kanıta dayalı prevention promotion — oturum 2

reliability/prevention.py mevcut MODEL_INFERENCE/POLICY/events/audit altyapısını kullanır; ikinci kanonik DB yoktur. İlk oturumdaki keyword false acceptance regresyonu korunur.

DETECTED → CLASSIFIED → PROPOSED → TESTED → REVIEW_PENDING → APPROVED → ACTIVE; alternatifler TEST_FAILED, REJECTED, SUSPENDED ve ROLLED_BACK.

Kaynak hata engine'in reliability.error.recorded audit attestasyonuna sahip olmalıdır; modelin aynı event adını yazması yeterli değildir. Yalnız development split öğrenmeye alınır. Proposal beklenen/gerçek davranış, UNVERIFIED kök neden hipotezi, model scope, deklaratif rule, pozitif/negatif fixture ve regression kimliğini taşır. Model kendi RCA'sını VERIFIED işaretleyemez.

Test yalnız kayıtlı trusted validator'ları Product üzerinde çalıştırır. Keyfi Python/shell/subprocess/import çalıştırılmaz; bu OS sandbox değildir. En az bir pozitif ve negatif örnek gerekir; UNVERIFIED/NOT_APPLICABLE başarılı negatif test sayılmaz. Test etiketleri owner review gerektirir; sonlu örnekler genel doğruluk kanıtı değildir.

Kanıt proposal SHA-256 ve registry function bytecode digest'ine bağlanır; değişiklikte eski proof reddedilir. Expected revision stale yazmayı engeller. State yalnız özel server audit'iyle geçerlidir; fake owner/state JSON'u yetmez. Approve/activate/suspend/rollback gerçek authenticated owner rolü/permission ister, body actor/role kabul edilmez. GET candidate öneriyi ve fixture'ları review için sunar. Owner credential yetkisi, tam filesystem yetkili bir ajan karşısında bağımsız fiziksel insan onayı attestation'ı değildir.

Activation isim alanı ayrılmış yeni POLICY üretir, mevcut kritik politikayı sessizce değiştirmez. Politika ACTIVE attestasyonu memory ID ile eşleşmeden runner'da uygulanmaz. Commit/publication arası interruption ve retry recovery testlidir. Aktif registry değişiminde kural sessizce düşürülmez, görev bloklanır. Model scope trusted adapter adıyla uygulanır; model bilinmiyorsa kapsam başarı sayılmaz.

Suspend policy'nin known-time görünürlüğünü kapatır; rollback geçmişi koruyup yeni önlemi devreden çıkarır. Genel eski kural restorasyonu değil, eklenmiş önlemin geri çekilmesidir. Kaynak/candidate unutulduğunda bağlı policy/state/approval/audit closure'ı temizlenir.

API: POST /api/preventions, GET /api/preventions/{id}, POST /api/preventions/{id}/{action}; transition yalnız expected_revision alır. Otomatik metinden çözüm/RCA üretimi yoktur. Executable_rule ve registered validator önceliklidir; workflow/context/processor/regression/tool türleri şemada tanınır fakat ilgili harness tamamlanmadan TESTED/ACTIVE olamaz. Final holdout veya validation hataları öğrenmeye sızamaz; geniş holdout deney runner'ı henüz yoktur.
