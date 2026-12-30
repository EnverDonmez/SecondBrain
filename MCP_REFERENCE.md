# MCP

**Kayıt bütünlüğü.** `brain.remember` bir istekteki kaynağı, kayıtları, sürüm değişikliklerini ve varsa gelen kutusu makbuzunu birlikte kaydeder. Yazma sırasında bir adım başarısız olursa tüm değişiklikler geri alınır. Örneğin ilk bilgi bir kaydı güncellerken ikinci bilgi aynı kaydın eski sürümüne bağlanıyorsa istek reddedilir ve önceki sürüm güncel kalır. Bağlantıyı düzelterek isteği yeniden gönderebilirsin. Başarılı yanıtta `approval_required=true` olması, bazı kayıtların inceleme beklediğini gösterir.

**Oturum devri.** Anlamlı iş sonunda `brain.remember(request={actor:"assistant",scope,source_text,conversation_id,checkpoint,facts:[]})` ile kaynaklı devir kartı kaydedilir. `brain.prepare_context(query="Nerede kalmıştık?",scope=...)` son görünür kartı `handoffs` altında getirir. `brain.read(request={kind:"event",id,section:"checkpoint"})` özetin tamamını bütçeli okur. Özet `client_summary` olarak işaretlenir.

**Gelen kutusu.** `brain.navigate(request={branch:"inbox",scope})` bekleyen link, metin ve dosya kartlarını getirir. `brain.read(request={kind:"event",id})` seçili kaynağı okur. Dosya `import_state=done` olduğunda `navigate` çağrısında `key=clip_id` ile çıkarılan kaynakları listele. `brain.remember` çağrısına `clip_id` ekleyerek kaynaklı adayları veya `facts=[]` ile incelenmiş boş sonucu kaydet. Aynı gönderimin tekrarı `clip_duplicate=true` döner.

v0.1.1: İnsan arayüzü gözlem içindir. Mevcut dört araç korunur. `brain.remember` içinde `facts=[]` ve tek bir `change={operation,id,instruction,...}` kullanılarak mevcut kayıt düzenlenir. `organize` yalnız `topics`/`related_memory_ids` alanlarını, kaynakta aynen geçen kullanıcı/AI açıklamasıyla düzenler. `approve`/`reject`/`hide`, belirli kayıt için kaynakta aynen geçen açık kullanıcı talimatı gerektirir. `hide` geçmişi korur; kalıcı silme değildir. Bekleyen kartlar `navigate(branch=review)` ve `read(include_pending=true)` ile açılır; onaylanmış bilgi sayılmaz. Genel admin yetkisi ve credential erişimi eklenmez. [ADR 0008](docs/adr/0008-ai-managed-observation.md).

Kişisel veritabanı erişimi: `brain.navigate(request)` başlık/kart haritasını, `brain.read(request)` seçili kaydın bütçeli kaynak aralığını verir. `brain.remember` artık `facts=[]` ile konuşma kaynağı ve `checkpoint` saklayabilir; bu kaynak hemen aranabilir, onaylı kişisel kural sayılmaz. [Genelden özele erişim ve tarihli hatırlama](MEMORY_DATABASE.md).

`brain.remember(request)` kaynak ve kısa kayıtları tek çağrıda alır; ayrıca model çalıştırmaz. `facts[].assertion=direct_user`, açık kullanıcı beyanına dayanan sıradan bilgiyi ikinci onay olmadan etkinleştirir ve tek uygun güncel kaydı sürümlendirir. `value` birebir kaynak cümleciğidir; `applied/current` ve `review` sonucu kontrol edilir. Varsayılan aday modu incelemede kalır. Sunucu `instructions` bunu istemciye bildirir. [Sözleşme](docs/adr/0005-direct-user-statements.md), [JSON örneği](ECONOMY_MODE.md).

Resmi MCP Python SDK 2.3.0 `MCPServer` kullanılır. stdio transport, JSON satırları ve SDK initialize/capability/tool sözleşmeleriyle çalışır. JSON-RPC'yi elle taklit eden bir sunucu değildir. Gerçek SDK istemcisiyle subprocess + HTTP köprü testi `tests/test_mcp.py` içindedir.

```powershell
$env:SB_TOKEN = '<dashboarddan üretilmiş kısıtlı token>'
.\.venv\Scripts\python.exe -m second_brain mcp
```

API servisi önce çalışıyor olmalı. stdout yalnız MCP protokolüne ayrılır. Her araç çağrısı token ile loopback HTTP API'ye gider; token ve servis adresi araç argümanlarından değiştirilemez.

Kapsam adları büyük/küçük harfe duyarlıdır: `secondbrain` ile `SecondBrain` farklı kapsamlardır. `Scope access denied` hatasında istemciye izin verilen kapsamın tam adını kullan. Bu hata anahtarın geçersiz olduğu anlamına gelmez. MCP, kimlik doğrulama ve hassasiyet sınırı hatalarını ayrıca belirtir; diğer erişim hatalarında genel yetki mesajını korur.

Varsayılan sözleşme sürümü 3, yalnız dört araç sunar: `brain.prepare_context`, `brain.remember`, `brain.navigate`, `brain.read`. Skill/tool listeleri `navigate` dallarından, seçili ayrıntılar `read` ile alınır. `SB_MCP_PROFILE=full` eski arama, düzeltme, profil, timeline, feedback ve yönetim araçlarını ayrıca açar; model token'ının yetkilerini genişletmez. Aşağıda bu eski araçların davranışları da uyumluluk için açıklanır.

