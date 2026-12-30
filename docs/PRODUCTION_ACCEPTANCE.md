# Üretim kabulü — oturum 3

30 Kasım 2026. HTTP, fresh stdio, gerçek CLI fixture ve Desktop ayrı yüzeylerdir. Birindeki PASS diğerine aktarılmaz. Nihai durum reports/session3-20261130/REPORT.md ve verification.json içindedir.

## Bakım

`rotate-owner-key` yalnız service_lock boşken çalışır; servis kapatmaz. 48 rastgele byte'dan 64 karakter anahtar üretir. Önce eski credential'ı vault AES-GCM ile şifreleyip diskte authenticate eder, sonra atomic replace yapar. Recovery AAD veri dizinine bağlıdır; kimlik bilgisi çıktı verilmez. Restricted tokens ve yetkileri değiştirilmez. Servis yeniden açıldığında eski owner bearer ve owner-hash bağlı browser session geçersizdir.

```powershell
.\.venv\Scripts\python.exe -m second_brain --data data rotate-owner-key
# Yalnız acil, açıkça onaylanmış offline geri dönüş:
.\.venv\Scripts\python.exe -m second_brain --data data rotate-owner-key --rollback-id <rotation_id>
```

Rollback mevcut anahtar replacement hash ile eşleşmiyorsa reddedilir. Eski zayıf anahtar ve ona bağlı henüz expire olmamış owner oturumları geri gelebilir; olağan geri dönüş yolu değildir. Encrypted recovery aynı yerel master key'e bağlıdır; bağımsız afet yedeği değildir. Bakım öncesi ayrı encrypted DB/asset backup verify edilir. Restore korumaları ve tombstone replay mevcut backup suite ile doğrulanır; canlı veri üzerinde restore denenmez.

Yeni `mcp` başlangıçları `data/runtime/mcp-<pid>.json` içinde sır içermeyen loaded-version snapshot bırakır. Bunlar yerel operasyonel dosyalardır; kanonik veri veya uzaktan attestasyon değildir. PID'yi güncel host process tree ile eşleştirmeden güncel bağlantı kanıtı saymayın. Önceden açık süreçten geriye dönük snapshot üretilemez; içine kod enjekte edilmez.

## Günlük gözlem ve POLICY incelemesi

```powershell
.\.venv\Scripts\python.exe -m second_brain --data data doctor
.\.venv\Scripts\python.exe -m second_brain --data data usage --scope secondbrain
.\.venv\Scripts\python.exe -m second_brain --data data policy-review
```

`doctor.ready` veritabanı/servis/credential temel sağlık sonucudur; model başarısı veya Desktop trust değildir. Owner strength length kontrolü yalnız heuristiktir. `usage` son erişim, son context, son validator, makbuz, canonical aktif/pending POLICY sayıları ve delivery modlarını gösterir. Sayılar yetkili son 1000 olay penceresindedir. HTTP stateless olduğundan canlı bağlı istemci sayısı bilinmez; gözlenen client adı launch kanıtı değildir. Test acceptance ayrı geçici DB kullanır, canlıya test rule yazmaz.

`policy-review` tenant/scope/clearance filtresini korur; en çok 50 aday, kaynak başına 2000 karakter verir. Tam kaynak mevcut event read ile açılır. Kaynak actor alanı client-reported'dır; schema geçerliliği görev uyumu kanıtı değildir. Adayların gerekli workflow processor'ları yoksa UNVERIFIED görünür. P0/P1 yetkili scope'ta task_types filtresinden bağımsız mandatory'dir: erken onay kontrollü görevleri bloke edebilir.

Yerel arayüzde (`http://127.0.0.1:8765/`) owner olarak adayın kaynağını açıp Approve/Reject kullanın. Hide temporal history'yi korur; yeni aktif sürümü otomatik eski sürüme döndürmez. Aynı mevcut API: POST `/api/memories/<id>/approve|reject|hide`. Restricted model credential'ı bu işlemleri yapamaz. Ajanın owner dosyasını okuyabilmesi bağımsız insan onayı değildir; canlı critical adayları kendiliğinden onaylamaz.

## Desktop güven ve kabul sınırı

Resmî [hook rehberi](https://learn.chatgpt.com/docs/hooks): Desktop composer **Review hooks** veya **Settings > Hooks**, CLI `/hooks`. Hash değişen hook yeniden review ister. Proje dosyasının bulunması trust/execution kanıtı değildir. Production trust bypass kullanılmaz. Bu oturumda CUA ağacı/görseli eşleşmediğinden tıklama yapılmadı; kullanıcı review yapar. Bağımsız click reviewer kuralı korunur.

Desktop kabulü için kişisel verisiz ayrı proje/scope ve restricted token kullanın. Yeni session/prompt/Stop server receipts, sentinel'in gerçek host context'ine aktarımı ve görünür advisory ihlal birlikte kaydedilmelidir. Compaction/resume ayrıca gerçek host üzerinde tetiklenmelidir. Yalnız lifecycle HTTP isteği bunu kanıtlamaz. Kendi engine/HTTP response gate çıktıyı withheld edebilir; dış Codex final cevabı advisory'dir.

Gerçek Desktop UserPromptSubmit kabulü için normal mesaj yazma alanı kullanılmalıdır; programatik mesaj gönderiminin aynı olayı ürettiği varsayılmaz. Tamamlanan negatif turun uyarısı yanıt altındaki **More actions → Hook stats → Stop** içinde incelenebilir; ayrı banner zorunlu değildir.
