"""Keep editor drafts in memory; Generation saves history; manual saves go to favorites."""
from collections import OrderedDict
from copy import deepcopy
from threading import RLock

_KEYS = ("txt2img", "txt2img_neg", "img2img", "img2img_neg")
_lock = RLock()
_history = None
_drafts = {key: OrderedDict() for key in _KEYS}
_MAX_DRAFTS = 8


def bind_history(history):
    global _history
    with _lock:
        _history = history
        for drafts in _drafts.values():
            drafts.clear()


def stage(type, tags, prompt):
    """Compatibility endpoint for the existing compiled Vue frontend."""
    if type not in _drafts or not isinstance(prompt, str) or not isinstance(tags, list):
        return False
    with _lock:
        drafts = _drafts[type]
        drafts[prompt] = deepcopy(tags)
        drafts.move_to_end(prompt)
        while len(drafts) > _MAX_DRAFTS:
            drafts.popitem(last=False)
    return True


def _fallback_tags(prompt):
    # Keep exact raw text, including JSON, weights and nested punctuation.
    return [{"value": prompt, "localValue": "", "disabled": False, "type": "text"}]


def _prompts(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, (tuple, list)):
        return [item for item in value if isinstance(item, str)]
    return []


def record_generation(type, positive, negative):
    if type not in ("txt2img", "img2img"):
        return 0
    count = 0
    with _lock:
        if _history is None:
            return 0
        # A batch can contain different prompts, but repeated strings need
        # only one record. Positive/negative histories remain independent.
        for key, value in ((type, positive), (type + "_neg", negative)):
            for prompt in dict.fromkeys(_prompts(value)):
                if not prompt.strip():
                    continue
                latest = _history.get_latest_history(key)
                if latest and latest.get("prompt") == prompt:
                    continue
                tags = _drafts[key].get(prompt)
                if not tags:
                    tags = _fallback_tags(prompt)
                _history.push_history(key, deepcopy(tags), prompt)
                count += 1
    return count


def save_manual(type, positive, negative):
    """Save both current prompt fields as explicitly saved favorites."""
    if type not in ("txt2img", "img2img"):
        raise ValueError("Invalid history group")
    if not isinstance(positive, str) or not isinstance(negative, str):
        raise ValueError("Invalid prompt fields")
    with _lock:
        if _history is None:
            raise RuntimeError("History is not ready")
        count = 0
        for key, prompt in ((type, positive), (type + "_neg", negative)):
            if not prompt.strip():
                continue
            tags = _drafts[key].get(prompt) or _fallback_tags(prompt)
            count += int(_history.save_prompt_favorite(key, tags, prompt))
        return count
