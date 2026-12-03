# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node

# === SECTION: IMPORTS ===
import os
import logging
import json
import re
import tempfile
from pathlib import PureWindowsPath
import torch
from ._resolutions import RESOLUTIONS
import comfy.model_management
import comfy.samplers
import comfy.sample
import node_helpers
try:
    from nodes import MAX_RESOLUTION
except Exception:
    MAX_RESOLUTION = 8192

# Optional server imports (for presets API)
try:
    from aiohttp import web
    from server import PromptServer
except Exception:
    web = None
    PromptServer = None


# === SECTION: SAMPLING UTILITIES ===
class _NoiseRandom:
    def __init__(self, seed: int):
        self.seed = seed

    def generate_noise(self, input_latent):
        latent_image = input_latent["samples"]
        batch_inds = input_latent.get("batch_index", None)
        return comfy.sample.prepare_noise(latent_image, self.seed, batch_inds)


# === SECTION: NODE: FluxSettingsPipe ===
class FluxSettingsPipe:
    """Core settings pipe for Flux/SDXL."""

    def __init__(self):
        self.device = comfy.model_management.intermediate_device()

    # -- INPUT_TYPES --
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "resolution_flux": (
                    RESOLUTIONS["FLUX"],
                    {"default": "1536x1536 (1.0)"}
                ),
                "mode_resolution": ("BOOLEAN", {"default": True, "label_on": "Flux", "label_off": "SDXL"}),
                "resolution_sdxl": (
                    RESOLUTIONS["SDXL"],
                    {"default": "1024x1024 (1.0)"}
                ),
                "flip_orientation": ("BOOLEAN", {"default": False, "label_on": "Swap W/H", "label_off": "Default"}),
                "batch_size": ("INT", {"default": 1, "min": 1, "max": 4096}),
                "width_override": ("INT", {"default": 0, "min": 0, "max": MAX_RESOLUTION, "step": 8}),
                "height_override": ("INT", {"default": 0, "min": 0, "max": MAX_RESOLUTION, "step": 8}),
                "sampler_name": (comfy.samplers.SAMPLER_NAMES, ),
                "scheduler": (comfy.samplers.SCHEDULER_NAMES, ),
                "steps": ("INT", {"default": 20, "min": 1, "max": 10000}),
                "denoise": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01}),

                # Interrupteur qui (dés)active l'influence de guidance + cfg
                "apply_guidance_cfg": ("BOOLEAN", {
                    "tooltip": "When disabled, conditioning passes through and the CFG output is 0.",
                    "default": True,
                    "label_on":  "Apply Guidance+CFG",
                    "label_off": "Disable Guidance+CFG"
                }),

                "guidance": ("FLOAT", {"default": 3.5, "min": 0.0, "max": 100.0, "step": 0.1}),
                "cfg": ("FLOAT", {"default": 4.5, "min": 0.0, "max": 30.0, "step": 0.1}),
                "noise_seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            },
            "optional": {
                "model": ("MODEL", ),
                "conditioning": ("CONDITIONING", ),
            }
        }

    # -- OUTPUTS & META --
    RETURN_TYPES = ("FLUX_PIPE", "LATENT", "INT", "INT", "SAMPLER", "SIGMAS", "NOISE", "INT", "FLOAT", "CONDITIONING",)
    RETURN_NAMES  = ("pipe",      "LATENT","width","height","sampler","sigmas","noise","seed","cfg","conditioning",)
    FUNCTION = "execute"
    CATEGORY = "💡Lightx02/utilities"

    # -- EXECUTE --
    def execute(
        self,
        resolution_flux,
        mode_resolution=True,
        resolution_sdxl="1024x1024 (1.0)",
        flip_orientation=False,
        batch_size=1,
        width_override=0,
        height_override=0,
        sampler_name="euler",
        scheduler="karras",
        steps=20,
        denoise=1.0,
        apply_guidance_cfg=True,
        guidance=3.5,
        cfg=4.5,
        model=None,
        conditioning=None,
        noise_seed=0,
    ):
        selected = resolution_flux if bool(mode_resolution) else resolution_sdxl
        width_str, height_str = selected.split(" ")[0].split("x")

        width = width_override if width_override > 0 else int(width_str)
        height = height_override if height_override > 0 else int(height_str)

        if flip_orientation:
            width, height = height, width

        width  = max(8, min(width,  MAX_RESOLUTION)) // 8 * 8
        height = max(8, min(height, MAX_RESOLUTION)) // 8 * 8

        latent = torch.zeros([batch_size, 4, height // 8, width // 8], device=self.device)
        sampler = comfy.samplers.sampler_object(sampler_name)

        sigmas = torch.FloatTensor([])
        if model is not None:
            total_steps = steps if denoise >= 1.0 else int(steps / denoise) if denoise > 0 else 0
            if total_steps > 0:
                model_sampling = model.get_model_object("model_sampling")
                sigmas = comfy.samplers.calculate_sigmas(model_sampling, scheduler, total_steps).cpu()
                if sigmas.shape[-1] >= (steps + 1):
                    sigmas = sigmas[-(steps + 1):]
        try:
            sigmas_out = sigmas.clone() if torch.is_tensor(sigmas) else torch.FloatTensor([])
            setattr(sigmas_out, "_meta", {"steps": int(steps), "denoise": float(denoise)})
        except Exception:
            sigmas_out = sigmas

        noise = _NoiseRandom(noise_seed)
        seed_out = int(noise_seed)

        # Application conditionnelle Guidance/CFG
        guidance_eff = float(guidance) if apply_guidance_cfg else 0.0
        cfg_eff = float(cfg) if apply_guidance_cfg else 0.0

        if conditioning is not None and apply_guidance_cfg:
            conditioning_out = node_helpers.conditioning_set_values(conditioning, {"guidance": guidance_eff})
        else:
            conditioning_out = conditioning

        pipe = {
            "latent": {"samples": latent},
            "width": width,
            "height": height,
            "sampler": sampler,
            "sigmas": sigmas_out,
            "noise": noise,
            "seed": seed_out,
            "conditioning": conditioning_out,
            "cfg": cfg_eff,
            "mode": ("FLUX" if bool(mode_resolution) else "SDXL"),
            "guidance_enabled": bool(apply_guidance_cfg),
        }

        return (pipe, {"samples": latent}, width, height, sampler, sigmas_out, noise, seed_out, cfg_eff, conditioning_out)




# === SECTION: NODE: FluxPipeUnpack ===
class FluxPipeUnpack:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"pipe": ("FLUX_PIPE",)}}

    RETURN_TYPES = ("FLUX_PIPE","LATENT","INT","INT","SAMPLER","SIGMAS","NOISE","INT","FLOAT","CONDITIONING",)
    RETURN_NAMES  = ("pipe","LATENT","width","height","sampler","sigmas","noise","seed","cfg","conditioning",)
    FUNCTION = "unpack"
    CATEGORY = "💡Lightx02/utilities"

    def unpack(self, pipe):
        latent = pipe["latent"] if "latent" in pipe else {"samples": torch.zeros([1, 4, 64, 64])}
        width = int(pipe.get("width", 0))
        height = int(pipe.get("height", 0))
        sampler = pipe.get("sampler", None)
        sigmas = pipe["sigmas"] if "sigmas" in pipe else torch.empty(0)
        noise = pipe.get("noise", None)
        seed = int(pipe.get("seed", 0))
        cfg = float(pipe.get("cfg", 0.0))
        conditioning = pipe.get("conditioning", None)
        return (pipe, latent, width, height, sampler, sigmas, noise, seed, cfg, conditioning)


