# Ãœretim kabulÃ¼ â€” oturum 3

30 KasÄ±m 2026. HTTP, fresh stdio, gerÃ§ek CLI fixture ve Desktop ayrÄ± yÃ¼zeylerdir. Birindeki PASS diÄŸerine aktarÄ±lmaz. Nihai durum reports/session3-20261130/REPORT.md ve verification.json iÃ§indedir.

## BakÄ±m

`rotate-owner-key` yalnÄ±z service_lock boÅŸken Ã§alÄ±ÅŸÄ±r; servis kapatmaz. 48 rastgele byte'dan 64 karakter anahtar Ã¼retir. Ã–nce eski credential'Ä± vault AES-GCM ile ÅŸifreleyip diskte authenticate eder, sonra atomic replace yapar. Recovery AAD veri dizinine baÄŸlÄ±dÄ±r; kimlik bilgisi Ã§Ä±ktÄ± verilmez. Restricted tokens ve yetkileri deÄŸiÅŸtirilmez. Servis yeniden aÃ§Ä±ldÄ±ÄŸÄ±nda eski owner bearer ve owner-hash baÄŸlÄ± browser session geÃ§ersizdir.

```powershell
.\.venv\Scripts\python.exe -m second_brain --data data rotate-owner-key
# YalnÄ±z acil, aÃ§Ä±kÃ§a onaylanmÄ±ÅŸ offline geri dÃ¶nÃ¼ÅŸ:
.\.venv\Scripts\python.exe -m second_brain --data data rotate-owner-key --rollback-id <rotation_id>
```

Rollback mevcut anahtar replacement hash ile eÅŸleÅŸmiyorsa reddedilir. Eski zayÄ±f anahtar ve ona baÄŸlÄ± henÃ¼z expire olmamÄ±ÅŸ owner oturumlarÄ± geri gelebilir; olaÄŸan geri dÃ¶nÃ¼ÅŸ yolu deÄŸildir. Encrypted recovery aynÄ± yerel master key'e baÄŸlÄ±dÄ±r; baÄŸÄ±msÄ±z afet yedeÄŸi deÄŸildir. BakÄ±m Ã¶ncesi ayrÄ± encrypted DB/asset backup verify edilir. Restore korumalarÄ± ve tombstone replay mevcut backup suite ile doÄŸrulanÄ±r; canlÄ± veri Ã¼zerinde restore denenmez.

Yeni `mcp` baÅŸlangÄ±Ã§larÄ± `data/runtime/mcp-<pid>.json` iÃ§inde sÄ±r iÃ§ermeyen loaded-version snapshot bÄ±rakÄ±r. Bunlar yerel operasyonel dosyalardÄ±r; kanonik veri veya uzaktan attestasyon deÄŸildir. PID'yi gÃ¼ncel host process tree ile eÅŸleÅŸtirmeden gÃ¼ncel baÄŸlantÄ± kanÄ±tÄ± saymayÄ±n. Ã–nceden aÃ§Ä±k sÃ¼reÃ§ten geriye dÃ¶nÃ¼k snapshot Ã¼retilemez; iÃ§ine kod enjekte edilmez.

## GÃ¼nlÃ¼k gÃ¶zlem ve POLICY incelemesi

```powershell
.\.venv\Scripts\python.exe -m second_brain --data data doctor
.\.venv\Scripts\python.exe -m second_brain --data data usage --scope secondbrain
.\.venv\Scripts\python.exe -m second_brain --data data policy-review
```

`doctor.ready` veritabanÄ±/servis/credential temel saÄŸlÄ±k sonucudur; model baÅŸarÄ±sÄ± veya Desktop trust deÄŸildir. Owner strength length kontrolÃ¼ yalnÄ±z heuristiktir. `usage` son eriÅŸim, son context, son validator, makbuz, canonical aktif/pending POLICY sayÄ±larÄ± ve delivery modlarÄ±nÄ± gÃ¶sterir. SayÄ±lar yetkili son 1000 olay penceresindedir. HTTP stateless olduÄŸundan canlÄ± baÄŸlÄ± istemci sayÄ±sÄ± bilinmez; gÃ¶zlenen client adÄ± launch kanÄ±tÄ± deÄŸildir. Test acceptance ayrÄ± geÃ§ici DB kullanÄ±r, canlÄ±ya test rule yazmaz.

