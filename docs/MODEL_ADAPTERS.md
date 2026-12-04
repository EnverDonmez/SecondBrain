# Model bağımsızlığı

`ModelAdapter`: name, version, Capabilities ve `generate(ModelRequest)->ModelResponse` ortak sözleşmesidir. Manifest context/output limitleri, özellik kümesi ve `verified_live` durumunu taşır. İsimden capability tahmini yapılmaz; desteklenmeyen özellik açık hata verir. Streaming, tools, multimodal ve reasoning özellikleri ancak açık manifest ve uygun transport olduğunda istenebilir; şu anda uygulanmış değildir.

`ScriptedAdapter` yalnız offline test double'dır. GPT/Claude/Gemini/Llama/DeepSeek/Mistral/Qwen entegrasyonu veya gerçek model transfer kanıtı değildir. Mevcut `providers.OllamaProvider` bellek çıkarımı için korunur; yeni sözleşmeye otomatik adapte edilmedi. Bu dilimde uzaktan veya ücretli generation transport yoktur.

Yanıt token ve maliyet alanları opsiyoneldir; bilinmeyenler None kalır. HTTP formatları, credentials, rate-limit/retry/backoff, streaming eventleri, güvenli media aktarımı, context tokenizer ve model sürüm manifestleri sonraki sağlayıcı dilimidir. Network retry validator correction döngüsünden ayrı tasarlanmalıdır.

Gerçek transport testi ayrı işaretlenmeli, sentetik ve açıkça izinli veri kullanmalı, model/sürüm ve harcama üst sınırını kaydetmeli; API anahtarı yokluğu mock ile gizlenmemelidir. Bellek hiçbir adaptöre ait değildir, bu nedenle adaptör değişimi Registry kayıtlarını değiştirmez.