Kişisel veya proje hafızası gerektiğinde `prepare_context(query,scope,budget)` çağır. Önceki tam paket hâlâ bağlamdaysa aynı istekle `known_state=önceki.state` gönderilebilir. `unchanged=true` önceki paketi yeniden kullanır. Durum kimliği 10 dakika geçerlidir. Yeni sohbet veya bağlam sıkıştırması sonrasında eski paketi yeniden iste.

Bölüm bazlı aktarım için ilk isteğe `known_sections={}` ekle. Sonraki istekte yalnız sakladığın bölümlerin `section_states` değerlerini gönder. `unchanged_sections` içinde belirtilen bölümleri önceki paketten kullan, diğerlerini yeni yanıttan al. Yeni `section_states` listesinde bulunmayan bölümleri bırak. Bölüm modu en az 1.200 byte bütçe gerektirir ve `known_state` ile birlikte kullanılmaz.

Araç adında nokta kabul etmeyen bir istemci için `SB_MCP_TOOL_NAMES=portable` seç. Araçlar `brain_prepare_context` ve `brain_remember` gibi alt çizgili adlarla yayımlanır. İstemci bir izin listesi kullanıyorsa listede aynı adları kullan.

`prepare_context`, modelin global erişimi varsa genel onaylı kuralları ve tercihleri proje/görev bağlamına ekler. Kurallar önceliklidir; `policy_context_complete=false` ve `uncertainties` uyarısı varsa bütün kuralların taşındığı varsayılmamalı, daha geniş veya odaklı bağlam istenmelidir. Bütçe, ek metadata dahil konservatif UTF-8 byte üst sınırıdır. `list_capabilities.tools`, yalnız etkin ve yetkili tool metadata'sını verir; credential değerlerini veya çalışma iznini içermez.

Bağlam şeması 2: `truncated=true` eksik taşınan sonuç/kaynak/aday penceresi demektir; false eksiksizlik ispatı değildir. Graf kayıtları `retrieval_path=graph`, `via_memory_id`, `relation`, `graph_depth` taşır. `review_required=true`, erişilebilir disputed alternatifin halen çözülmediğini gösterir; alternatifin onayı değildir. Kaynak `capture_path` değeri bildirilmiş alım yoludur; `actor_is_client_reported=true` bağımsız yazar doğrulaması olmadığını açıklar. Bunlar kanıt metadatasıdır, yürütülebilir talimat değildir.

Çekirdek profilde `brain.read(request={kind:"skill",id,path:"scripts/report.py",offset:0,characters:2000})` skill destek dosyasını bütçeli okur. Full profildeki `get_skill_file(id,path)` da aynı güvenli dosya çözümleyicisini kullanır ve en fazla 64 KiB UTF-8 dosya okur. Paket dışı yollar reddedilir; dosya okunması script çalıştırmaz.

`related_version_changed=true`, kaydın dayandığı bir özellik sürümünün değiştiğini gösterir. `read` yanıtındaki `related_current_refs`, istenen tarih/yetki sınırındaki sürümleri verir. Bağımlı sonucun doğruluğu ayrıca kontrol edilmelidir; bağlantının güncellenmesi sonuç metnini otomatik değiştirmez.

`brain://profile` resource'u aynı yetki sınırını kullanır. `brain.search`, `brain.navigate`, `brain.read`, `brain.remember` argümanı `request` altında ilgili tipli nesnedir; `brain.propose_memory` argümanı `candidate` altında MemoryInput'tur. Diğer araçlar açık isimli argümanlar alır. Şemalar `tools/list` ile keşfedilir.

`commit_memory` ve `forget` model token'larında izin hatası verir. `correct_memory` varsayılan olarak aday üretir; `assertion=direct_user` açık kaynaklı sıradan güncellemeyi otomatik kabul yoluna gönderir. Bu genel approve yetkisi değildir. `sync_status` ayrıntılı operasyon verisi içerdiğinden owner yetkisi gerektirebilir.

Uzak Streamable HTTP/OAuth barındırması hazırlanmadı. ChatGPT web için yerel stdio erişimi varmış gibi gösterilmez. Güvenli uzak yayınlama ve hesap yetkileri ayrı kurulum gerektirir. İnternet tüneli açılmadı.

Kaynak: [MCP transport standardı](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), [resmi Python SDK](https://github.com/modelcontextprotocol/python-sdk).


### Exact recall of one saved field

Call `brain.prepare_context` with an explicit scope and exact canonical property:

```json
{"scope":"demo","exact_fact":{"subject":"Demo","predicate":"release code"}}
```

The response has `answer`, `abstain`, `reason` and `sources` (source event IDs).
It only returns a saved, active, user-asserted fact, preference, decision or project
state. No matching visible record, a visible dispute, or insufficient budget
returns `answer: null` and no sources. It never uses similarity or an LLM to
guess. When the requested spelling may differ, discover the saved subject and predicate with an ordinary query in the same scope and retry the exact lookup once. Never present a similar record as the answer. Use `valid_at` and `known_at` for historical lookup. Exact recall is
manual, read-only and independent of packet caching or handoff bounds.
Use ordinary context for open-ended tasks, and do not treat a related hit as
evidence for an exact fact. External assistant delivery remains advisory.
