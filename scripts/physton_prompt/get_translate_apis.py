import os
import json
from scripts.physton_prompt.storage import Storage

translate_apis = {}

# Removed providers' saved secrets remain private and are never deleted.
_LEGACY_SECRETS = {
    'api_key', 'api_key_id', 'api_key_secret', 'app_id', 'app_secret',
    'access_key_id', 'access_key_secret', 'secret_id', 'secret_key',
    'api_secret', 'token'
}


def get_translate_apis(reload=False):
    global translate_apis
    if reload or not translate_apis:
        path = os.path.normpath(os.path.join(os.path.dirname(__file__), '../../translate_apis.json'))
        with open(path, encoding='utf8') as f:
            translate_apis = json.load(f)
    return translate_apis


def normalize_translate_api(value):
    if value is None:
        return None
    catalog = get_translate_apis()
    valid = {item['key'] for group in catalog['apis'] for item in group['children']
             if not item.get('hidden')}
    if isinstance(value, str) and value in valid:
        return value
    if value == 'myMemory':
        return 'myMemory_free'
    # Existing selections from deleted services use the new default.
    return catalog['default']


def _secret_keys(data_key):
    if data_key == 'chatgpt_key':
        api = 'openai'
    elif data_key.startswith('translate_api.'):
        api = data_key[len('translate_api.'):]
    else:
        return set()
    for group in get_translate_apis()['apis']:
        for item in group['children']:
            if item['key'] == api:
                # Also mask obsolete credentials in moved/renamed services.
                return _LEGACY_SECRETS | {c['key'] for c in item.get('config', []) if c.get('privacy')}
    return _LEGACY_SECRETS


def privacy_translate_api_config(data_key, data):
    if data_key == 'translateApi':
        return normalize_translate_api(data)
    if not isinstance(data, dict):
        return data
    result = dict(data)
    for key in _secret_keys(data_key):
        value = result.get(key)
        if isinstance(value, str) and value:
            result[key] = value[:6] + '*' * (len(value) - 6) if len(value) > 6 else '*' * len(value)
    return result


def unprotected_translate_api_config(data_key, data):
    if data_key == 'translateApi':
        return normalize_translate_api(data)
    if not isinstance(data, dict):
        return data
    result = dict(data)
    keys = _secret_keys(data_key)
    if not any(isinstance(result.get(k), str) and '*' in result[k] for k in keys):
        return result
    stored = Storage.get(data_key)
    if not isinstance(stored, dict):
        return result
    for key in keys:
        value, previous = result.get(key), stored.get(key)
        if isinstance(value, str) and isinstance(previous, str) and '*' in value:
            expected = previous[:6] + '*' * (len(previous) - 6) if len(previous) > 6 else '*' * len(previous)
            if value == expected:
                result[key] = previous
    return result
