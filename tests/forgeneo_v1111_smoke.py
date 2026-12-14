"""Smoke tests on the integrated v1.1.11 sources, without Forge or GPU."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
NS = types.SimpleNamespace

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

portable = load("portable", "scripts/physton_prompt/portable.py")

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        portable.ROOT = self.root / "current" / "storage"
        portable.ROOT.mkdir(parents=True)
        self.source = self.root / "Backup 23"
        self.source.mkdir()

    def write(self, folder, name, value):
        (folder / name).write_text(json.dumps(value), encoding="utf-8")

    def test_import_arbitrary_folder(self):
        self.write(self.source, "history.txt2img.json", [{"id": "a"}])
        portable.import_folder(self.source)
        self.assertEqual(json.loads((portable.ROOT / "history.txt2img.json").read_text()), [{"id": "a"}])

    def test_import_old_extension_root(self):
        sub = self.source / "storage"
        sub.mkdir()
        self.write(sub, "settings.json", {"test": 1})
        self.assertIn("settings.json", portable._read_folder(self.source))

    def test_merge_keeps_settings(self):
        self.write(portable.ROOT, "settings.json", {"current": True})
        self.write(portable.ROOT, "history.txt2img.json", [{"id": "a"}])
        self.write(self.source, "settings.json", {"current": False})
        self.write(self.source, "history.txt2img.json", [{"id": "a"}, {"id": "b"}])
        portable.import_folder(self.source, merge=True)
        self.assertEqual(json.loads((portable.ROOT / "settings.json").read_text()), {"current": True})
        self.assertEqual(len(json.loads((portable.ROOT / "history.txt2img.json").read_text())), 2)
        self.assertFalse((portable.ROOT / "backups").exists())

    def test_local_import_and_backup_ignore_zip_caps(self):
        self.write(portable.ROOT, "settings.json", {"big": "x"*4096})
        self.write(self.source, "settings.json", {"big": "y"*4096})
        with patch.object(portable, "MAX_FILE_BYTES", 8), patch.object(portable, "MAX_TOTAL_BYTES", 8):
            portable.import_folder(self.source)
            self.assertFalse((portable.ROOT / "backups").exists())
            archive, _ = portable.create_backup()
            self.assertTrue(Path(archive).is_file())
            with self.assertRaises(ValueError):
                portable._read_archive(Path(archive).read_bytes())

    def test_current_folder_rejected(self):
        with self.assertRaises(ValueError):
            portable._read_folder(portable.ROOT)

    def test_settings_numeric_radio(self):
        class Option:
            def __init__(self, default, label, component, args=None, **kw):
                self.default, self.component, self.args = default, component, args
            def info(self, note): return self
        values = {}
        opts = NS(data={"prompt_aio_history_limit": "0"}, add_option=lambda k,v: values.update({k:v}))
        gr = NS(Radio=object())
        mod = NS(shared=NS(opts=opts, OptionInfo=Option), script_callbacks=NS(on_ui_settings=lambda fn: None))
        with patch.dict(sys.modules, {"gradio": gr, "modules": mod, "scripts.physton_prompt": NS(portable=portable)}):
            ui = load("test_ui", "scripts/storage_import_ui.py")
            ui.register_settings()
        self.assertEqual(opts.data["prompt_aio_history_limit"], 0)
        self.assertIs(values["prompt_aio_history_limit"].component, gr.Radio)
        self.assertEqual(values["prompt_aio_history_limit"].args["choices"], (100,200,500,1000,5000,0))

    def test_lora_metadata_and_preset_detection(self):
        shared = NS(opts=NS(forge_preset="My ANIMA", lora_preset_filter=True))
        forge = NS(presets=NS(register_arch=lambda: None, load_presets=lambda: None),
                   main_entry=NS(ALL_PRESETS={"My ANIMA":NS(arch="anima")}))
        with patch.dict(sys.modules, {"modules": NS(shared=shared, ui_extra_networks=NS(extra_pages=[])), "modules_forge": forge}):
            extra = load("test_extra", "scripts/physton_prompt/get_extra_networks.py")
            self.assertEqual(extra._json_lora_architectures(), {"anima"})
            self.assertEqual(extra._metadata_dict('{"ss_output_name":"alias"}'), {"ss_output_name":"alias"})
            self.assertEqual(extra._metadata_dict({"ss_output_name":"alias"}), {"ss_output_name":"alias"})
            forge.presets = NS()
            self.assertIsNone(extra._json_lora_architectures())

if __name__ == "__main__":
    unittest.main(verbosity=2)
