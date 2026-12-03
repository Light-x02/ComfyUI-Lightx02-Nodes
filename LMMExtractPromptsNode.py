# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node

import os
import json
import re
from typing import Tuple, List, Dict, Any
from PIL import Image

# ----- helpers -----

LORA_TAG_RE = re.compile(r'\s*<lora:[^>]+>')

def strip_lora_tags(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return LORA_TAG_RE.sub('', text).strip()

def extract_lora_and_steps(parameters: str) -> str:
    if not isinstance(parameters, str):
        return ""
    loras = " ".join(re.findall(r'<lora:[^>]+>', parameters))
    m = re.search(r'(Steps:\s.*)', parameters, re.DOTALL)
    tail = m.group(1).strip() if m else ""
    if loras and tail:
        return f"{loras}\n{tail}"
    return (loras or tail).strip()

def extract_prompts_from_parameters(parameters: str) -> Tuple[str, str]:
    if not isinstance(parameters, str):
        return "", ""
    neg_match = re.search(r'Negative prompt:\s*(.*)', parameters, re.DOTALL)
    if neg_match:
        positive = parameters.split('Negative prompt:')[0].strip()
        negative = neg_match.group(1).split('Steps:')[0].strip()
        return strip_lora_tags(positive), strip_lora_tags(negative)
    positive = parameters.split('Steps:')[0].strip()
    return strip_lora_tags(positive), ""

def _extract_from_workflow(wf: dict) -> Tuple[str, str]:
    if not isinstance(wf.get('nodes'), list):
        return strip_lora_tags(wf.get('prompt') or wf.get('positive')), strip_lora_tags(wf.get('negative'))

    nodes_by_id: Dict[str, Any] = {str(n.get('id')): n for n in wf['nodes']}
    links = {}
    for link in wf.get("links") or ():
        if isinstance(link, list) and len(link) >= 5:
            links[str(link[0])] = (link[1], link[3], link[4])
        elif isinstance(link, dict) and "id" in link:
            links[str(link["id"])] = (link.get("origin_id"), link.get("target_id"), link.get("target_slot"))

    def sampler_roles(node):
        pending = [node]
        visited, roles = set(), set()
        while pending:
            current = pending.pop()
            node_id = current["id"]
            if node_id in visited:
                continue
            visited.add(node_id)
            for output in current.get("outputs", []):
                for link_id in output.get("links") or ():
                    link = links.get(str(link_id))
                    target = nodes_by_id.get(str(link[1])) if link else None
                    if not target:
                        continue
                    if "Sampler" in str(target.get("type", "")):
                        inputs = target.get("inputs") or []
                        slot = link[2]
                        name = inputs[slot].get("name") if isinstance(slot, int) and 0 <= slot < len(inputs) else None
                        roles.add(name if name in ("positive", "negative") else "unknown")
                    else:
                        pending.append(target)
        return roles

    def resolve_text(node, path):
        if node["id"] in path:
            return ""
        upstream = []
        for port in node.get("inputs") or []:
            link = links.get(str(port.get("link")))
            if port.get("type") == "STRING" and link:
                source = nodes_by_id.get(str(link[0]))
                if source:
                    upstream.append(resolve_text(source, path | {node["id"]}))
        if upstream:
            return " ".join(filter(None, upstream))
        return next((w for w in node.get("widgets_values") or [] if isinstance(w, str)), "")

    pos_prompts, neg_prompts = [], []
    for node in nodes_by_id.values():
        if "CLIPTextEncode" not in str(node.get("type", "")):
            continue
        roles = sampler_roles(node)
        if not roles:
            continue
        text = strip_lora_tags(resolve_text(node, set()))
        if roles == {"unknown"}:
            roles = {"negative" if "negative" in str(node.get("title", "")).lower() else "positive"}
        if "positive" in roles:
            pos_prompts.append(text)
        if "negative" in roles:
            neg_prompts.append(text)

    return " ".join(pos_prompts).strip(), " ".join(neg_prompts).strip()

def extract_prompts_from_metadata(meta: Dict[str, Any]) -> Tuple[str, str]:
    if not isinstance(meta, dict):
        return "", ""
    params = meta.get('parameters')
    if isinstance(params, str) and params.strip():
        return extract_prompts_from_parameters(params)
    for key in ('workflow', 'prompt'):
        value = meta.get(key)
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except json.JSONDecodeError:
                parsed = None
            if key == 'prompt' and not isinstance(parsed, dict):
                return strip_lora_tags(value), ""
            value = parsed
        if isinstance(value, dict):
            prompts = _extract_from_workflow(value)
            if any(prompts):
                return prompts
    return "", ""

def collect_from_paths_json(paths_json: str) -> Tuple[str, str, str]:
    positive_acc: List[str] = []
    negative_acc: List[str] = []
    info_blocks: List[str] = []

    try:
        items = json.loads(paths_json)
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []

    for it in items:
        if not isinstance(it, dict):
            continue
        if it.get('type') != 'image':
            continue

        meta = it.get('metadata')
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except json.JSONDecodeError:
                meta = {}
        if not isinstance(meta, dict):
            meta = {}
        if (not meta) and it.get('path') and os.path.exists(it['path']):
            try:
                with Image.open(it['path']) as im:
                    meta = {}
                    if 'parameters' in im.info: meta['parameters'] = im.info['parameters']
                    if 'prompt' in im.info: meta['prompt'] = im.info['prompt']
                    if 'workflow' in im.info: meta['workflow'] = im.info['workflow']
            except Exception:
                meta = {}

        pos, neg = extract_prompts_from_metadata(meta)
        if pos: positive_acc.append(pos)
        if neg: negative_acc.append(neg)

        params = meta.get('parameters')
        if isinstance(params, str):
            trimmed = extract_lora_and_steps(params)
            if trimmed:
                info_blocks.append(trimmed)

    positive_prompt = " ".join(positive_acc).strip()
    negative_prompt = " ".join(negative_acc).strip()

    if not info_blocks:
        info_out = ""
    elif len(info_blocks) == 1:
        info_out = info_blocks[0]
    else:
        info_out = json.dumps(info_blocks, ensure_ascii=False, indent=4)

    return positive_prompt, negative_prompt, info_out

# ----- node -----

class LMMExtractPromptsNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "paths": ("LMM_ALL_PATHS", {"forceInput": True}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING",)
    RETURN_NAMES = ("positive_prompt", "negative_prompt", "info",)
    FUNCTION = "extract"
    CATEGORY = "💡Lightx02/utilities"

    def extract(self, paths):
        pos, neg, inf = collect_from_paths_json(paths)
        return (pos, neg, inf)

# ----- register -----

NODE_CLASS_MAPPINGS = {
    "LMMExtractPromptsNode": LMMExtractPromptsNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LMMExtractPromptsNode": "📝 LMM Extract Prompts",
}

