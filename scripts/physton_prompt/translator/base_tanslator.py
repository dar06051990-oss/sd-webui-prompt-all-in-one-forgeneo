from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor

from scripts.physton_prompt.get_lang import get_lang
from scripts.physton_prompt.get_translate_apis import get_translate_apis


class BaseTranslator(ABC):
    def __init__(self, api):
        self.api = api
        self.api_config = {}
        self.from_lang = None
        self.to_lang = None
        self.api_item = next((item for group in get_translate_apis()['apis']
                              for item in group['children'] if item['key'] == api), None)
        if not self.api_item:
            raise ValueError(get_lang('translate_api_not_support'))

    def set_from_lang(self, from_lang):
        self.from_lang = self.api_item['support'].get(from_lang)
        if not self.from_lang:
            raise ValueError(get_lang('translate_language_not_support'))
        return self

    def set_to_lang(self, to_lang):
        self.to_lang = self.api_item['support'].get(to_lang)
        if not self.to_lang:
            raise ValueError(get_lang('translate_language_not_support'))
        return self

    def set_api_config(self, api_config):
        self.api_config = api_config
        return self

    def get_concurrent(self):
        return min(3, max(1, int(self.api_item.get('concurrent', 1))))

    @abstractmethod
    def translate(self, text):
        pass

    def translate_batch(self, texts):
        workers = self.get_concurrent()
        if workers == 1:
            return [self.translate(text) for text in texts]
        with ThreadPoolExecutor(max_workers=workers) as executor:
            return list(executor.map(self.translate, texts))
