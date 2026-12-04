# Tekrar üretim

Depo kökünde:

```powershell
.\.venv\Scripts\python.exe -m second_brain.reliability.demo --dataset benchmarks/datasets/reliability-development-v1.json --output benchmarks/results/offline-development-v1.json --repeats 3
```

Runner yalnız geçici sentetik veritabanları açar; `data/` veya kullanıcı anahtarları kullanılmaz. Ücretli/uzak model çağrısı yapmaz. Sonuç zamanı ve latency değişebilir; aynı fixture ve konfigürasyonda kararlar ve oranlar tekrarlanmalıdır. Bilimsel holdout bu demo runner'ına verilmez.
