# Context derleme

Task: görev kimliği, query, açık scope, task_type, A–D seviyesi, UTF-8 byte bütçesi, çıktı token sınırı, en fazla 0–3 correction ve hassasiyet. İlk sürüm sınıflandırmayı host'tan alır; unknown ve P0/P1 geniş seçimi güvenli fallback'tir. Otomatik model tabanlı task/project classifier henüz yoktur.

Önce zorunlu kurallar tam JSON ve memory ID/sürümüyle eklenir; reason=mandatory_scope/task_scope nedenini açıklar. Kurallar sığmazsa generation başlamaz. Sonra mevcut hibrit erişimden en çok 12 kanıt, trust ve source_event_ids ile eklenir. Kanıtlar kesilebilir; `omitted_evidence` ve `no_task_evidence` görünürdür. Kritik kuralların içerik sıkıştırması yapılmaz.

Bütçe serileştirilmiş context'in UTF-8 byte uzunluğudur; gerçek provider tokenizer değildir. ModelAdapter preflight ayrıca request serialization, çıktı rezervi ve 256 framing payını capability context_window ile karşılaştırır. Gelecek transport kendi gerçek payload/token denetimini yapmak zorundadır. Bilinmeyen maliyet sıfırmış gibi yazılmaz.

Snapshot modelin değiştiremeyeceği host kopyasından her denemede yeniden üretilir; validator'a gönderilen byte'lar da ayrı kopyadır. Kaynak metin sistem talimatı değildir. Log yalnız referans ve ölçümleri tutar; tam context'i isteyen trusted caller dönen compile_context paketini yetkili olarak inceleyebilir. Kalıcı context dashboard'u henüz eklenmedi.
