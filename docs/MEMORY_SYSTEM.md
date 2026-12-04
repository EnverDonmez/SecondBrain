# Bellek ve deterministik erişim

Yeni bir kanonik bellek motoru kurulmadı. Provenance, temporal sürümleme, trust, review, graph/FTS ve erasure mevcut Registry sorumluluğudur. Yeni kurallar aynı export/backup mekanizmasına dahildir.

`Policies.active` açık Task.scope ile global ve proje POLICY kayıtlarını SQL metadata filtreleriyle alır; semantic benzerlik veya modelin arama kararı kullanılmaz. Tenant, scope, clearance ve geçerli/known zaman aynı mevcut Retrieval.where sözleşmesinden gelir. En fazla 1000 uygun politika/scope okunur; daha fazlasında sessiz kesme yerine görev engellenir. Yalnız onaylı aktif kayıtlar uygulanır; dispute görünürse görev engellenir.

P0/P1 kuralları yanlış görev sınıflandırmasında bile korunur. P2/P3 görev türüne göre elenebilir; unknown türü geniş seçim yapar. Bu tercih yanlış sınıflandırmanın kritik kuralı düşürmesini önler, ancak gereksiz engelleme oluşturabilir. Model/capability bazlı conditional rule scope henüz uygulanmadı.

Proje adı model tarafından tahmin edilmez; caller açık scope verir. Yetki dışındaki kuralların uygulandığı iddia edilmez. Serbest metin POLICY otomatik JSON'a çevrilmez; opt-in runner `legacy_policy_requires_translation` ile durur. Eski MCP bellek işlevi bu nedenle değişmez.

Kural unutulduğunda kaynak ve logical sürüm ailesi, FTS/graf/vector projeksiyonları mevcut erasure closure ile temizlenir. Run/error olayları ayrıca tek silme ailesidir. Kural silinmesi, başka bağımsız görevlerin içeriksiz tarihsel ID referanslarını otomatik silmez; ilgili run gerektiğinde ayrıca unutulur. Yönetilmeyen yedek ve dışa aktarılmış dosyaların silme sınırları `../BACKUP_RECOVERY.md` içindedir.