`policy-review` tenant/scope/clearance filtresini korur; en Ã§ok 50 aday, kaynak baÅŸÄ±na 2000 karakter verir. Tam kaynak mevcut event read ile aÃ§Ä±lÄ±r. Kaynak actor alanÄ± client-reported'dÄ±r; schema geÃ§erliliÄŸi gÃ¶rev uyumu kanÄ±tÄ± deÄŸildir. AdaylarÄ±n gerekli workflow processor'larÄ± yoksa UNVERIFIED gÃ¶rÃ¼nÃ¼r. P0/P1 yetkili scope'ta task_types filtresinden baÄŸÄ±msÄ±z mandatory'dir: erken onay kontrollÃ¼ gÃ¶revleri bloke edebilir.

Yerel arayÃ¼zde (`http://127.0.0.1:8765/`) owner olarak adayÄ±n kaynaÄŸÄ±nÄ± aÃ§Ä±p Approve/Reject kullanÄ±n. Hide temporal history'yi korur; yeni aktif sÃ¼rÃ¼mÃ¼ otomatik eski sÃ¼rÃ¼me dÃ¶ndÃ¼rmez. AynÄ± mevcut API: POST `/api/memories/<id>/approve|reject|hide`. Restricted model credential'Ä± bu iÅŸlemleri yapamaz. AjanÄ±n owner dosyasÄ±nÄ± okuyabilmesi baÄŸÄ±msÄ±z insan onayÄ± deÄŸildir; canlÄ± critical adaylarÄ± kendiliÄŸinden onaylamaz.

## Desktop gÃ¼ven ve kabul sÄ±nÄ±rÄ±

ResmÃ® [hook rehberi](https://learn.chatgpt.com/docs/hooks): Desktop composer **Review hooks** veya **Settings > Hooks**, CLI `/hooks`. Hash deÄŸiÅŸen hook yeniden review ister. Proje dosyasÄ±nÄ±n bulunmasÄ± trust/execution kanÄ±tÄ± deÄŸildir. Production trust bypass kullanÄ±lmaz. Bu oturumda CUA aÄŸacÄ±/gÃ¶rseli eÅŸleÅŸmediÄŸinden tÄ±klama yapÄ±lmadÄ±; kullanÄ±cÄ± review yapar. BaÄŸÄ±msÄ±z click reviewer kuralÄ± korunur.

Desktop kabulÃ¼ iÃ§in kiÅŸisel verisiz ayrÄ± proje/scope ve restricted token kullanÄ±n. Yeni session/prompt/Stop server receipts, sentinel'in gerÃ§ek host context'ine aktarÄ±mÄ± ve gÃ¶rÃ¼nÃ¼r advisory ihlal birlikte kaydedilmelidir. Compaction/resume ayrÄ±ca gerÃ§ek host Ã¼zerinde tetiklenmelidir. YalnÄ±z lifecycle HTTP isteÄŸi bunu kanÄ±tlamaz. Kendi engine/HTTP response gate Ã§Ä±ktÄ±yÄ± withheld edebilir; dÄ±ÅŸ Codex final cevabÄ± advisory'dir.

Gerçek Desktop UserPromptSubmit kabulü için normal mesaj yazma alanı kullanılmalıdır; programatik mesaj gönderiminin aynı olayı ürettiği varsayılmaz. Tamamlanan negatif turun uyarısı yanıt altındaki **More actions → Hook stats → Stop** içinde incelenebilir; ayrı banner zorunlu değildir.
