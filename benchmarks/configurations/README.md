# A–F deney yapılandırmaları

Çalışan offline yapılandırmaların tek kod kaynağı `second_brain.reliability.demo.GROUPS` sözlüğüdür. Rapor bunun SHA-256 değerini içerir. A: çıplak scripted adaptör; B: mevcut standart bağlam; C: yapılandırılmış bağlam; D: ayrıca kural preflight; E: ayrıca bağımsız validator kapısı; F: ayrıca en fazla bir düzeltme. F henüz otomatik önlem öğrenen tam sistem değildir.

Bu fixture'lar geliştirici smoke testidir; model başarısı veya H1–H6 için A–F bilimsel ablation değildir. Canlı deney yapılandırmaları gerçek model/sürüm, sağlayıcı, manifest, token/maliyet/zaman sınırı, sampling, tekrar sayısı, seed desteği, araç izinleri, evaluator ve split hash'ini içermeden çalıştırılmamalıdır. Gerçek deney başlamadan önce `research/EXPERIMENT_PROTOCOL.md` izlenir.