# === SECTION: NODE REGISTRATION ===
NODE_CLASS_MAPPINGS = {
    "FluxSettingsPipe": FluxSettingsPipe,
    "FluxPipeUnpack": FluxPipeUnpack,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "FluxSettingsPipe": "⚙️ Flux/Sdxl Settings Pipe",
    "FluxPipeUnpack": "📤 Settings Pipe Unpack",
}


# === SECTION: PRESETS API (FILES & ROUTES) ===
PRESET_DIR = os.path.join(os.path.dirname(__file__), "presets")
LEGACY_FILE = os.path.join(PRESET_DIR, "flux_presets.json")


def _ensure_preset_dir():
    os.makedirs(PRESET_DIR, exist_ok=True)


def _safe_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Enter a preset name")
    if (name != name.strip() or name.endswith(".") or PureWindowsPath(name).is_reserved()
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name.casefold() == "flux_presets"):
        raise ValueError("This name cannot be used for a preset file")
    return name


def _preset_path(name: str) -> str:
    _ensure_preset_dir()
    return os.path.join(PRESET_DIR, f"{_safe_name(name)}.json")


def _list_presets():
    _ensure_preset_dir()
    items = []
    for fn in os.listdir(PRESET_DIR):
        if not fn.lower().endswith(".json"):
            continue
        if fn.casefold() == "flux_presets.json":
            continue
        path = os.path.join(PRESET_DIR, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, ValueError):
            logging.warning("[FluxSettingsPipe] Cannot read preset %s", fn, exc_info=True)
            continue
        name = os.path.splitext(fn)[0]
        items.append({"name": name, "payload": payload})
    items.sort(key=lambda x: x["name"].lower())
    return items


