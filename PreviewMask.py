import torch
import random
import string
import folder_paths
from nodes import SaveImage
import torch.nn.functional as F


class PreviewMask(SaveImage):
    def __init__(self):
        self.output_dir = folder_paths.get_temp_directory()
        self.type = "temp"
        self.prefix_append = "_temp_" + ''.join(random.choice(string.ascii_lowercase) for _ in range(5))
        self.compress_level = 4

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "invert_mask": ("BOOLEAN", {"default": False, "tooltip": "Invert mask values (0->1, 1->0)"}),
                "Preview": (["none", "image", "mask", "Black", "White", "Gray", "Red", "Green", "Blue"],),
                "image": ("IMAGE", {}),
                "mask": ("MASK", {}),
            },
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    RETURN_TYPES = ()
    FUNCTION = "execute"
    CATEGORY = "💡Lightx02/utilities"

    def execute(self, invert_mask, Preview, image, mask, filename_prefix="ComfyUI", prompt=None, extra_pnginfo=None):
        if not isinstance(image, torch.Tensor) or image is None:
            return {"ui": {"images": []}}

        if image.dim() != 4 or image.shape[3] not in (3, 4):
            return {"ui": {"images": []}}

        if not isinstance(mask, torch.Tensor) or mask is None:
            return {"ui": {"images": []}}

        if mask.numel() == 0 or mask.dim() not in (2, 3):
            return {"ui": {"images": []}}

        foreground = image[..., :3]
        if Preview == "image":
            return self.save_images(foreground, filename_prefix, prompt, extra_pnginfo)

        if mask.dtype == torch.uint8:
            mask = mask.float() / 255.0
        else:
            mask = mask.float()
            if mask.max() > 1.0:
                max_val = mask.max()
                if max_val > 0:
                    mask = mask / max_val

        if mask.dim() == 2:
            mask = mask.unsqueeze(0)

        mask = mask.to(foreground)

        target_height, target_width = foreground.shape[1], foreground.shape[2]
        mask_height, mask_width = mask.shape[1], mask.shape[2]

        if mask_height > target_height:
            mask = mask[:, :target_height, :]
            mask_height = target_height
        if mask_width > target_width:
            mask = mask[:, :, :target_width]
            mask_width = target_width

        if mask_height < target_height or mask_width < target_width:
            padding = (
                0,
                max(0, target_width - mask_width),
                0,
                max(0, target_height - mask_height),
            )
            mask = F.pad(mask, padding, "constant", 0)

        if invert_mask:
            mask = 1.0 - mask

        if Preview == "mask":
            preview = mask.unsqueeze(-1).expand(-1, -1, -1, 3)
        elif Preview == "none":
            alpha = mask.unsqueeze(-1)
            batch = torch.broadcast_shapes(foreground.shape[:1], alpha.shape[:1])[0]
            preview = torch.cat((foreground.expand(batch, -1, -1, -1), alpha.expand(batch, -1, -1, -1)), dim=-1)
        else:
            alpha = mask.unsqueeze(-1).expand(-1, -1, -1, 3)
            color_map = {
                "Black": [0, 0, 0],
                "White": [1, 1, 1],
                "Gray": [0.5, 0.5, 0.5],
                "Red": [1, 0, 0],
                "Green": [0, 1, 0],
                "Blue": [0, 0, 1],
            }
            background_color_rgb = color_map.get(Preview, [0, 0, 0])
            background = foreground.new_tensor(background_color_rgb)
            preview = foreground * alpha + background * (1 - alpha)

        return self.save_images(preview, filename_prefix, prompt, extra_pnginfo)


NODE_CLASS_MAPPINGS = {
    "PreviewMask": PreviewMask,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PreviewMask": "🎭 Preview Mask",
}
