"""Small, dependency-light web adapters. These endpoints are unofficial."""
import json
import math
import re
import threading
import time
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit
import requests
from scripts.physton_prompt.translator.base_tanslator import BaseTranslator

_TIMEOUT = (5, 15)
_GOOGLE_LIMIT = threading.BoundedSemaphore(1)
_GOOGLE_LAST = 0.0
_GOOGLE_STATE = threading.Lock()
_GOOGLE_BLOCKED = 0.0
_GOOGLE_BLOCK_REASON = ""
_GOOGLE_SESSION = None
_GOOGLE_SESSION_CREATED = 0.0
_GOOGLE_SESSION_TTL = 1500
_GOOGLE_RPC_PARAMS = {}
_GOOGLE_HOST = "https://translate.google.com"
_GOOGLE_RPC_PATH = "/_/TranslateWebserverUi/data/batchexecute"
_YANDEX_LOCK = threading.Lock()
_YANDEX_LAST = 0.0
_YANDEX_BLOCKED = 0.0


def _check(response, provider):
    if response.status_code != 200:
        raise RuntimeError(f"{provider}: HTTP {response.status_code}. Try later or select another translator.")


def _retry_after_seconds(response, default=60):
    # Honor the service's Retry-After value, if one is provided.
    try:
        value = response.headers.get("Retry-After")
        if value is None:
            return default
        try:
            seconds = float(value)
            return max(default, seconds) if math.isfinite(seconds) else default
        except (ValueError, TypeError):
            return max(default, parsedate_to_datetime(value).timestamp() - time.time())
    except (AttributeError, ValueError, TypeError, OverflowError):
        return default


def _google_check(response, phase="translation"):
    global _GOOGLE_BLOCKED, _GOOGLE_BLOCK_REASON
    status = response.status_code
    if status in (403, 429):
        with _GOOGLE_STATE:
            _GOOGLE_BLOCKED = time.monotonic() + _retry_after_seconds(response)
            _GOOGLE_BLOCK_REASON = f"HTTP {status} ({phase})"
    if status != 200:
        raise RuntimeError(f"Google web: HTTP {status} ({phase})")


def _google_session():
    """Initialize the original Google web protocol once, reusing its cookies.

    Do not submit a consent form, follow a redirect to a different host, or
    retry using alternate endpoints after an HTTP block.
    """
    global _GOOGLE_SESSION, _GOOGLE_SESSION_CREATED, _GOOGLE_RPC_PARAMS
    if _GOOGLE_SESSION is not None:
        if time.monotonic() - _GOOGLE_SESSION_CREATED < _GOOGLE_SESSION_TTL:
            return _GOOGLE_SESSION
        # The old AIO adapter refreshed normal sessions after 25 minutes.
        # This runs only after translate() has passed the global cooldown.
        _GOOGLE_SESSION.close()
        _GOOGLE_SESSION = None
    session = requests.Session()
    try:
        # Same homepage and persistent session as the earlier AIO GoogleV2
        # implementation. Use the actual build/session metadata if published.
        url = _GOOGLE_HOST + "/"
        for _ in range(3):
            r = session.get(url, headers={"Accept": "text/html"},
                            timeout=_TIMEOUT, allow_redirects=False)
            if not 300 <= r.status_code < 400:
                break
            location = r.headers.get("Location", "")
            if not isinstance(location, str) or not location:
                raise RuntimeError("Google web: session redirect without destination")
            next_url = urljoin(url, location)
            parsed = urlsplit(next_url)
            if parsed.hostname == "consent.google.com":
                raise RuntimeError("Google web: consent is required; the extension does not submit consent automatically")
            if parsed.scheme != "https" or parsed.netloc != "translate.google.com":
                raise RuntimeError("Google web: session redirected outside translate.google.com")
            url = next_url
        else:
            raise RuntimeError("Google web: too many session redirects")
        _google_check(r, "session")
        location = getattr(r, "url", "")
        if isinstance(location, str) and urlsplit(location).hostname == "consent.google.com":
            raise RuntimeError("Google web: consent is required; the extension does not submit consent automatically")
        params = {"rpcids": "MkEWBc", "rt": "c"}
        for field, key in (("cfb2h", "bl"), ("FdrFJe", "f.sid")):
            match = re.search(r'"' + field + r'"\s*:\s*"([^"\\]{1,256})"', r.text)
            if match:
                params[key] = match.group(1)
        _GOOGLE_RPC_PARAMS = params
        _GOOGLE_SESSION = session
        _GOOGLE_SESSION_CREATED = time.monotonic()
        return session
    except Exception:
        session.close()
        raise


