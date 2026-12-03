import json
from pathlib import Path


with (Path(__file__).parent / "js" / "lib" / "resolutions.json").open(encoding="utf-8") as source:
    RESOLUTIONS = json.load(source)
