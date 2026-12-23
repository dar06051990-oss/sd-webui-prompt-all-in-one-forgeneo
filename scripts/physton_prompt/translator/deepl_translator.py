import json
import requests
from scripts.physton_prompt.translator.base_tanslator import BaseTranslator


class DeeplTranslator(BaseTranslator):
    def __init__(self):
        super().__init__('deepl')

    def translate(self, text):
        return self.translate_batch([text])[0] if text else ""

    def translate_batch(self, texts):
        if not texts:
            return []
        api_key = self.api_config.get('api_key', '').strip()
        if not api_key or not api_key.endswith(':fx'):
            raise ValueError("DeepL API Free requires a free API key ending in :fx")
        source = self.from_lang.split('-')[0]
        if source == self.to_lang.split('-')[0]:
            return list(texts)
        results = []
        batch = []

        def send(parts):
            payload = {"text": parts, "source_lang": source, "target_lang": self.to_lang}
            try:
                response = requests.post("https://api-free.deepl.com/v2/translate",
                    headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
                    json=payload, timeout=(5, 30), allow_redirects=False)
            except requests.RequestException:
                raise RuntimeError("DeepL: network error or timeout") from None
            if response.status_code != 200:
                raise RuntimeError(f"DeepL API Free: HTTP {response.status_code}")
            try:
                values = [x["text"] for x in response.json()["translations"]]
                if len(values) != len(parts) or any(not isinstance(x, str) or not x.strip() for x in values):
                    raise ValueError()
            except (ValueError, KeyError, TypeError):
                raise RuntimeError("DeepL: incomplete or invalid response") from None
            return values

        for text in texts:
            # requests encodes non-ASCII JSON with escapes; account for this.
            if len(json.dumps([text]).encode()) > 100000:
                raise ValueError("DeepL: translation segment is too long")
            if batch and (len(batch) == 50 or len(json.dumps(batch + [text]).encode()) > 100000):
                results.extend(send(batch))
                batch = []
            batch.append(text)
        if batch:
            results.extend(send(batch))
        return results
