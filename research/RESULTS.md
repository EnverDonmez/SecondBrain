# Sonuçların kapsamı

**Gerçek LLM deneyi yapılmadı. H1–H6 için sonuç yoktur.** Başlangıç suite'i 264 test geçti; yeni test ve tam suite kanıtları `reports/reliability-20261130/` altındadır. Testlerin geçmesi akademik etki büyüklüğü değildir.

Offline scripted development smoke gerçek çalıştırılmıştır: `benchmarks/results/offline-development-keyword-v1.json` ve `offline-development-v1.json`. Altı sentetik case, üç aynı fixture tekrarı, altı A–F plumbing konfigürasyonu; 0 uzak API çağrısı. Üç tekrar yeni bağımsız görev sayılmaz. Bu dosyalar model performans grafiği veya publishable ablation değildir.

İlk keyword profili adversarial `result=wrong, comment=ok` yanıtını yanlış kabul etti. Hata gizlenmedi. Exact-field validator ve pozitif/negatif regresyon eklendi; ikinci profil bu bilinen development hatasını engeller. Aynı development verisi üzerinde düzeltme yapıldığı için holdout genellemesi veya gerçek model transferi iddia edilemez.

Bilimsel Results bölümü ancak kilitli final test, matched canlı modeller, maliyet sınırları ve önceden belirlenmiş istatistik tamamlandıktan sonra doldurulacaktır. Olumsuz veya null sonuçlar da korunacaktır.
