"""Test registration against a small replica of Forge's OptionInfo/Options contract."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/prompt_aio_native_settings.py"

class Info:
    def __init__(self, default, label="", **kwargs):
        self.default = default
        self.label = label
        self.__dict__.update(kwargs)
        self.do_not_save = False

class HTML(Info):
    def __init__(self, default):
        super().__init__(default)
        self.do_not_save = True

class Options:
    def __init__(self):
        self.data = {"prompt_aio_showExtraNetworksTab": True, "other": 5}
        self.data_labels = {}
    def add_option(self, key, info):
        self.data_labels[key] = info
        if not info.do_not_save:
            self.data.setdefault(key, info.default)
    def __getattr__(self, key):
        return self.data[key]
    def apply(self, key, value):
        self.data[key] = value
        self.data_labels[key].onchange()

class NativeSettingsTests(unittest.TestCase):
    def setup_module(self, data):
        store_data = dict(data)
        store = types.SimpleNamespace(get=store_data.get, set=store_data.__setitem__)
        opts = Options()
        callbacks = []
        modules = types.ModuleType("modules")
        modules.script_callbacks = types.SimpleNamespace(on_ui_settings=callbacks.append)
        modules.shared = types.SimpleNamespace(opts=opts)
        options = types.SimpleNamespace(OptionInfo=Info, OptionHTML=HTML)
        storage = types.SimpleNamespace(Storage=store)
        spec = importlib.util.spec_from_file_location("test_native_settings_module", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"modules": modules, "modules.options": options,
                                      "scripts.physton_prompt.storage": storage}):
            spec.loader.exec_module(mod)
            self.assertEqual(len(callbacks), 1)
            callbacks[0]()
        return opts, store_data, mod

    def test_existing_false_preserved_and_no_import_writes(self):
        old = {"languageCode": "ru_RU", "showExtraNetworksTab": False,
               "enableTooltip": False, "autoRemoveSpace": False,
               "translate_api.deepl": {"api_key": "do-not-export"},
               "favorite.txt2img": [{"id": "keep"}]}
        opts, store, mod = self.setup_module(old)
        self.assertEqual(store, old)
        self.assertFalse(opts.data["prompt_aio_showExtraNetworksTab"])
        self.assertFalse(opts.data["prompt_aio_enableTooltip"])
        self.assertFalse(opts.data["prompt_aio_autoRemoveSpace"])
        self.assertTrue(opts.data_labels["prompt_aio_showExtraNetworksTab"].default)
        self.assertEqual(opts.data_labels["prompt_aio_showExtraNetworksTab"].section,
                         ("prompt_aio_settings", "Prompt All-in-One"))
        self.assertIn("Показывать раздел", opts.data_labels["prompt_aio_showExtraNetworksTab"].label)
        self.assertEqual(opts.data["other"], 5)
        self.assertNotIn("do-not-export", str(opts.data))

    def test_apply_and_restart(self):
        opts, store, mod = self.setup_module({"languageCode": "ru_RU"})
        opts.apply("prompt_aio_showExtraNetworksTab", False)
        opts.apply("prompt_aio_autoRemoveLastComma", True)
        self.assertFalse(store["showExtraNetworksTab"])
        self.assertTrue(store["autoRemoveLastComma"])
        next_opts, _, _ = self.setup_module(store)
        self.assertFalse(next_opts.data["prompt_aio_showExtraNetworksTab"])
        self.assertTrue(next_opts.data["prompt_aio_autoRemoveLastComma"])

    def test_legacy_global_auto_translation_is_no_longer_registered(self):
        for lang in ("ru_RU", "de_DE"):
            old = {"languageCode": lang, "autoTranslate": True,
                   "autoTranslateToEnglish": True, "autoTranslateToLocal": True}
            opts, store, mod = self.setup_module(old)
            self.assertEqual(store, old)
            self.assertFalse(any(key.startswith("prompt_aio_autoTranslate") for key in opts.data_labels))

    def test_existing_settings_section_is_reused(self):
        opts, store, mod = self.setup_module({"languageCode": "ru_RU"})
        existing = Info(100, "History limit", section=("prompt_aio_settings", "Prompt All-in-One"), category_id="ui")
        opts.add_option("prompt_aio_history_limit", existing)
        opts.add_option("prompt_aio_portable_data_tools", Info("", "Transfer data", section=existing.section, category_id="ui"))
        self.assertEqual({info.section for info in opts.data_labels.values()}, {existing.section})
        self.assertEqual({info.category_id for info in opts.data_labels.values()}, {"ui"})
        self.assertEqual(opts.data["prompt_aio_history_limit"], 100)

    def test_html_is_nonpersistent_and_editors_reachable(self):
        opts, store, mod = self.setup_module({"languageCode": "ru_RU"})
        html = " ".join(info.default for info in opts.data_labels.values() if info.do_not_save)
        for action in ("language", "translator", "switchTheme", "blacklist", "hotkey", "about"):
            self.assertIn(f'data-prompt-aio-action="{action}"', html)
        self.assertIn('id="prompt-aio-native-startup"', html)
        self.assertNotIn('data-prompt-aio-action="theme"', html)
        self.assertTrue(all(info.section == mod.SECTION for info in opts.data_labels.values()))
        self.assertFalse(any("_heading_" in key or "_actions_" in key for key in opts.data))

if __name__ == "__main__":
    unittest.main()