def _parse_google_web(raw):
    decoder = json.JSONDecoder()
    for match in re.finditer(r"(?m)^\s*(?=\[)", raw):
        try:
            records, _ = decoder.raw_decode(raw, match.end())
        except ValueError:
            continue
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, list) or len(record) < 3 or record[:2] != ["wrb.fr", "MkEWBc"]:
                continue
            try:
                payload = json.loads(record[2])
                translated = []
                for block in payload[1][0]:
                    if not isinstance(block, list):
                        continue
                    pieces = block[5] if len(block) > 5 else None
                    if isinstance(pieces, list):
                        parts = [piece[0] for piece in pieces if isinstance(piece, list) and piece and isinstance(piece[0], str)]
                        result = ""
                        for part in parts:
                            if result and part and not result[-1].isspace() and not part[0].isspace() and part[0] not in ",.;:!?)]}":
                                result += " "
                            result += part
                    else:
                        result = ""
                    if not result.strip() and block and isinstance(block[0], str):
                        result = block[0]
                    if result.strip():
                        translated.append(result)
                if translated:
                    return "\n".join(translated)
            except (TypeError, IndexError, KeyError, ValueError):
                continue
    raise ValueError("Unexpected Google web response")


def _google_web(text, source, target):
    session = _google_session()
    rpc = "MkEWBc"
    # Restore the original GoogleV2 request body ([1], not [null]).
    args = json.dumps([[text, source, target, True], [1]], ensure_ascii=False)
    batch = json.dumps([[[rpc, args, None, "generic"]]], ensure_ascii=False)
    response = session.post(
        _GOOGLE_HOST + _GOOGLE_RPC_PATH,
        params=dict(_GOOGLE_RPC_PARAMS), data={"f.req": batch},
        headers={
            "Accept": "*/*",
            "Origin": _GOOGLE_HOST,
            "Referer": _GOOGLE_HOST + "/",
        },
        timeout=_TIMEOUT, allow_redirects=False,
    )
    _google_check(response, "translation")
    return _parse_google_web(response.text)


# Mark boundaries explicitly so several tags are sent as a single translation.
# Never infer the mapping from commas (translated phrases may contain commas).
_BATCH_MARKER = re.compile(r"⟦\s*(\d{4})\s*⟧")
_GOOGLE_BATCH_UNITS = 4500
_GOOGLE_BATCH_COUNT = 32


def _marked_text(texts):
    return "\n".join(f"⟦{index:04d}⟧ {text}" for index, text in enumerate(texts)) + f"\n⟦{len(texts):04d}⟧"


def _marked_output(text, count):
    matches = list(_BATCH_MARKER.finditer(text))
    if ([int(match.group(1)) for match in matches] != list(range(count + 1))
            or text[:matches[0].start()].strip()
            or text[matches[-1].end():].strip()):
        raise RuntimeError("Google: translation batch boundaries changed; no tags were modified")
    values = [text[a.end():b.start()].strip() for a, b in zip(matches, matches[1:])]
    if any(not value for value in values):
        raise RuntimeError("Google: incomplete batch; no tags were modified")
    return values


def _utf16_units(text):
    return len(text.encode("utf-16-le")) // 2


