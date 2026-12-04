# Deney protokolü taslağı — canlı deney henüz başlamadı

1. Başlangıç kararını kaydet: model aileleri, sabit sürümler, donanım, split/hash/lisans, tool allowlist, evaluator, hipotez/estimand ve harcama üst sınırı. API bütçesi olmadan ücretli deney çalıştırma.
2. A–F koşulları: A model; B standart memory/context; C structured/hybrid memory; D ayrıca rule gates; E ayrıca bağımsız validation; F ayrıca onaylı executable error prevention. Şu anki demo F yalnız bounded correction içerir; bu koşul gerçek F yerine kullanılamaz.
3. Development pilotta varyans/latency/cost ölç, power/sample size ve minimum anlamlı etkiyi belirle. Geliştirme sonuçları confirmatory bulgu değildir.
4. Matched task/model sürümü/temperature/output budget/araç erişimiyle grup sırasını randomize et veya dengeli blokla; seed desteklenmiyorsa açıkça yaz. En az birden çok bağımsız örnekleme tekrarı; sayı pilot/power analiziyle sabitlensin.
5. Aynı maliyet rejimi ve doğal çalışma rejimini ayrı koş; fail ve rate-limit sayısını kaydet. Arızalı koşulu sessizce başarı setinden çıkarma.
6. H4 için train hatasından önlem üret, pozitif/negatif sandbox regression ve insan review kaydet. Approval sonrası önlem version/hash'ini kilitle. H5 için yalnız family A deneyiminden edinilen önlemi held-out B/C'ye taşı; capability kapsamını sabitle.
7. Final test boyunca learning freeze; değerlendirme memory'si ayrı temporary store; test sızıntısı olursa etkilenen deney geçersiz sayılıp raporlansın.
8. Raw observables, decisions, blocked/incomplete, cost, latency ve config/code hash'lerini sakla. Özel chain-of-thought toplanmaz. Kör insan/judge disagreement alt örneklemi analiz et.
9. Önceden seçilen paired/cluster istatistik ve çoklu test düzeltmesiyle hesapla. Olumsuz/null sonuçları, örneklem yetersizliğini ve yanlış kabul/ret'i yayımla.

Güncel tekrar üretilebilir çalışma: `benchmarks/runners/README.md` offline demo. Gerçek API maliyeti 0; canlı model, benchmark holdout veya akademik hipotez sonucu değildir.
