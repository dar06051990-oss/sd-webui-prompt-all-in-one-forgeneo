import re
import html
import threading
import time
import requests
from scripts.physton_prompt.translator.base_tanslator import BaseTranslator

_LOCK = threading.Lock()
_LAST = 0.0
_BLOCKED = 0.0


def _parts(text):
    # The documented MyMemory limit is 500 bytes, not 500 characters.
    while len(text.encode("utf-8")) > 500:
        pos = 0
        size = 0
        for char in text:
            n = len(char.encode("utf-8"))
            if size + n > 500:
                break
            pos += 1
            size += n
        boundary = max((m.end() for m in re.finditer(r"\s+", text[:pos])), default=0)
        if boundary > pos // 2:
            pos = boundary
        yield text[:pos]
        text = text[pos:]
    if text:
        yield text


class MyMemoryTranslator(BaseTranslator):
    def __init__(self):
        super().__init__('myMemory_free')

    def translate(self, text):
        if not text.strip() or self.from_lang == self.to_lang:
            return text
        return "".join(self._request(part) for part in _parts(text))

    def _request(self, text):
        global _LAST, _BLOCKED
        body = text.strip()
        if not body:
            return text
        before = text[:len(text) - len(text.lstrip())]
        after = text[len(text.rstrip()):]
        with _LOCK:
            if time.monotonic() < _BLOCKED:
                raise RuntimeError("MyMemory rate limit: try later")
            time.sleep(max(0, .5 - (time.monotonic() - _LAST)))
            _LAST = time.monotonic()
            try:
                response = requests.get("https://api.mymemory.translated.net/get",
                    params={"q": body, "langpair": f"{self.from_lang}|{self.to_lang}"},
                    timeout=(5, 15), allow_redirects=False)
            except requests.RequestException:
                raise RuntimeError("MyMemory: network error or timeout") from None
            if response.status_code in (403, 429):
                _BLOCKED = time.monotonic() + 60
            if response.status_code != 200:
                raise RuntimeError(f"MyMemory: HTTP {response.status_code}")
            try:
                data = response.json()
                if int(data.get("responseStatus", 0)) != 200 or data.get("quotaFinished"):
                    raise RuntimeError("MyMemory: request failed or free daily quota exhausted")
                result = data["responseData"]["translatedText"]
                if not isinstance(result, str) or not result.strip() or "MYMEMORY WARNING" in result.upper():
                    raise ValueError()
            except (KeyError, TypeError, ValueError):
                raise RuntimeError("MyMemory: invalid response") from None
            return before + html.unescape(result).strip() + after
