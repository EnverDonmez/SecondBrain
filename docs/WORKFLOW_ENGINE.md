# Yürütme

Opt-in sıra: context → generate → kayıtlı yerel processors → validate → policy snapshot recheck → deliver. `Processor` host tarafından kurulmuş callable, ad, tool ve operation taşır. Dinamik model kodu, shell veya serbest araç dispatch'i yoktur. Pipeline aşamaları benzersiz olmalıdır. Kurallar gerekli adım sırasını, tool varlığını ve yasak operasyonları denetler; modelin “yaptım” metni adım kanıtı değildir.

İzinler: caller read/capture ve proje clearance'ına sahip olmalıdır. Processor tool'ları explicit allowed_tools kümesine dahil olmalıdır. `external_side_effect=True` olan işlemciler şu an tümüyle engellenir; approval boolean'ıyla açılmaz. Transactional outbox/idempotency/insan onayı uygulanmadan gönderme/silme gibi dış yan etkiler bu runner'a eklenmemelidir.

Validation correction en fazla 3, varsayılan 1'dir. Provider veya processor exception'ı otomatik tekrar edilmez; genel exception metni loglanmaz. Senkron trusted callable için hard timeout veya OS sandbox henüz yoktur. Bu, keyfi kod çalıştırmak için güvenli sandbox değildir. Zaman/maliyet bütçesiyle transport cancellation ve subprocess izolasyonu ayrı iş ister.

Somut artifact bytes yalnız başarılı RunResult.artifact_bytes alanından trusted caller'a döner; JSON serialization bunları dışlar. Başarısız sonuçta output ve artifact_bytes boştur. Dosyaya yazma/yayınlama caller'ın ayrı yetkili sorumluluğudur; demo kişisel veri dizinine bağlanmaz.
