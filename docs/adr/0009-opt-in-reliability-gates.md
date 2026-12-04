# ADR 0009 — Kanonik kayıtlar üzerinde opt-in güvenilirlik kapısı

Tarih: 2026-11-30. Durum: ilk dikey dilim için kabul.

**Problem:** Bellekten gelen metin kuralları host modelin hatırlamasına bağlı; doğrulanabilir sonuç için yürütme/teslimat sözleşmesi yok.

**Alternatifler:** (1) Prompt'ları büyütmek: yürütmeyi zorlamaz. (2) Yeni orchestration framework + ayrı rule/error veritabanı: ACL/erasure/sürüm kopyalama ve migration riski. (3) Her mevcut MCP çıktısını yeni engelleyici katmana almak: mevcut kullanıcı işlevlerini kırar. (4) Mevcut kanonik POLICY/events üzerinde opt-in trusted pipeline.

**Karar ve neden:** 4 seçildi. Pydantic schema + mevcut SQLite temporal Registry, model Protocol, bağımsız validator ve bounded correction; ağır dependency veya yeni tablo yok. Python caller açıkça kullanır; bellek MCP sözleşmesi korunur.

**Trade-off:** Determinizm yönetilen pipeline sınırında kazanılır; bağımsız host davranışı kontrol edilemez. Prose rule için sessiz tahmin yerine bloklama, eski kullanıcı için ek çeviri işi getirir. P0/P1 kapsamını geniş tutmak recall'ı korur ama gereksiz ret oluşturabilir. Bytes bütçesi güvenli taraftadır ama token verimsizdir.

**Risk:** Validator kapsamı eksikse false acceptance; trusted handler sandbox değildir; metadata erasure ve clearance ayrıca izlenmelidir. Önceki keyword başarısızlığı korunarak exact-field validator eklendi. Run/error silme ailesi privacy closure'a bağlandı.

**Değiştirme koşulları:** Genel conditional rule gereksinimi ve ölçek ölçülürse ayrı şema; gerçek transport/cost/cancellation ve sandbox tamamlanırsa kontrollü host entegrasyonu. A–F canlı çalışma önce egress bütçesi, kilitli holdout ve model manifesti ister. Kararı geri almak yeni yüzeyi devre dışı bırakır, geçmiş veriyi silmez.