def _save_preset(name: str, payload: dict):
    path = _preset_path(name)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=PRESET_DIR, delete=False) as f:
            temp_path = f.name
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


def _rename_preset(old, new):
    source, target = _preset_path(old), _preset_path(new)
    if not os.path.isfile(source):
        raise FileNotFoundError(old)
    if os.path.exists(target) and os.path.normcase(source) != os.path.normcase(target):
        raise FileExistsError(new)
    os.rename(source, target)


def _delete_preset(name: str):
    path = _preset_path(name)
    if os.path.exists(path):
        os.remove(path)


def _migrate_legacy_file_if_any():
    try:
        if os.path.exists(LEGACY_FILE):
            with open(LEGACY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, dict):
                        # Preserve the filenames generated by the legacy exporter.
                        legacy_name = re.sub(r"[^A-Za-z0-9 _.-]", "_", k.strip()) or "preset"
                        if not os.path.exists(_preset_path(legacy_name)):
                            _save_preset(legacy_name, v)
            os.rename(LEGACY_FILE, LEGACY_FILE + ".migrated.bak")
            print("[FluxSettingsPipe] migrated legacy flux_presets.json -> individual files")
    except Exception as e:
        print("[FluxSettingsPipe] legacy migration error:", e)


if PromptServer and web and hasattr(PromptServer, "instance"):
    routes = PromptServer.instance.routes

    _ensure_preset_dir()
    _migrate_legacy_file_if_any()

    @routes.get("/extensions/flux-suite/presets")
    async def flux_list_presets(request):
        return web.json_response({"presets": _list_presets()})

    @routes.post("/extensions/flux-suite/presets/save")
    async def flux_save_preset(request):
        data = await request.json()
        name = data.get("name")
        payload = data.get("payload")
        if not name or not isinstance(payload, dict):
            return web.json_response({"ok": False, "error": "invalid payload"}, status=400)
        try:
            _save_preset(name, payload)
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        return web.json_response({"ok": True})

    @routes.post("/extensions/flux-suite/presets/rename")
    async def flux_rename_preset(request):
        data = await request.json()
        try:
            _rename_preset(data.get("old"), data.get("new"))
        except FileNotFoundError:
            return web.json_response({"ok": False, "error": "Source preset is missing"}, status=404)
        except FileExistsError:
            return web.json_response({"ok": False, "error": "A preset with that name already exists"}, status=409)
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        return web.json_response({"ok": True})

    @routes.post("/extensions/flux-suite/presets/delete")
    async def flux_delete_preset(request):
        data = await request.json()
        name = data.get("name")
        if not name:
            return web.json_response({"ok": False, "error": "missing name"}, status=400)
        try:
            _delete_preset(name)
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        return web.json_response({"ok": True})
