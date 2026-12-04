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

Yeni suite gerÃ§ek temporary SQLite/FTS/erasure ve gerÃ§ek PNG byte iÅŸlemleri kullanÄ±r. Adapter testleri ScriptedAdapter'dÄ±r, canlÄ± saÄŸlayÄ±cÄ± deÄŸildir. Hata yollarÄ±: semantic miss, yanlÄ±ÅŸ classifier, yanlÄ±ÅŸ scope/tenant/clearance, dispute, invalid schema, dependency/order/forbidden operation, context overflow, unknown/error validator, retry exhaustion, provider error, original corruption, rule revision while running, audit clearance ve run/error erasure replay.

Property testi geÃ§ersiz dÃ¶nÃ¼ÅŸÃ¼mlerde negatif/sÄ±fÄ±r boyutun reddini araÅŸtÄ±rÄ±r. Benchmark tekrarlanabilirlik testi aynÄ± fixture/config iÃ§in karar ve oranlarÄ± eÅŸleÅŸtirir; latency veya random SQLite ID'lerinin bit dÃ¼zeyinde eÅŸitliÄŸi beklenmez. Keyword false acceptance hem eski profil kanÄ±tÄ± hem strict validator regresyonudur. Test seti development'tÄ±r; bilimsel holdout olarak kullanÄ±lamaz.

Yeni SQL migration yok; var olan upgrade/backup/restore testleri tam suite'te Ã§alÄ±ÅŸmaya devam eder. Hard timeout, gerÃ§ek provider rate-limit, OS sandbox, Ã¼retim font rendering ve genel kaynak entailment testleri henÃ¼z yoktur.
