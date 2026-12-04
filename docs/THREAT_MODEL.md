# Tehdit modeli — ilk dilim

Varlıklar: kişisel assertion/source içerikleri, orijinal asset, kuralların yetkisi, teslimat durumu, model credentials ve audit metadata. Saldırgan: harici kaynak, model yanıtı veya kısıtlı agent token. Güvenilen bileşenler: owner, Python host code, kayıtlı processor/validator, yerel işletim sistemi. Kötü niyetli owner veya makine yöneticisi kapsam dışıdır.

| Tehdit | Uygulanan sınır | Artan risk |
|---|---|---|
| Belgeden kural zehirleme | trust + POLICY approval + external promotion testi | Sahte actor=user bildiren istemci sorunu mevcut host güven sınırıdır |
| Kuralın retrieval'da kaybı | exact scope SQL, P0/P1 sınıflandırmadan bağımsız | Caller yanlış scope verirse yetki dışı kural bilinemez |
| Context truncation | Zorunlu pakette overflow bloklaması | Byte üst sınırı provider tokenizer değildir |
| İşlem atlama / gizli tool | Host pipeline, allowlist, sıra | Trusted processor içindeki gizli davranış denetlenmez |
| Doğrulanmamış teslim | Kritikte yalnız PASS | Hatalı/yetersiz validator yanlış kabul edebilir |
| Çalışırken kural değişimi | Teslim öncesi snapshot kontrolü | Sonradan teslim edilmiş çıktı geri çağrılamaz |
| Log sızıntısı | İçeriksiz kodlar, clearance yükseltme, erasure family | Kimlik metadata'sı da hassas olabilir |
| Sonsuz düzeltme | 0–3 retry şeması | Tek trusted handler hard timeout olmadan bekleyebilir |
| Self-modification | Otomatik terfi veya exec yok | Manuel validator review insan hatasına açıktır |

Gelecek güvenlik kabulü: malicious transport/validator izolasyonu, bütçeli cancellation, approval+idempotency için outbox, holdout leakage denetimi ve çok kiracılı adversarial erişim testi. Bunlar yapılmış sayılmaz.
