# GÃ¼venilirlik katmanÄ±

Client Adapter → lifecycle context/receipt → advisory Stop validation ve kontrollü validation HTTP cevabı mevcut kanonik store üzerinde çalışır. [Client sözleşmesi](CLIENT_ADAPTERS.md), [gözlemlenebilirlik](OBSERVABILITY.md), [prevention](ERROR_LEARNING.md) ve [public durum özeti](../reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md) kapsamı açıklar. Migration010 gözlem clock/index ayrımını değiştirir; yeni kanonik depo yoktur.

Bu belge yeni opt-in katmanÄ± aÃ§Ä±klar. Mevcut bellek Ã¼rÃ¼nÃ¼nÃ¼n ana mimarisi `../ARCHITECTURE.md` ve ADR 0001â€“0008'de korunur.

```mermaid
flowchart TD
  T[Task: aÃ§Ä±k scope ve doÄŸrulama seviyesi] --> P[OnaylÄ± ve geÃ§erli POLICY kurallarÄ±]
  P --> C[Zorunlu kurallar + bÃ¼tÃ§eli kanÄ±t baÄŸlamÄ±]
  C --> G[Workflow / izin / capability preflight]
  G --> M[ModelAdapter]
  M --> W[Host tarafÄ±ndan kayÄ±tlÄ± yerel processors]
  W --> V[BaÄŸÄ±msÄ±z byte / JSON validators]
  V -->|FAIL veya UNVERIFIED| E[KalÄ±cÄ± sÄ±nÄ±flandÄ±rÄ±lmÄ±ÅŸ hata]
  E -->|en fazla 3 dÃ¼zeltme| M
  V -->|Kritik kontroller PASS| R[Politika sÃ¼rÃ¼mÃ¼nÃ¼ tekrar kontrol et]
  R --> D[KontrollÃ¼ teslimat]
```

`Brain.reliability` lazy Python eriÅŸimidir; mevcut MCP/HTTP akÄ±ÅŸÄ± otomatik olarak bu kapÄ±ya alÄ±nmamÄ±ÅŸtÄ±r. GÃ¼vence yalnÄ±z `ReliabilityEngine.run` Ã¼zerinden yÃ¶netilen Ã§Ä±ktÄ± iÃ§in geÃ§erlidir. BaÄŸÄ±msÄ±z host Ã§Ä±ktÄ±sÄ± veya iÅŸlemcinin saklÄ± davranÄ±ÅŸÄ± Ã¼zerinde genel kontrol iddia edilmez.

`schema.py` sÃ¶zleÅŸmeler, `policies.py` kanonik kural eriÅŸimi ve context, `models.py` adaptÃ¶r sÃ¶zleÅŸmesi, `engine.py` sÄ±ralÄ± yÃ¼rÃ¼tme, `validation.py` kontroller, `metrics.py` aÃ§Ä±k paydalar ve `demo.py` sentetik runner iÃ§erir. Yeni framework, servis, tablo veya dependency eklenmedi.

Kurallar/baÄŸlam aynÄ± DB kilidi altÄ±nda snapshot alÄ±nÄ±r; yavaÅŸ Ã¼retim kilit dÄ±ÅŸÄ±nda Ã§alÄ±ÅŸÄ±r. Teslimden Ã¶nce seÃ§ili kural ID/deÄŸerleri ve getirilen kanÄ±tlarÄ±n gÃ¼ncellik/eriÅŸimi tekrar karÅŸÄ±laÅŸtÄ±rÄ±lÄ±r. DeÄŸiÅŸiklikte Ã§Ä±ktÄ± engellenir. DÃ¶nen byte'lar host'un o andaki sonucudur; sonradan kural deÄŸiÅŸikliÄŸinin teslim edilmiÅŸ dosyalarÄ± geri Ã§aÄŸÄ±rmasÄ± garanti edilmez.

Oturum3: ContextInput.automatic fingerprint'in parÃ§asÄ±dÄ±r; lifecycle bunu server-side true zorlar. Economy derleyici global preference eklemez, global POLICY'yi korur; automatic resource routing global kartlarÄ± dÄ±ÅŸlar. Manuel MCP packet sÃ¶zleÅŸmesi korunur. Hook yalnÄ±z loopback'tir, python -I ile baÅŸlar; pre-auth health/data-dir instance kontrolÃ¼ remote attestation deÄŸildir. Yeni depo/dependency yok. POLICY review kanonik records ve source events'i kullanÄ±r; test kanÄ±tÄ± yoksa UNVERIFIED. Runtime startup JSON'larÄ± yalnÄ±z yerel operasyonel evidence'dÄ±r.
