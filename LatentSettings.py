# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node

# === Latent-only node (Flux / SDXL) =========================================
import re
import torch
from ._resolutions import RESOLUTIONS
import comfy.model_management

try:
    from nodes import MAX_RESOLUTION
except Exception:
    MAX_RESOLUTION = 8192

DOWNSAMPLE = 8
LATENT_CHANNELS = 4

def _parse_wh(label: str) -> tuple[int, int]:
    m = re.match(r"\s*(\d+)\s*x\s*(\d+)", str(label or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (1024, 1024)

class LatentSettings:
    def __init__(self):
        self.device = comfy.model_management.intermediate_device()

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                # --- 1) Toggle d'abord
                "mode_resolution": ("BOOLEAN", {"default": True, "label_on": "Flux", "label_off": "SDXL"}),

                # --- 2) Listes de résolutions
                "resolution_flux": (
                    RESOLUTIONS["FLUX"],
                    {"default": "1536x1536 (1.0)"},
                ),
                "resolution_sdxl": (
                    RESOLUTIONS["SDXL"],
                    {"default": "1024x1024 (1.0)"},
                ),

                # --- 3) Options
                "flip_orientation": ("BOOLEAN", {"default": False, "label_on": "Swap W/H", "label_off": "Default"}),
                "batch_size": ("INT", {"default": 1, "min": 1, "max": 4096}),
                "width_override":  ("INT", {"default": 0, "min": 0, "max": MAX_RESOLUTION, "step": 8}),
                "height_override": ("INT", {"default": 0, "min": 0, "max": MAX_RESOLUTION, "step": 8}),
            }
        }

    RETURN_TYPES = ("LATENT", "INT", "INT")
    RETURN_NAMES = ("LATENT", "width", "height")
    FUNCTION = "build"
    CATEGORY = "💡Lightx02/latent"

    def build(
        self,
        mode_resolution: bool = True,                 # <-- d'abord dans la signature aussi
        resolution_flux: str = "1536x1536 (1.0)",
        resolution_sdxl: str = "1024x1024 (1.0)",
        flip_orientation: bool = False,
        batch_size: int = 1,
        width_override: int = 0,
        height_override: int = 0,
    ):
        label = resolution_flux if bool(mode_resolution) else resolution_sdxl
        base_w, base_h = _parse_wh(label)

        w = int(width_override) if width_override > 0 else int(base_w)
        h = int(height_override) if height_override > 0 else int(base_h)

        if bool(flip_orientation):
            w, h = h, w

        w = max(8, min(w, MAX_RESOLUTION)) // DOWNSAMPLE * DOWNSAMPLE
        h = max(8, min(h, MAX_RESOLUTION)) // DOWNSAMPLE * DOWNSAMPLE

        latent = torch.zeros([int(batch_size), LATENT_CHANNELS, h // DOWNSAMPLE, w // DOWNSAMPLE],
                             device=self.device)
        return ({"samples": latent}, int(w), int(h))


NODE_CLASS_MAPPINGS = {"LatentSettings": LatentSettings}
NODE_DISPLAY_NAME_MAPPINGS = {"LatentSettings": "❌ (OLD) Latent Settings (Flux/SDXL)"}