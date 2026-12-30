# Client Adapter Layer — oturum 2

ModelAdapter generation API/sürüm/capability ile, Client Adapter uygulamanın lifecycle olayları ve context/receipt aktarımıyla ilgilenir. `client_adapters.py`, `client_hook.py` ve `client_config.install_codex_hooks` mevcut memory MCP, capture ve API altyapısını kullanır. Yeni hook raw prompt/yanıtı kalıcı loglamaz; eski explicit transcript capture ayrı kalır.

Kurulu desktop 26.1120.6357.0 içindeki CLI `0.171.0-alpha.13.2`, hooks=stable/true döndürdü. [Resmi doküman](https://learn.chatgpt.com/docs/hooks) SessionStart, UserPromptSubmit, Pre/PostCompact, Pre/PostToolUse, Stop ve SessionEnd yüzeylerini açıklar. Manifest bunları kapsar; production staging altı düşük frekanslı olayı kurar. Her tool için süreç başlatma varsayılan olarak açılmaz. Diğer client örnekleri gerçek host doğrulaması sayılmaz.

SessionStart/UserPromptSubmit bounded context getirir. Server tarafında PostCompact state reset sözleşmesi vardır; bu client sürümünde compaction sonrası context aktarımı gerçek host kabulüyle doğrulanmış değildir. Session/compaction sonrası eski known_state kabul edilmez. API mevcut revision/known_state desteğini korur. Hook, host'un prior packet'ı tuttuğunu doğrulayamadığı için kalıcı kişisel context cache'i kurmaz ve otomatik cross-turn delta reuse varsaymaz; her prompt'ta yalnız ilgili bounded paket taşınır. Bütün DB gönderilmez. Caller exact prior packet'ı tutuyorsa API known_state kullanabilir; revision değişince stale reuse reddedilir.

Stop'ta host last_assistant_message sağlarsa registered validator otomatik çalışır; yalnız sonuç metadata'sı saklanır. Bu advisory/observational davranıştır. Codex dış final cevabı ve bağımsız tool'ları genel olarak engellenmez. L4 yalnız kendi `ReliabilityEngine.run` ve `/api/reliability/validate` cevabının output withholding sınırıdır.

## Gerçek test

`scripts/session2_codex_probe.py`: kurulu executable, iki ayrı yeni session, gerçek yerel API ve hook subprocess'leri; inference açıkça loopback SSE fixture. İki request'te sentetik mandatory rule backend body'ye ulaştı; iki Stop otomatik FAIL kaydetti; canonical policy session değişiminde korundu. Prompt'ta belleği oku talimatı yoktu. Gerçek LLM başarısı/sağlayıcı entegrasyonu değildir. Gerçek compaction/resume/tool/session-end olaylarının tamamı tetiklenmedi; bunlar UNVERIFIED kalır.

Yalnız bu gözden geçirilmiş sentetik test için resmi one-off hook-trust flag kullanıldı. İlk deneme başlangıç plugin fetch'i yüzünden timeout oldu; yalnız testin doğrulanmış orphan git süreçleri kapatıldı. İkinci denemede plugins/apps/remote_plugin kapatılarak iki exit code 0 alındı. Ücretli API çağrısı yoktur.

## Deployment ve seviyeler

Hook üretimi unrelated handler'ları korur; farklı managed command review olmadan değiştirilmez. Kişisel yollar içeren .codex konfigürasyonu ve yedekleri Git kapsamı dışındadır. Proje güveni ile tek tek hook güveni ayrı aşamalardır. Desktop'ta Review hooks / Settings > Hooks, CLI'da /hooks ile inceleme gerekir. Katalog trusted/enabled durumu gerçek model bağlamı ve server receipt ile birlikte kontrol edilmelidir.

4 Aralık2026'da ayrı sentetik projede gerçek Desktop yazma alanından pozitif ve negatif kabul doğrulandı: UserPromptSubmit bağlamı, Stop PASS/FAIL, model girişinde POLICY ve server auditli receipt eşleşti. Yerel tanılama wrapper'ı özgün modülü değiştirmeden çağırdı. Uyarı More actions → Hook stats → Stop içinde görüldü; dış final cevap advisory kaldı. Programatik mesaj gönderimi UserPromptSubmit testi yerine sayılmadı. Bu tekrar ilk kör deney veya LLM başarı benchmark'ı değildir.

| Yüzey | Kanıtlanan kapsam | Sınır |
|---|---|---|
| Codex Desktop, izole sentetik proje | Otomatik context ve Stop validation | Kullanıcı host trust gerekir; gerçek compaction/reopen kapsamının tamamı yok |
| Gerçek kurulu CLI, izole fixture | İki session hook/context/Stop | Inference loopback protokol fixture'ı |
| Kendi runner / controlled HTTP response | Kritik FAIL/UNVERIFIED çıktısını withheld etme | Dış Codex final cevabı veya bağımsız tool'lar değil |
| Claude Code/Gemini CLI/Cursor | Sözleşme/örnek normalizer | Gerçek deployment testi yok |

[Yayınlanabilir kanıt özeti](../reports/PUBLIC_RELIABILITY_STATUS_2026-12-04.md). Ham yerel süreç/oturum kayıtları public dağıtıma alınmaz.
