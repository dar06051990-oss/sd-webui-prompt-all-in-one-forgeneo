from scripts.physton_prompt.storage import Storage
import uuid
import time
from functools import wraps
from copy import deepcopy
from scripts.physton_prompt.generation_history import _lock


def synchronized(method):
    @wraps(method)
    def wrapped(*args, **kwargs):
        with _lock:
            return method(*args, **kwargs)
    return wrapped


class History:
    histories = {
        'txt2img': [],
        'txt2img_neg': [],
        'img2img': [],
        'img2img_neg': [],
    }
    favorites = {
        'txt2img': [],
        'txt2img_neg': [],
        'img2img': [],
        'img2img_neg': [],
    }
    max = 100

    @synchronized
    def __init__(self):
        self.histories = {key: [] for key in self.histories}
        self.favorites = {key: [] for key in self.favorites}
        for type in self.histories:
            self.histories[type] = Storage.get('history.' + type)
            if self.histories[type] is None:
                self.histories[type] = []
                self.__save_histories(type)

        for type in self.favorites:
            self.favorites[type] = Storage.get('favorite.' + type)
            if self.favorites[type] is None:
                self.favorites[type] = []
                self.__save_favorites(type)

    def __save_histories(self, type):
        Storage.set('history.' + type, self.histories[type])

    def __save_favorites(self, type):
        Storage.set('favorite.' + type, self.favorites[type])

    @synchronized
    def get_histories(self, type):
        histories = self.histories[type]
        for history in histories:
            history['is_favorite'] = self.is_favorite(type, history['id'])
        return deepcopy(histories)

    @synchronized
    def is_favorite(self, type, id):
        for favorite in self.favorites[type]:
            if favorite['id'] == id:
                return True
        return False

    @synchronized
    def get_favorites(self, type):
        return deepcopy(self.favorites[type])

    @staticmethod
    def _history_limit():
        """Live Forge Settings value. 0 means unlimited; old installs default to 100."""
        try:
            from modules import shared
            limit = int(getattr(shared.opts, 'prompt_aio_history_limit', History.max))
            return max(0, limit)
        except (AttributeError, TypeError, ValueError):
            return History.max

    @synchronized
    def push_history(self, type, tags, prompt, name=''):
        limit = self._history_limit()
        # Imported history may already exceed the selected limit. Remove at
        # most one old entry per NEW item, never truncate the entire archive.
        if limit > 0 and len(self.histories[type]) >= limit:
            self.histories[type].pop(0)
        item = {
            'id': str(uuid.uuid1()),
            'time': int(time.time()),
            'name': name,
            'tags': tags,
            'prompt': prompt,
        }
        self.histories[type].append(item)
        self.__save_histories(type)
        return item

    @synchronized
    def push_favorite(self, type, tags, prompt, name=''):
        item = {
            'id': str(uuid.uuid1()),
            'time': int(time.time()),
            'name': name,
            'tags': tags,
            'prompt': prompt,
        }
        self.favorites[type].append(item)
        self.__save_favorites(type)
        return item

    @synchronized
    def save_prompt_favorite(self, type, tags, prompt):
        """Mark a favorite as explicitly saved, without a duplicate or history write."""
        favorites = self.favorites[type]
        for index, favorite in enumerate(favorites):
            if favorite.get('prompt') != prompt:
                continue
            if favorite.get('saved_prompt'):
                return False
            # History entries and favorites can share the same dictionary.
            # Copy before adding metadata to keep history untouched.
            item = deepcopy(favorite)
            item['saved_prompt'] = True
            favorites[index] = item
            try:
                self.__save_favorites(type)
            except Exception:
                favorites[index] = favorite
                raise
            return True
        item = {
            'id': str(uuid.uuid1()),
            'time': int(time.time()),
            'name': '',
            'tags': deepcopy(tags),
            'prompt': prompt,
            'saved_prompt': True,
        }
        favorites.append(item)
        try:
            self.__save_favorites(type)
        except Exception:
            favorites.pop()
            raise
        return True

    @synchronized
    def move_up_favorite(self, type, id):
        for index, favorite in enumerate(self.favorites[type]):
            if favorite['id'] == id:
                if index > 0:
                    self.favorites[type].insert(index - 1, self.favorites[type].pop(index))
                    self.__save_favorites(type)
                    return True
                return False
        return False

    @synchronized
    def move_down_favorite(self, type, id):
        for index, favorite in enumerate(self.favorites[type]):
            if favorite['id'] == id:
                if index < len(self.favorites[type]) - 1:
                    self.favorites[type].insert(index + 1, self.favorites[type].pop(index))
                    self.__save_favorites(type)
                    return True
                return False
        return False

    @synchronized
    def get_latest_history(self, type):
        if len(self.histories[type]) > 0:
            return deepcopy(self.histories[type][-1])
        return None

    @synchronized
    def set_history(self, type, id, tags, prompt, name):
        for history in self.histories[type]:
            if history['id'] == id:
                history['tags'] = tags
                history['prompt'] = prompt
                history['name'] = name
                self.__save_histories(type)
                if self.is_favorite(type, id):
                    self.set_favorite(type, id, tags, prompt, name)
                return True
        return False

    @synchronized
    def set_favorite(self, type, id, tags, prompt, name):
        for favorite in self.favorites[type]:
            if favorite['id'] == id:
                favorite['tags'] = tags
                favorite['prompt'] = prompt
                favorite['name'] = name
                self.__save_favorites(type)
                return True
        return False

    @synchronized
    def set_history_name(self, type, id, name):
        for history in self.histories[type]:
            if history['id'] == id:
                history['name'] = name
                self.__save_histories(type)
                for favorite in self.favorites[type]:
                    if favorite['id'] == id:
                        favorite['name'] = name
                        self.__save_favorites(type)
                return True
        return False

    @synchronized
    def set_favorite_name(self, type, id, name):
        for favorite in self.favorites[type]:
            if favorite['id'] == id:
                favorite['name'] = name
                self.__save_favorites(type)
                for history in self.histories[type]:
                    if history['id'] == id:
                        history['name'] = name
                        self.__save_histories(type)
                return True
        return False

    @synchronized
    def dofavorite(self, type, id):
        if self.is_favorite(type, id):
            return False
        for history in self.histories[type]:
            if history['id'] == id:
                self.favorites[type].append(history)
                self.__save_favorites(type)
                return True
        return False

    @synchronized
    def unfavorite(self, type, id):
        if not self.is_favorite(type, id):
            return False
        for favorite in self.favorites[type]:
            if favorite['id'] == id:
                self.favorites[type].remove(favorite)
                self.__save_favorites(type)
                return True
        return False

    @synchronized
    def remove_history(self, type, id):
        for history in self.histories[type]:
            if history['id'] == id:
                self.histories[type].remove(history)
                self.__save_histories(type)
                return True
        return False

    @synchronized
    def remove_histories(self, type):
        self.histories[type] = []
        self.__save_histories(type)
        return True
