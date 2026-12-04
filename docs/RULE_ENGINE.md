# Kural motoru

`Rule` ve `Check` Pydantic extra=forbid şemalarıdır. Boş etkisiz kural, geçersiz öncelik ve yinelenen check ID reddedilir. Kimlik, sürüm ve approval mevcut POLICY kaydına aittir; önerilen kayıt onay verilmeden etkili olmaz. Model çıkarımı/harici belge user rule yetkisine yükseltilemez.

```python
from second_brain.reliability import Check, Rule
rule = Rule(id="json_result", priority="P0", checks=[
    Check(id="result", validator="json_field_equals",
          parameters={"field": "result", "expected": "ok"})
])
# engine.policies.propose(rule, real_user_source_ids, principal, scope)
# Onay, mevcut MemoryRegistry yetki sınırını kullanır.
```

P0/P1 kontrollerinde yalnız PASS yeterlidir; FAIL/PARTIAL/UNVERIFIED/NOT_APPLICABLE teslimatı engeller. P2/P3 kontrol eksikleri PARTIAL olarak görünür. Zorunlu adım ve araçlar ile yasak işlemler preflight'ta uygulanır; daha düşük öncelikli yasak sessizce yok sayılmaz. İstenen adım sırası host pipeline sırasının alt dizisi olmalıdır.

Gerekli/yasak aynı işlem ve aynı artifact için uyumsuz boyut/hash kısıtları tespit edilir. Bu tam bir genel mantık çözücüsü değildir. Conditional predicates, dependency graph, expiry overrides ve genel çakışma çözümü ayrı aşamadadır. Kontrol parameters alanı validator tarafından doğrulanır; bozuk parametre PASS üretemez, UNVERIFIED/FAIL olur.

Kullanıcı kuralı host izinlerini veya sağlayıcı güvenlik sınırlarını değiştiremez. Metinden eval/exec, shell komutu veya import adı çalıştırılmaz. Kritik kurallara otomatik self-modification yoktur. Rollback eski içeriği yeni onaylı superseding sürüm olarak kaydetmektir; geçmişi silmek değildir.
