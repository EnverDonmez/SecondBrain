# Başlangıç durumu — 30 Kasım 2026

Bu belge geliştirme öncesi bulguları kaydeder. İzlenen dosyaların envanteri, Python modüllerinin AST/sözdizimi, import ve üst düzey sembol incelemesi `reports/reliability-20261130/repository-inventory.json` içindedir. Kritik akışlar ayrıca kaynak koddan incelendi; bütün üçüncü taraf dosyalarının satır satır güvenlik denetimi yapıldığı iddia edilmez. `data/` içindeki kişisel içerik ve anahtarlar okunmadı veya değiştirilmedi.

## Yapı ve teknoloji

Mevcut ürün second-brain-os 0.1.1; Python >=3.12, FastAPI/Pydantic, SQLite WAL/FTS5, stdio MCP ve yerel HTML/JS/CSS yönetim ekranı kullanır. Çekirdek `second_brain/`, testler `tests/`, kurulum/değerlendirme `scripts/`, ADR'ler `docs/adr/`, tarihsel kanıtlar `reports/`, sağlayıcı kaynak ve lisans kopyaları `third_party/`, istemci sözleşmeleri `integrations/` altındadır. Kesin bağımlılıklar pyproject.toml ve requirements.lock içindedir; opsiyonel FastEmbed/Mem0 ve OCR/ASR/video motorları bulunur.

## Korunacak çalışan mimari

- Tek kanonik SQLite; motorlar türev projeksiyon. `events`, `assets`, `memories` kaynak/provenance bağlantıları; AES-GCM orijinaller; içerik hash'leri.
- `MemoryType`: facts/preferences, events, inferences, project state, decisions, corrections, lessons, procedures, skills, policies, external knowledge. Semantic/episodic/procedural/project/preference karşılıkları zaten vardır; artifact vault ayrıca saklanır. Working memory kalıcı bir özel tür değildir.
- Assertion kimliği ve sürümü, valid/known zaman aralıkları, güven sınıfı, kaynak ID'leri, önem, hassasiyet, proje scope'u, tenant, açık supersedes ve audit vardır. Sıradan açık beyan ile model çıkarımının kabulü ayrılır; korumalı POLICY sahip onayı gerektirir.
- `retrieval.py`: FTS5, BM25, hybrid/graf, isteğe bağlı vector/Mem0; ACL/zaman filtreleri. `prepare_context` global/proje POLICY kayıtlarını sözcüksel sorgudan bağımsız toplar. Bütçe UTF-8 byte üst sınırıyla hesaplanır; eksik politika bayrağı vardır.
- `core.py` orkestrasyon; `directory.py` harita/kart/kaynak erişimi; `remember.py` ve `assertions.py` konuşma beyanları; `queue.py` lease/retry; `privacy.py` erasure closure ve replay; `backup.py` şifreli snapshot/restore; `security.py` yetki ve risk işaretleri.
- `assistant_contract.py` host modele bağlam kullanımı önerir; MCP istemci/hook adaptörleri model üretim adaptörü değildir. `providers.py` yalnız açıkça yapılandırılmış loopback Ollama çıkarımı sunar; bulut model aileleri entegre değildir.
- `learning.py` tekrar eden feedback'ten sahip incelemesine tabi LESSON üretir. Çalıştırılabilir hata önleme veya bağımsız teslimat validator'ı yoktur.

## Eksikler ve teknik borç

1. POLICY serbest metindir; P0–P3, typed requirement, çatışma denetimi ve yürütme kapısı yoktur. Eksik bağlam bayrağının host model tarafından dikkate alınması garanti edilmez.
2. Ortak üretim modeli sözleşmesi, capability manifest, üretim/validation/correction döngüsü ve model aileleri arası transfer deneyi yoktur.
3. Skill uyumluluğu gerçek yürütme kanıtı değildir. Zorunlu adımları atlamayı engelleyen workflow yoktur.
4. Benchmark mevcut sentetik memory retrieval testidir. Gerçek model yanıt başarısı, A–F ablation, bağımsız judge/holdout ve güç analizi yapılmamıştır.
5. Kök neden doğrulanması, sınıflandırılmış error repository ve hatadan onaylı validator/regression terfisi eksiktir.
6. Dokümantasyondaki test sayıları tarihsel ve parçalıdır; yeni oturum için tek PROJECT_STATE.md yoktur. Bazı testler migration sayısı 9'u sabitler.

## Güvenlik ve veri bütünlüğü

Principal tenant/scope/clearance ve izinleri merkezi denetlenir; modele verilen token approval/delete/admin içermez. Harici metin kaynak olarak işlenir; risk regex'leri tam injection/poisoning savunması değildir. Kanonik SQLite/FTS plaintext; disk şifrelemesi uygulama dışında kalır. Tek API süreci ve process içi kilit varsayımı korunmalıdır; çok kiracılı internet servisi olarak değerlendirilmemiştir. Yedek silme/replay mevcut; yönetilmeyen kopyaları veya SSD forensic kalıntılarını silemez. Sonradan eklenen her kanonik tablonun export/erasure/backup entegrasyonu ayrıca gerekir; ilk dilim yeni tablo eklemeyecektir.

## Başlangıç doğrulaması

Komut: `.venv/Scripts/python.exe -m pytest -q --junitxml=reports/reliability-20261130/baseline.xml`.

Sonuç: **264 geçti**, **1 Qdrant local payload-index uyarısı**, **63.37 s**. Skip yok. Bu sonuç sentetik/yerel test kapsamıdır; bütün model ailelerinin çalıştığını göstermez.

Başlangıçta çalışma ağacı zaten değiştirilmişti: `MCP_REFERENCE.md`, `second_brain/mcp_server.py`, `tests/test_mcp.py`. Bu değişiklikler korunacak ve bu geliştirmeye mal edilmeyecek.
