# Güvenilirlik katmanı

Client Adapter → lifecycle context/receipt → advisory Stop validation ve kontrollü validation HTTP cevabı mevcut kanonik store üzerinde çalışır. [Client sözleşmesi](CLIENT_ADAPTERS.md), [gözlemlenebilirlik](OBSERVABILITY.md), [prevention](ERROR_LEARNING.md) ve [public durum özeti](../reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md) kapsamı açıklar. Migration010 gözlem clock/index ayrımını değiştirir; yeni kanonik depo yoktur.

Bu belge yeni opt-in katmanı açıklar. Mevcut bellek ürününün ana mimarisi `../ARCHITECTURE.md` ve ADR 0001–0008'de korunur.

```mermaid
flowchart TD
  T[Task: açık scope ve doğrulama seviyesi] --> P[Onaylı ve geçerli POLICY kuralları]
  P --> C[Zorunlu kurallar + bütçeli kanıt bağlamı]
  C --> G[Workflow / izin / capability preflight]
  G --> M[ModelAdapter]
  M --> W[Host tarafından kayıtlı yerel processors]
  W --> V[Bağımsız byte / JSON validators]
  V -->|FAIL veya UNVERIFIED| E[Kalıcı sınıflandırılmış hata]
  E -->|en fazla 3 düzeltme| M
  V -->|Kritik kontroller PASS| R[Politika sürümünü tekrar kontrol et]
  R --> D[Kontrollü teslimat]
```

`Brain.reliability` lazy Python erişimidir; mevcut MCP/HTTP akışı otomatik olarak bu kapıya alınmamıştır. Güvence yalnız `ReliabilityEngine.run` üzerinden yönetilen çıktı için geçerlidir. Bağımsız host çıktısı veya işlemcinin saklı davranışı üzerinde genel kontrol iddia edilmez.

`schema.py` sözleşmeler, `policies.py` kanonik kural erişimi ve context, `models.py` adaptör sözleşmesi, `engine.py` sıralı yürütme, `validation.py` kontroller, `metrics.py` açık paydalar ve `demo.py` sentetik runner içerir. Yeni framework, servis, tablo veya dependency eklenmedi.

Kurallar/bağlam aynı DB kilidi altında snapshot alınır; yavaş üretim kilit dışında çalışır. Teslimden önce seçili kural ID/değerleri ve getirilen kanıtların güncellik/erişimi tekrar karşılaştırılır. Değişiklikte çıktı engellenir. Dönen byte'lar host'un o andaki sonucudur; sonradan kural değişikliğinin teslim edilmiş dosyaları geri çağırması garanti edilmez.

Oturum3: ContextInput.automatic fingerprint'in parçasıdır; lifecycle bunu server-side true zorlar. Economy derleyici global preference eklemez, global POLICY'yi korur; automatic resource routing global kartları dışlar. Manuel MCP packet sözleşmesi korunur. Hook yalnız loopback'tir, python -I ile başlar; pre-auth health/data-dir instance kontrolü remote attestation değildir. Yeni depo/dependency yok. POLICY review kanonik records ve source events'i kullanır; test kanıtı yoksa UNVERIFIED. Runtime startup JSON'ları yalnız yerel operasyonel evidence'dır.
