# Client Adapter Layer â€” oturum 2

ModelAdapter generation API/sÃ¼rÃ¼m/capability ile, Client Adapter uygulamanÄ±n lifecycle olaylarÄ± ve context/receipt aktarÄ±mÄ±yla ilgilenir. `client_adapters.py`, `client_hook.py` ve `client_config.install_codex_hooks` mevcut memory MCP, capture ve API altyapÄ±sÄ±nÄ± kullanÄ±r. Yeni hook raw prompt/yanÄ±tÄ± kalÄ±cÄ± loglamaz; eski explicit transcript capture ayrÄ± kalÄ±r.

Kurulu desktop 26.1120.6357.0 iÃ§indeki CLI `0.171.0-alpha.13.2`, hooks=stable/true dÃ¶ndÃ¼rdÃ¼. [Resmi dokÃ¼man](https://learn.chatgpt.com/docs/hooks) SessionStart, UserPromptSubmit, Pre/PostCompact, Pre/PostToolUse, Stop ve SessionEnd yÃ¼zeylerini aÃ§Ä±klar. Manifest bunlarÄ± kapsar; production staging altÄ± dÃ¼ÅŸÃ¼k frekanslÄ± olayÄ± kurar. Her tool iÃ§in sÃ¼reÃ§ baÅŸlatma varsayÄ±lan olarak aÃ§Ä±lmaz. DiÄŸer client Ã¶rnekleri gerÃ§ek host doÄŸrulamasÄ± sayÄ±lmaz.

SessionStart/UserPromptSubmit bounded context getirir. Server tarafında PostCompact state reset sözleşmesi vardır; bu client sürümünde compaction sonrası context aktarımı gerçek host kabulüyle doğrulanmış değildir. Session/compaction sonrasÄ± eski known_state kabul edilmez. API mevcut revision/known_state desteÄŸini korur. Hook, host'un prior packet'Ä± tuttuÄŸunu doÄŸrulayamadÄ±ÄŸÄ± iÃ§in kalÄ±cÄ± kiÅŸisel context cache'i kurmaz ve otomatik cross-turn delta reuse varsaymaz; her prompt'ta yalnÄ±z ilgili bounded paket taÅŸÄ±nÄ±r. BÃ¼tÃ¼n DB gÃ¶nderilmez. Caller exact prior packet'Ä± tutuyorsa API known_state kullanabilir; revision deÄŸiÅŸince stale reuse reddedilir.

Stop'ta host last_assistant_message saÄŸlarsa registered validator otomatik Ã§alÄ±ÅŸÄ±r; yalnÄ±z sonuÃ§ metadata'sÄ± saklanÄ±r. Bu advisory/observational davranÄ±ÅŸtÄ±r. Codex dÄ±ÅŸ final cevabÄ± ve baÄŸÄ±msÄ±z tool'larÄ± genel olarak engellenmez. L4 yalnÄ±z kendi `ReliabilityEngine.run` ve `/api/reliability/validate` cevabÄ±nÄ±n output withholding sÄ±nÄ±rÄ±dÄ±r.

## GerÃ§ek test

`scripts/session2_codex_probe.py`: kurulu executable, iki ayrÄ± yeni session, gerÃ§ek yerel API ve hook subprocess'leri; inference aÃ§Ä±kÃ§a loopback SSE fixture. Ä°ki request'te sentetik mandatory rule backend body'ye ulaÅŸtÄ±; iki Stop otomatik FAIL kaydetti; canonical policy session deÄŸiÅŸiminde korundu. Prompt'ta belleÄŸi oku talimatÄ± yoktu. GerÃ§ek LLM baÅŸarÄ±sÄ±/saÄŸlayÄ±cÄ± entegrasyonu deÄŸildir. GerÃ§ek compaction/resume/tool/session-end olaylarÄ±nÄ±n tamamÄ± tetiklenmedi; bunlar UNVERIFIED kalÄ±r.

YalnÄ±z bu gÃ¶zden geÃ§irilmiÅŸ sentetik test iÃ§in resmi one-off hook-trust flag kullanÄ±ldÄ±. Ä°lk deneme baÅŸlangÄ±Ã§ plugin fetch'i yÃ¼zÃ¼nden timeout oldu; yalnÄ±z testin doÄŸrulanmÄ±ÅŸ orphan git sÃ¼reÃ§leri kapatÄ±ldÄ±. Ä°kinci denemede plugins/apps/remote_plugin kapatÄ±larak iki exit code 0 alÄ±ndÄ±. Ãœcretli API Ã§aÄŸrÄ±sÄ± yoktur.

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
