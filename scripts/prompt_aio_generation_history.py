"""Forge/A1111 always-on generation hook (no UI controls)."""
from modules import scripts
from modules.processing import StableDiffusionProcessingImg2Img
from scripts.physton_prompt.generation_history import record_generation


class Script(scripts.Script):
    def title(self):
        return "Prompt All-in-One generation history"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def ui(self, is_img2img):
        return []

    def process(self, p, *args):
        try:
            kind = "img2img" if isinstance(p, StableDiffusionProcessingImg2Img) else "txt2img"
            record_generation(kind, getattr(p, "prompt", None), getattr(p, "negative_prompt", None))
        except Exception as exc:
            # History failure must never interrupt image generation.
            print(f"[Prompt All-in-One] Failed to save generation history: {type(exc).__name__}")
