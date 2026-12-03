import logging
import os
import importlib

WEB_DIRECTORY = "./js"

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}


def _safe_import(module_name):
    try:
        return importlib.import_module(f"{__name__}.{module_name}")
    except Exception:
        logging.exception("[Lightx02] Could not import %s", module_name)
        return None

def _discover_modules():
    pkg_dir = os.path.dirname(__file__)
    mods = []
    for fname in os.listdir(pkg_dir):
        if not fname.endswith(".py"):
            continue
        if fname == "__init__.py":
            continue
        if fname.startswith("_"):
            continue
        mod_name = fname[:-3]
        mods.append(mod_name)
    mods.sort()
    return mods

for mod_name in _discover_modules():
    mod = _safe_import(mod_name)
    if not mod:
        continue
    NODE_CLASS_MAPPINGS.update(getattr(mod, "NODE_CLASS_MAPPINGS", {}))
    NODE_DISPLAY_NAME_MAPPINGS.update(getattr(mod, "NODE_DISPLAY_NAME_MAPPINGS", {}))

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]

