# Yanlışlanabilir hipotezler

Ön inceleme sonrası aday hipotezlerdir. Pilot yalnız development verisiyle varyans/maliyet tahmini yapar; nihai örneklem, minimum anlamlı etki ve analiz kararları holdout açılmadan sabitlenir. Beklenen yüzdeler sonuç olarak sunulmaz.

| Hipotez | Birincil karşılaştırma ve ölçüt | Desteklenmemesi / yanlışlanması |
|---|---|---|
| H1 | C vs B: aynı k/bütçe altında görev bazlı evidence recall@k farkı >0 | Fark sıfır/negatif veya önceden seçilen belirsizlik sınırı pozitif etkiyi desteklemiyor |
| H2 | D vs C: attempted kritik violation/görev oranı azalır | Azalma yok veya aşırı bloklama nedeniyle teslim edilen güvenilir görevler artmıyor |
| H3 | E vs D: yanlış artifact kabulü/yanlış aday oranı azalır | Yanlış kabul azalmaz; bağımsız validator kapsamı başarısız |
| H4 | F vs E: yeni görevlerde repeated error/görev oranı azalır | Holdout tekrar hatası azalmaz veya negatif genelleme oluşur |
| H5 | A-family önlemi, held-out B-family görevlerinde E'ye kıyasla aynı hata sınıfı riskini azaltır | Transfer yok/negatif veya yalnız aynı family'de çalışıyor |
| H6 | F vs A: tüm görevlerde doğru teslim/görev artar; ek cost/latency önceden belirlenmiş sınırlar içinde kalır | Güvenilirlik artmaz veya artış bütçe/teslimat kaybıyla kabul edilemez hâle gelir |

H2/H3 yanında yanlış ret ve completion zorunlu ikincil sonuçtur. H4/H5 eğitim, sandbox test ve değerlendirme görevleri ayrılmadan sınanamaz. Null ve olumsuz sonuçlar raporlanır; çoklu karşılaştırma düzeltmesi ve paired analiz önceden seçilir. Hiçbiri mevcut oturumda doğrulanmış değildir.
