# ----- SECTION: Imports -----
import hashlib
import json
import logging
import math
import os
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import folder_paths


# ----- SECTION: Constants -----
HASH_PREFIX_LEN = 10
METADATA_FILENAME = "lora_gallery_metadata.json"

@lru_cache(maxsize=1)
def _read_gallery(path, size, mtime_ns):
    with open(path, encoding="utf-8") as source:
        data = json.load(source)
    return data if isinstance(data, dict) else {}


def _load_metadata():
    for root in folder_paths.get_folder_paths("custom_nodes"):
        if not os.path.isdir(root):
            continue
        for directory in os.scandir(root):
            path = os.path.join(directory.path, METADATA_FILENAME)
            if not os.path.isfile(path):
                continue
            try:
                info = os.stat(path)
                return _read_gallery(path, info.st_size, info.st_mtime_ns)
            except (OSError, ValueError):
                continue
    return {}


def _strip_ext(name: str) -> str:
    n = (name or "").strip()
    if not n:
        return ""
    base = os.path.basename(n.replace("\\", "/"))
    base_no_ext, _ = os.path.splitext(base)
    return base_no_ext.strip()


def _format_strength(v: Any) -> Optional[str]:
    try:
        x = float(v)
    except (ValueError, TypeError, OverflowError):
        return None
    if not math.isfinite(x):
        return None
    s = f"{x:.6f}".rstrip("0").rstrip(".")
    return s if s else "0"


@lru_cache(maxsize=256)
def _file_hash(path, size, mtime_ns):
    with open(path, "rb") as source:
        digest = hashlib.sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()[:HASH_PREFIX_LEN].upper()


def _resolve_lora_filename(lora_name: str) -> Optional[str]:
    if not lora_name:
        return None

    direct = folder_paths.get_full_path("loras", lora_name)
    if direct:
        return lora_name

    base = _strip_ext(lora_name).lower()
    if not base:
        return None

    return next((fn for fn in folder_paths.get_filename_list("loras")
                 if _strip_ext(fn).lower() == base), None)


def _hash_from_metadata_entry(entry: Any) -> str:
    if not isinstance(entry, dict):
        return ""
    h = entry.get("hash")
    if not isinstance(h, str) or not h.strip():
        return ""
    hs = h.strip()
    if len(hs) >= HASH_PREFIX_LEN:
        return hs[:HASH_PREFIX_LEN].upper()
    return hs.upper()


def _get_or_compute_hash(lora_name):
    resolved = _resolve_lora_filename(lora_name)
    if resolved:
        path = folder_paths.get_full_path("loras", resolved)
        if path:
            try:
                info = os.stat(path)
                return _file_hash(path, info.st_size, info.st_mtime_ns)
            except OSError:
                pass
    metadata = _load_metadata()
    return (_hash_from_metadata_entry(metadata.get(lora_name))
            or _hash_from_metadata_entry(metadata.get(_strip_ext(lora_name))))


def _get_node(prompt: Dict[str, Any], node_id: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(prompt, dict):
        return None
    return prompt.get(str(node_id))


def _get_upstream_node_id_from_model_input(prompt: Dict[str, Any], this_node_id: Any) -> Optional[str]:
    node = _get_node(prompt, this_node_id)
    if not node:
        return None
    inputs = node.get("inputs") or {}
    model_in = inputs.get("model")
    if isinstance(model_in, (list, tuple)) and len(model_in) >= 1:
        return str(model_in[0])
    return None


def _is_rgthree_power_lora_loader(class_type: str) -> bool:
    ct = (class_type or "").strip()
    if not ct:
        return False
    lowered = ct.lower()
    if lowered == "rgthreepowerloraloader":
        return True
    if lowered == "power lora loader":
        return True
    if "power" in lowered and "lora" in lowered and "loader" in lowered:
        return True
    return False


def _extract_configs_from_rgthree_node(prompt_node: Dict[str, Any]) -> List[Dict[str, Any]]:
    inputs = prompt_node.get("inputs") or {}
    result: List[Dict[str, Any]] = []

    for name, value in inputs.items():
        if not isinstance(name, str):
            continue
        if not name.startswith("lora_"):
            continue
        if not isinstance(value, dict):
            continue
        if not value.get("on", False):
            continue
        if "lora" not in value or "strength" not in value:
            continue

        lora_name = value.get("lora")
        if not isinstance(lora_name, str) or not lora_name.strip():
            continue

        result.append(value)

    return result


def _extract_selection_data_from_local_lora_gallery(prompt_node: Dict[str, Any]) -> str:
    inputs = prompt_node.get("inputs") or {}
    sel = inputs.get("selection_data")
    if isinstance(sel, str) and sel.strip():
        return sel
    return "[]"


def _extract_loras_from_upstream(prompt: Dict[str, Any], node_id: str) -> List[Dict[str, Any]]:
    node = _get_node(prompt, node_id)
    if not node:
        return []

    class_type = str(node.get("class_type") or "")

    if class_type in {"LocalLoraGallery", "LocalLoraGalleryModelOnly"}:
        selection_data = _extract_selection_data_from_local_lora_gallery(node)
        try:
            configs = json.loads(selection_data) if selection_data else []
        except Exception:
            configs = []
        return configs if isinstance(configs, list) else []

    if _is_rgthree_power_lora_loader(class_type):
        return _extract_configs_from_rgthree_node(node)

    inputs = node.get("inputs") or {}
    nxt = inputs.get("model")
    if isinstance(nxt, (list, tuple)) and len(nxt) >= 1:
        return _extract_loras_from_upstream(prompt, str(nxt[0]))

    return []


# ----- SECTION: Node -----
class Loraloadertotext:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "prompt": "PROMPT",
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "extract"
    CATEGORY = "💡Lightx02/Metadata"

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("NaN")

    def extract(self, model, unique_id=None, prompt=None) -> Tuple[str]:
        if not isinstance(prompt, dict) or unique_id is None:
            return ("",)

        upstream_id = _get_upstream_node_id_from_model_input(prompt, unique_id)
        if not upstream_id:
            return ("",)

        configs = _extract_loras_from_upstream(prompt, upstream_id)
        if not isinstance(configs, list):
            configs = []


        out_lines: List[str] = []
        for cfg in configs:
            if not isinstance(cfg, dict):
                continue
            if not cfg.get("on", True):
                continue

            lora_name = cfg.get("lora") or cfg.get("name")
            if not isinstance(lora_name, str) or not lora_name.strip():
                continue
            lora_name = lora_name.strip()

            strength = _format_strength(cfg.get("strength", 1.0))
            if strength is None:
                logging.warning("[Lightx02] Skipping %s with invalid LoRA strength %r", lora_name, cfg.get("strength"))
                continue
            if strength in {"0", "0.0"}:
                continue

            h = _get_or_compute_hash(lora_name) or "UNKNOWN"
            display_name = _strip_ext(lora_name)
            out_lines.append(f"{display_name}: {h}:{strength},")

        return ("\n".join(out_lines),)


# ----- SECTION: Registration -----
NODE_CLASS_MAPPINGS = {
    "Loraloadertotext": Loraloadertotext,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "Loraloadertotext": "📄 LoRA Loader → Selected LoRAs (Text)",
}
