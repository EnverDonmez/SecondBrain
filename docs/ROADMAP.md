# Önceliklendirilmiş geliştirme planı

Oturum 2 durumu: runtime .venv/HTTP yaması, client/receipt/doctor ilk dilimi ve deklaratif prevention promotion uygulanmıştır. Gerçek CLI lifecycle testi synthetic inference ile sınırlıdır. Sonraki sıralama: kısa owner credential rotasyonu ve açık eski MCP transport'un koordineli yenilenmesi; desktop `/hooks` trust ve gerçek production hook makbuzu; gerçek compaction/resume/tool recovery; workflow/processor-specific prevention harness; kalıcı gözlem retention/performance ve ayrı kilitli holdout runner. Adaptive Model Routing, model eğitimi, büyük dashboard ve ücretli benchmark bu oturumun dışında kalır.

30 Kasım 2026. Her dilim ayrı doğrulama kanıtı üretir; bütün hedeflerin tamamlandığı iddia edilmez. Durum ve kesin sonraki görev PROJECT_STATE.md içindedir.

| Aşama | İş ve kabul kanıtı | Öncelik / bağımlılık |
|---|---|---|
| 0 | Envanter, başlangıç testleri, tehdit incelemesi, tarihli birincil kaynak taraması, ADR ve deney protokolü | İlk |
| 1 | Mevcut temporal/provenance/ACL/erasure altyapısını koru; tipli kuralları mevcut POLICY sürümlerinde sakla. Bozuk şema ve yanlış proje testleri | 0 sonrası |
| 2 | Üretim adaptör sözleşmesi, açık capability manifest ve offline mock contract testleri; sonra bütçeli gerçek sağlayıcı pilotları | İlk dilimde sözleşme; canlı API ayrı |
| 3 | P0–P3, zorunlu kural erişimi, çatışma ve bağlam overflow bloklaması. Sınıflandırma hatası kritik kuralı atlatamaz | 1 sonrası |
| 4 | Trusted handler workflow, bağımsız validator registry, sınırlı retry ve teslimat kapısı. JSON ve sentetik orijinal PNG senaryoları | 2–3 sonrası |
| 5 | Kalıcı hata sınıflandırması; öneri → sandbox → sahip incelemesi → sürüm → rollback ve regression bağlantısı | Önce kayıt; otomatik terfi daha sonra |
| 6 | A–F yapılandırmaları, split/seed/config hash, tüm görevleri paydada tutan ölçümler, CI ve gerçek model pilotu | Offline harness önce; bulgular sonra |
| 7 | Mevcut API/CLI'ye yönetim, paketleme, performans/gizlilik denetimi; sonra gerekirse UI | Güvenilir temel sonrası |

## İlk izlenebilir uygulama dilimi

Yeni framework/servis veya veri deposu kurmadan mevcut kanonik kayıtlara dayanan kural/context katmanı; model capability sözleşmesi; trusted workflow ve validator kapısı. Mevcut MCP sözleşmesi sessizce genişletilmez. Üretim uygulaması için opt-in Python yüzeyi ve sentetik CLI demo sağlanır. API anahtarı kullanılmaz, ücretli model çağrısı veya kişisel veri aktarımı yapılmaz.

## Sonraki bağımsız dilimler

1. Kayıtlı hatadan üretilen deklaratif önlemler için negatif ve pozitif sandbox kanıtı, owner approval ve sürümlü rollback.
2. Local/OpenAI-compatible transport; ardından ayrı Anthropic ve Gemini transport. Manifestler model sürümüne bağlanacak; gerçek canary testleri mock'tan ayrı raporlanacak.
3. Düzey Grup gerçek orijinal logo, font dosyası ve ürün görselleriyle render manifesti. Dosyalar verilene kadar yalnız açıkça sentetik varlık kullanılacak; estetik ve font doğruluğu kanıtsız PASS olmayacak.
4. Geliştirmeden ayrı kilitlenmiş holdout, model/model sürümü/sampling eşleştirmesi ve önceden belirlenmiş maliyet sınırıyla A–F deneyi. LongMemEval/LoCoMo/IFEval sonuçları yerel smoke testten çıkarılmayacak.
5. Gerekli metadata boşlukları için bağımsız additive migration; test edilmiş backup/restore ve ileri uygulamaya dönme yolu. Eski sürüm veritabanına zorla downgrade yok.
