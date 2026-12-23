import ast
import copy
import importlib
import sys
import types
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Storage:
    saved = {}
    writes = []

    @classmethod
    def get(cls, key):
        return copy.deepcopy(cls.saved.get(key))

    @classmethod
    def set(cls, key, value):
        cls.saved[key] = copy.deepcopy(value)
        cls.writes.append(key)


storage = types.ModuleType("scripts.physton_prompt.storage")
storage.Storage = Storage
sys.modules[storage.__name__] = storage
modules = types.ModuleType("modules")
modules.scripts = types.SimpleNamespace(Script=object, AlwaysVisible=object())
modules.shared = types.SimpleNamespace(opts=types.SimpleNamespace(prompt_aio_history_limit=100))
sys.modules["modules"] = modules
processing = types.ModuleType("modules.processing")
processing.StableDiffusionProcessingImg2Img = type("Img2Img", (), {})
sys.modules[processing.__name__] = processing

from scripts.physton_prompt.history import History
from scripts.physton_prompt import generation_history as gh
from scripts.prompt_aio_generation_history import Script


class TestHistory(unittest.TestCase):
    def setUp(self):
        Storage.saved.clear()
        Storage.writes.clear()
        self.h = History()
        gh.bind_history(self.h)
        Storage.writes.clear()

    def test_edit_no_disk_and_translation_kept(self):
        for i in range(50):
            gh.stage("txt2img", [], f"landscape {i}")
        self.assertEqual(Storage.writes, [])
        tags = [{"value": "landscape", "localValue": "пейзаж"}]
        gh.stage("txt2img", tags, "landscape")
        self.assertEqual(gh.record_generation("txt2img", "landscape", ""), 1)
        self.assertEqual(Storage.writes, ["history.txt2img"])
        self.assertEqual(self.h.get_latest_history("txt2img")["tags"], tags)
        self.assertEqual(gh.record_generation("txt2img", "landscape", ""), 0)
        self.assertEqual(len(Storage.writes), 1)

    def test_favorite_and_history_unchanged_on_edit(self):
        gh.record_generation("txt2img", "clouds", "")
        item = self.h.get_latest_history("txt2img")
        self.h.dofavorite("txt2img", item["id"])
        Storage.writes.clear()
        gh.stage("txt2img", [{"value": "clouds", "localValue": "облака"}], "clouds")
        self.assertEqual(Storage.writes, [])
        self.assertEqual(self.h.get_latest_history("txt2img"), item)
        self.assertEqual(self.h.get_favorites("txt2img"), [item])
        self.h.remove_histories("txt2img")
        self.assertEqual(self.h.get_favorites("txt2img"), [item])

    def test_hook_modes_and_batch(self):
        hook = Script()
        p = types.SimpleNamespace(prompt=["lake", "lake", "forest"], negative_prompt="blur")
        hook.process(p)
        self.assertEqual([x["prompt"] for x in self.h.get_histories("txt2img")], ["lake", "forest"])
        self.assertEqual(self.h.get_latest_history("txt2img_neg")["prompt"], "blur")
        p = processing.StableDiffusionProcessingImg2Img()
        p.prompt, p.negative_prompt = '{"summary":{"caption":"lake"}}', "noise"
        hook.process(p)
        self.assertEqual(self.h.get_latest_history("img2img")["prompt"], p.prompt)
        self.assertEqual(self.h.get_latest_history("img2img")["tags"][0]["value"], p.prompt)
        self.assertEqual(self.h.get_latest_history("img2img_neg")["prompt"], "noise")

    def test_concurrent_duplicate(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: gh.record_generation("txt2img", "mountain", ""), range(40)))
        self.assertEqual(Storage.writes, ["history.txt2img"])

    def test_manual_save_favorites_only_and_dedup(self):
        tags = [{"value": "lake", "localValue": "озеро"}]
        gh.stage("img2img", tags, "lake")
        self.assertEqual(gh.save_manual("img2img", "lake", "blur"), 2)
        favorite = self.h.get_favorites("img2img")[0]
        self.assertEqual(favorite["tags"], tags)
        self.assertTrue(favorite["saved_prompt"])
        self.assertEqual(Storage.writes, ["favorite.img2img", "favorite.img2img_neg"])
        self.assertEqual(self.h.get_histories("img2img"), [])
        self.assertEqual(gh.save_manual("img2img", "lake", "blur"), 0)
        self.assertEqual(gh.record_generation("img2img", "lake", "blur"), 2)
        self.assertEqual(gh.save_manual("txt2img", "", "noise"), 1)
        self.assertEqual(self.h.get_histories("txt2img"), [])
        with self.assertRaises(ValueError):
            gh.save_manual("invalid", "lake", "blur")
        with self.assertRaises(ValueError):
            gh.save_manual("txt2img", None, "blur")
        # Reload from storage, then delete or rename via usual favorite methods.
        self.h = History()
        self.assertTrue(self.h.get_favorites("img2img")[0]["saved_prompt"])
        self.assertTrue(self.h.set_favorite_name("img2img", favorite["id"], "Lake"))
        self.assertTrue(self.h.unfavorite("img2img", favorite["id"]))
        self.assertFalse(self.h.get_favorites("img2img"))

    def test_existing_favorite_marked_without_history_update(self):
        gh.record_generation("txt2img", "forest", "")
        item = self.h.get_latest_history("txt2img")
        self.h.dofavorite("txt2img", item["id"])
        Storage.writes.clear()
        self.assertEqual(gh.save_manual("txt2img", "forest", ""), 1)
        self.assertEqual(Storage.writes, ["favorite.txt2img"])
        self.assertEqual(len(self.h.get_favorites("txt2img")), 1)
        self.assertTrue(self.h.get_favorites("txt2img")[0]["saved_prompt"])
        self.assertEqual(self.h.get_latest_history("txt2img"), item)
        self.assertEqual(gh.save_manual("txt2img", "forest", ""), 0)

    def test_routes_stage_and_manual_favorite_still_persists(self):
        tree = ast.parse((ROOT / "scripts/on_app_started.py").read_text())
        funcs = {node.name: ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef)}
        self.assertIn("generation_history.stage", funcs["_push_history"])
        self.assertIn("generation_history.stage", funcs["_set_history"])
        self.assertIn("hi.push_favorite", funcs["_push_favorite"])
        self.assertIn("hi.get_histories", funcs["_get_histories"])
        self.assertIn("generation_history.save_manual", funcs["_save_prompt_favorite"])
        self.assertNotIn("_gen_openai", funcs)


if __name__ == "__main__":
    unittest.main()
