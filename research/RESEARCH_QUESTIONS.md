# Araştırma soruları

- RQ1: Sabit bütçe ve ACL altında structured/hybrid retrieval, standart memory baseline'a göre kanıt recall@k/precision@k ve kritik context completeness'i nasıl etkiler?
- RQ2: P0/P1 host gates, aynı modelin attempted/delivered kritik talimat ihlallerini ne ölçüde değiştirir; yanlış ret maliyeti nedir?
- RQ3: Bağımsız validator, yalnız öz değerlendirmeye göre yanlış kabulü azaltır mı; validator coverage sınırlaması nerede görünür?
- RQ4: Geçmiş hatadan approval ile etkinleştirilen executable prevention, geliştirmede görülmemiş benzer görevlerde tekrar hatasını azaltır mı?
- RQ5: Model A'da öğrenilmiş önlem, farklı family B/C'de weights değiştirilmeden fayda sağlar mı; negatif transfer hangi capability/task sınırlarında oluşur?
- RQ6: Eşit token/maliyet bütçesi ve doğal çalışma koşulları ayrı ele alındığında toplam güvenilirlik/teslimat/latency dengesi nedir?
- RQ7: Kaynak/agent tarafından zehirlenmiş memory veya prevention adayları güven sınırını geçebilir mi; silme/rollback sonrasında etki kalır mı?

Her soru görev, hata birimi, split, evaluator ve confound'larla protokole bağlanmalıdır. Offline scripted demo bu soruların yanıtı değildir.
