# -*- coding: UTF-8 -*-
"""Extra Networks bridge for legacy and JSON Forge Neo preset APIs."""

from modules import shared, ui_extra_networks
import copy
import inspect
import json
import logging
import os
from collections.abc import Mapping

logger = logging.getLogger(__name__)

filters = [
    'search_term',
    'local_preview',
    'metadata',
]


def _metadata_dict(value):
    """Forge can provide a dict; older integrations can provide JSON text."""
    if isinstance(value, Mapping):
        return value
    if isinstance(value, (str, bytes, bytearray)):
        try:
            decoded = json.loads(value)
            if isinstance(decoded, Mapping):
                return decoded
        except (ValueError, TypeError, UnicodeError):
            pass
    return {}


def _json_lora_architectures():
    """Only adapt the known JSON API. Leave native legacy filtering alone."""
    if not getattr(shared.opts, 'lora_preset_filter', False):
        return None
    try:
        from modules_forge import presets, main_entry
        if not (callable(getattr(presets, 'register_arch', None)) and
                callable(getattr(presets, 'load_presets', None))):
            return None
        name = getattr(shared.opts, 'forge_preset', None)
        all_presets = getattr(main_entry, 'ALL_PRESETS', None)
        if not isinstance(all_presets, Mapping):
            return None
        arch = getattr(all_presets.get(name), 'arch', None)
        if not isinstance(arch, str) or not arch:
            return None
        return {arch, 'anima'} if arch == 'comfy_anima' else {arch}
    except (ImportError, AttributeError, TypeError):
        return None


def _lora_items(page, architectures):
    """Use the native item factory without its name-based filter, when safe.

    This is only for the Prompt AIO response. No Forge settings or globals
    are changed. Fall back to the host's normal list on unknown contracts.
    """
    if architectures is None or str(getattr(page, 'name', '')).lower() != 'lora':
        yield from page.list_items()
        return
    create = getattr(page, 'create_item', None)
    registry = None
    try:
        params = inspect.signature(create).parameters
        if 'enable_filter' in params:
            factory = getattr(create, '__func__', create)
            registry = getattr(getattr(factory, '__globals__', {}).get('networks'), 'available_networks', None)
    except (TypeError, ValueError, AttributeError):
        pass
    if not isinstance(registry, Mapping):
        yield from page.list_items()
        return
    for index, name in enumerate(list(registry)):
        try:
            item = create(name, index, enable_filter=False)
        except Exception as exc:
            logger.debug('Prompt AIO: skipped LoRA %r: %s', name, exc)
            continue
        if not isinstance(item, Mapping):
            continue
        # Neo only sets sd_version for known versions. Unknowns stay visible.
        version = item.get('sd_version') or 'Unknown'
        if version == 'Unknown' or version in architectures:
            yield item


def get_extra_networks():
    result = []
    architectures = _json_lora_architectures()
    for extra_page in getattr(ui_extra_networks, 'extra_pages', ()):
        try:
            result_item = {
                'name': extra_page.name,
                'title': extra_page.title,
                'items': []
            }
            for oriItem in _lora_items(extra_page, architectures):
                if not isinstance(oriItem, Mapping):
                    continue
                item = copy.deepcopy(dict(oriItem))
                metadata = _metadata_dict(item.get('metadata'))
                item['output_name'] = metadata.get('ss_output_name')

                # CivitAI info and all original item fields remain unchanged.
                item['civitai_info'] = {}
                try:
                    if 'filename' in item and item['filename']:
                        item['basename'] = os.path.basename(item['filename'])
                        item['dirname'] = os.path.dirname(item['filename'])
                        base, ext = os.path.splitext(item['filename'])
                        info_file = base + '.civitai.info'
                        if not os.path.isfile(info_file):
                            info_file = item['filename'] + '.civitai.info'
                        if os.path.isfile(info_file):
                            with open(info_file, 'r', encoding='utf-8-sig') as f:
                                info = json.load(f)
                                images = info.get('images', [])
                                info = {
                                    'modelId': info.get('modelId', ''),
                                    'name': info.get('name', ''),
                                    'description': info.get('description', ''),
                                    'baseModel': info.get('baseModel', ''),
                                    'model': info.get('model', {}),
                                    'trainedWords': info.get('trainedWords', []),
                                    'images': [],
                                }
                                if images and len(images) > 0:
                                    for image in images:
                                        info['images'].append(image['url'])
                                item['civitai_info'] = info
                except Exception:
                    pass
                newItem = {key: value for key, value in item.items() if key not in filters}
                result_item['items'].append(newItem)
            result.append(result_item)
        except Exception as exc:
            print(f'[sd-webui-prompt-all-in-one] get_extra_networks error: {exc}')
    return result
