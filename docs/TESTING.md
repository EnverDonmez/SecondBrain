# Reliability testleri

Son kayıtlı ana paket326passed ve bir beklenen yerel Qdrant index uyarısıdır. Ayrı yerel Desktop tanı suite'i9passed. CLI iki-session inference fixture'ı ve gerçek Desktop sentetik iş akışı kabulü farklı kanıtlardır; hiçbiri gerçek LLM başarı oranı değildir. Ayrıntılar [public durum özetinde](../reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md).

Ham XML/loglar makine yolları ve yerel metadata içerebilir; yerel tutulmalıdır. Mevcut genel strateji [TESTING.md](../TESTING.md) içindedir. Gerektiğinde ana suite aşağıdaki şekilde çalıştırılabilir; yayın dokümanı güncellemesi kendi başına gereksiz test tekrarı gerektirmez.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_reliability.py -q
.\.venv\Scripts\python.exe -m pytest -q --junitxml=reports/local-tests.xml
.\.venv\Scripts\python.exe -m ruff check second_brain tests scripts
.\.venv\Scripts\python.exe -m ruff format --check second_brain tests scripts
.\.venv\Scripts\python.exe -m mypy second_brain --ignore-missing-imports --check-untyped-defs
```

Yeni suite gerçek temporary SQLite/FTS/erasure ve gerçek PNG byte işlemleri kullanır. Adapter testleri ScriptedAdapter'dır, canlı sağlayıcı değildir. Hata yolları: semantic miss, yanlış classifier, yanlış scope/tenant/clearance, dispute, invalid schema, dependency/order/forbidden operation, context overflow, unknown/error validator, retry exhaustion, provider error, original corruption, rule revision while running, audit clearance ve run/error erasure replay.

Property testi geçersiz dönüşümlerde negatif/sıfır boyutun reddini araştırır. Benchmark tekrarlanabilirlik testi aynı fixture/config için karar ve oranları eşleştirir; latency veya random SQLite ID'lerinin bit düzeyinde eşitliği beklenmez. Keyword false acceptance hem eski profil kanıtı hem strict validator regresyonudur. Test seti development'tır; bilimsel holdout olarak kullanılamaz.

Yeni SQL migration yok; var olan upgrade/backup/restore testleri tam suite'te çalışmaya devam eder. Hard timeout, gerçek provider rate-limit, OS sandbox, üretim font rendering ve genel kaynak entailment testleri henüz yoktur.
