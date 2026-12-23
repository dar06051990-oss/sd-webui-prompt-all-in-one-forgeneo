"""Translation dispatch preserving the existing ForgeNeo API contract."""
import json
import re
import hashlib
from collections import OrderedDict
from threading import RLock

from scripts.physton_prompt.get_lang import get_lang
from scripts.physton_prompt.get_translate_apis import get_translate_apis, unprotected_translate_api_config
from scripts.physton_prompt.translator.web_translators import GoogleWebTranslator, YandexWebTranslator
from scripts.physton_prompt.translator.mymemory_translator import MyMemoryTranslator
from scripts.physton_prompt.translator.deepl_translator import DeeplTranslator
from scripts.physton_prompt.translator.mbart50_translator import MBart50Translator

_PROVIDERS = {
    'google_free': GoogleWebTranslator,
    'yandex_free': YandexWebTranslator,
    'myMemory_free': MyMemoryTranslator,
    'deepl': DeeplTranslator,
    'mbart50': MBart50Translator,
}
_CACHE_LIMIT = 8192
caches = OrderedDict()
_CACHE_LOCK = RLock()
_MODEL_LOCK = RLock()

# Network commands, wildcards, braces, escape sequences and CFG/attention
# syntax stay local. The existing frontend still handles tag weights and
# blacklisted trigger names; ordinary prose is intentionally not split at commas.
_WEIGHT = re.compile(r':\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?=[)\]])')
_PROTECTED = r'<[^<>\r\n]+>|__[^_\r\n]+(?:_[^_\r\n]+)*__|\{[^{}\r\n]*\}|\\.|:\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?=[)\]])|\b(?:BREAK|AND)\b'


def _segments(text):
    pattern = re.compile(_PROTECTED + r'|[()\[\]]' + (r'|[:|]' if _WEIGHT.search(text) else ''))
    matches = list(pattern.finditer(text))
    parts = []

    def plain(s):
        if not s:
            return
        # Preserve whitespace and separators at syntax boundaries.
        trim = ' \t\r\n,;' if matches else ' \t\r\n'
        left, right = len(s) - len(s.lstrip(trim)), len(s.rstrip(trim))
        if right <= left or not any(c.isalpha() for c in s[left:right]):
            parts.append((False, s))
            return
        parts.extend(((False, s[:left]), (True, s[left:right]), (False, s[right:])))

    pos = 0
    for match in matches:
        plain(text[pos:match.start()])
        parts.append((False, match.group()))
        pos = match.end()
    plain(text[pos:])
    return parts


def _cache_key(api, source, target, config, text):
    return hashlib.sha256(json.dumps([api, source, target, config, text],
                                      ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def translate(text, from_lang, to_lang, api, api_config=None):
    original = text

    def result(success, message, translated_text):
        return {"success": success, "message": message, "text": original,
                "translated_text": translated_text, "from_lang": from_lang,
                "to_lang": to_lang, "api": api}

    try:
        if not isinstance(api, str) or api not in _PROVIDERS:
            return result(False, get_lang('translate_api_not_found'), '')
        config = unprotected_translate_api_config('translate_api.' + api, api_config or {})
        if not isinstance(config, dict):
            raise ValueError("Invalid translation configuration")
        translator = _PROVIDERS[api]()
        translator.set_from_lang(from_lang).set_to_lang(to_lang).set_api_config(config)
        is_list = isinstance(text, list)
        values = text if is_list else [text]
        if not values or any(not isinstance(value, str) for value in values) or (not is_list and not text.strip()):
            return result(False, get_lang('translate_text_is_empty'), '')
        if translator.from_lang == translator.to_lang:
            return result(True, '', original)

        plans = [_segments(value) for value in values]
        translated = {}
        pending = []
        seen = set()
        for parts in plans:
            for needs_translation, segment in parts:
                if not needs_translation or segment in seen:
                    continue
                seen.add(segment)
                key = _cache_key(api, from_lang, to_lang, config, segment)
                with _CACHE_LOCK:
                    if key in caches:
                        translated[segment] = caches[key]
                        caches.move_to_end(key)
                        continue
                pending.append(segment)

        if pending:
            if api == 'mbart50':
                # Tokenizer source-language state is mutable.
                with _MODEL_LOCK:
                    outputs = translator.translate_batch(pending)
            else:
                outputs = translator.translate_batch(pending)
            # Never cache partial, empty or non-string translations.
            if (not isinstance(outputs, (list, tuple)) or len(outputs) != len(pending)
                    or any(not isinstance(item, str) or not item.strip() for item in outputs)):
                raise RuntimeError("Incomplete or empty translation response")
            for segment, output in zip(pending, outputs):
                output = output.strip()
                translated[segment] = output
                key = _cache_key(api, from_lang, to_lang, config, segment)
                with _CACHE_LOCK:
                    caches[key] = output
                    caches.move_to_end(key)
                    while len(caches) > _CACHE_LIMIT:
                        caches.popitem(last=False)

        output = [''.join(translated[s] if needed else s for needed, s in parts) for parts in plans]
        return result(True, '', output if is_list else output[0])
    except Exception as exc:
        # Don't print URLs containing prompt text or authorization credentials.
        print(f"[sd-webui-prompt-all-in-one] Translation failed ({type(exc).__name__})")
        return result(False, str(exc), '')