def _google_batches(texts):
    batch = []
    for text in texts:
        # A long individual segment or a literal marker must be kept separate.
        if _BATCH_MARKER.search(text) or _utf16_units(_marked_text([text])) > _GOOGLE_BATCH_UNITS:
            if batch:
                yield batch
                batch = []
            yield [text]
            continue
        if batch and (len(batch) >= _GOOGLE_BATCH_COUNT
                      or _utf16_units(_marked_text(batch + [text])) > _GOOGLE_BATCH_UNITS):
            yield batch
            batch = []
        batch.append(text)
    if batch:
        yield batch


class GoogleWebTranslator(BaseTranslator):
    def __init__(self):
        super().__init__('google_free')

    def translate_batch(self, texts):
        results = []
        for batch in _google_batches(texts):
            if len(batch) == 1:
                results.append(self.translate(batch[0]))
            else:
                result = self.translate(_marked_text(batch))
                results.extend(_marked_output(result, len(batch)))
        return results

    def translate(self, text):
        global _GOOGLE_LAST
        if not text.strip() or self.from_lang == self.to_lang:
            return text
        if _utf16_units(text) > 5000:
            raise ValueError("Google: maximum 5000 UTF-16 units per segment")
        with _GOOGLE_LIMIT:
            with _GOOGLE_STATE:
                if time.monotonic() < _GOOGLE_BLOCKED:
                    remaining = max(1, int(_GOOGLE_BLOCKED - time.monotonic() + 0.999))
                    reason = _GOOGLE_BLOCK_REASON or "HTTP 403/429"
                    raise RuntimeError(f"Google web: {reason}, cooldown ({remaining}s). No new request sent.")
            # Requests are serialized across prompt panels and spaced apart.
            time.sleep(max(0, 0.8 - (time.monotonic() - _GOOGLE_LAST)))
            _GOOGLE_LAST = time.monotonic()
            try:
                result = _google_web(text, self.from_lang, self.to_lang)
            except requests.RequestException:
                raise RuntimeError("Google web: network error or timeout") from None
            except ValueError:
                raise RuntimeError("Google web: invalid translation response") from None
            if not result.strip():
                raise RuntimeError("Google: empty or unexpected translation")
            return result


class YandexWebTranslator(BaseTranslator):
    def __init__(self):
        super().__init__('yandex_free')

    def translate(self, text):
        global _YANDEX_LAST, _YANDEX_BLOCKED
        if not text.strip() or self.from_lang == self.to_lang:
            return text
        if len(text.encode("utf-16-le")) // 2 > 5000:
            raise ValueError("Yandex: maximum 5000 UTF-16 units per segment")
        target = self.to_lang
        with _YANDEX_LOCK:
            if time.monotonic() < _YANDEX_BLOCKED:
                raise RuntimeError("Yandex temporarily unavailable after HTTP 403/429; try later")
            time.sleep(max(0, .75 - (time.monotonic() - _YANDEX_LAST)))
            _YANDEX_LAST = time.monotonic()
            try:
                response = requests.post(
                    "https://api.browser.yandex.com/instaserp/translate",
                    data={"text": text, "brandID": "int", "statLang": target,
                          "targetLang": "auto", "locale": target, "clid": "2270494",
                          "disable": "serp", "use_llm_srv": "0"},
                    headers={"Accept": "application/json"},
                    timeout=_TIMEOUT, allow_redirects=False
                )
            except requests.RequestException:
                raise RuntimeError("Yandex: network error or timeout") from None
            if response.status_code in (403, 429):
                _YANDEX_BLOCKED = time.monotonic() + 60
            _check(response, "Yandex")
            try:
                data = response.json()
                item = data[0]
                result = item["text"]
                # Browser API detects direction automatically; don't accept a
                # result declared in a different language.
                if item.get("error") or not isinstance(result, str) or not result.strip():
                    raise ValueError()
                if item.get("to") and item["to"] != target:
                    raise ValueError()
            except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                raise RuntimeError("Yandex: invalid response or incorrect target language") from None
            return result
