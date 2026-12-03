# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node
import torch
from torchvision.transforms.v2.functional import rotate


class cropImage:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "crop_top": ("INT", {"default": 0, "min": 0, "max": 5000, "step": 1}),
                "crop_bottom": ("INT", {"default": 0, "min": 0, "max": 5000, "step": 1}),
                "crop_left": ("INT", {"default": 0, "min": 0, "max": 5000, "step": 1}),
                "crop_right": ("INT", {"default": 0, "min": 0, "max": 5000, "step": 1}),
                "rotation": ("FLOAT", {"default": 0, "min": -180, "max": 180, "step": 1}),
            },
            "optional": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "mask")
    FUNCTION = 'auto_crop_images'
    CATEGORY = '💡Lightx02/utilities'

    def auto_crop_images(self, crop_top, crop_bottom, crop_left, crop_right, rotation, image=None, mask=None):
        def crop(batch, is_mask):
            if batch is None:
                return None
            if is_mask and batch.ndim == 2:
                batch = batch.unsqueeze(0)
            height, width = batch.shape[1:3]
            bottom, right = height - crop_bottom, width - crop_right
            if bottom <= crop_top or right <= crop_left:
                raise ValueError(f"Crop margins leave an empty result for a {width} x {height} input")
            cropped = batch[:, crop_top:bottom, crop_left:right]
            if rotation == 0:
                return cropped if cropped.shape == batch.shape else cropped.clone()

            if rotation % 90 == 0:
                return torch.rot90(cropped, -int(rotation / 90), (1, 2))

            channels = cropped.unsqueeze(1) if is_mask else cropped.movedim(-1, 1)
            # Low-precision sampling grids lose whole pixels on large images.
            work = channels.float() if channels.dtype in (torch.float16, torch.bfloat16) else channels
            rotated = rotate(work, -rotation, expand=True, fill=1).to(channels.dtype)
            return rotated.squeeze(1) if is_mask else rotated.movedim(1, -1)

        return crop(image, False), crop(mask, True)


NODE_CLASS_MAPPINGS = {
    "cropImage": cropImage
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "cropImage": "✂️ Crop Image"

}




