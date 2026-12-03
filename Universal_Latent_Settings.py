# ----- SECTION: Imports -----
from ._resolutions import RESOLUTIONS
import re
import torch
import comfy.model_management

try:
    from nodes import MAX_RESOLUTION
except Exception:
    MAX_RESOLUTION = 8192


# ----- SECTION: Constants -----
DOWNSAMPLE = 8
LATENT_CHANNELS = 4

MODEL_CHOICES = list(RESOLUTIONS)
RES_ALL = list(dict.fromkeys(value for choices in RESOLUTIONS.values() for value in choices))

DEFAULTS = {
    "FLUX": "1536x1536 (1.0)",
    "SDXL": "1024x1024 (1.0)",
    "Z-image (1024)": "1024x1024 ( 1:1 )",
    "Z-image (1280)": "1280x1280 ( 1:1 )",
    "Z-image (1536)": "1536x1536 ( 1:1 )",
}


# ----- SECTION: Helpers -----
def _parse_wh(label: str) -> tuple[int, int]:
    m = re.match(r"\s*(\d+)\s*x\s*(\d+)", str(label or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (1024, 1024)

def _clamp_int(v: int, lo: int, hi: int) -> int:
    return max(lo, min(int(v), hi))

def _round_down_to_multiple(v: int, m: int) -> int:
    return int(v) - (int(v) % int(m))

# ----- SECTION: Node -----
class UniversalLatentSettings:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model_resolution": (MODEL_CHOICES, {"default": "Z-image (1024)"}),
                "resolution": (RES_ALL, {"default": DEFAULTS["Z-image (1024)"]}),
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
        model_resolution: str = "Z-image (1024)",
        resolution: str = "1024x1024 ( 1:1 )",
        flip_orientation: bool = False,
        batch_size: int = 1,
        width_override: int = 0,
        height_override: int = 0,
    ):
        allowed = RESOLUTIONS.get(str(model_resolution).strip(), RESOLUTIONS["Z-image (1024)"])

        if resolution in allowed:
            chosen = resolution
        else:
            chosen = DEFAULTS.get(str(model_resolution).strip(), DEFAULTS["Z-image (1024)"])
            if chosen not in allowed and allowed:
                chosen = allowed[0]

        base_w, base_h = _parse_wh(chosen)

        w = int(width_override) if int(width_override) > 0 else int(base_w)
        h = int(height_override) if int(height_override) > 0 else int(base_h)

        if bool(flip_orientation):
            w, h = h, w

        w = _clamp_int(w, 8, MAX_RESOLUTION)
        h = _clamp_int(h, 8, MAX_RESOLUTION)

        w = max(8, _round_down_to_multiple(w, DOWNSAMPLE))
        h = max(8, _round_down_to_multiple(h, DOWNSAMPLE))

        device = comfy.model_management.intermediate_device()
        latent = torch.zeros([int(batch_size), LATENT_CHANNELS, h // DOWNSAMPLE, w // DOWNSAMPLE], device=device)

        return ({"samples": latent}, int(w), int(h))


# ----- SECTION: Mappings -----
NODE_CLASS_MAPPINGS = {"UniversalLatentSettings": UniversalLatentSettings}
NODE_DISPLAY_NAME_MAPPINGS = {"UniversalLatentSettings": "🧱 Universal Latent Settings"}
