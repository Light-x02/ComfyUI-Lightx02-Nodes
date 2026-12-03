# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node
import os
import json
import datetime
from PIL import Image, PngImagePlugin, ImageSequence, ImageOps
import numpy as np
import torch
from comfy.comfy_types import ComfyNodeABC
from nodes import LoadImage
import folder_paths

# Node to load image with metadata
class ImageMetadataLoader(ComfyNodeABC):
    @classmethod
    def INPUT_TYPES(s):
        input_dir = folder_paths.get_input_directory()
        files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f))]
        files = folder_paths.filter_files_content_types(files, ["image"])
        return {"required": {"image": (sorted(files), {"image_upload": True})}}

    @classmethod
    def VALIDATE_INPUTS(s, image):
        if not folder_paths.exists_annotated_filepath(image):
            return f"Invalid image file: {image}"
        return True

    @classmethod
    def IS_CHANGED(cls, image):
        return LoadImage.IS_CHANGED(image)

    CATEGORY = "💡Lightx02/utilities"
    RETURN_TYPES = ("IMAGE", "METADATA", "MASK")
    FUNCTION = "load_image_with_metadata"
    DESCRIPTION = "Loads images with original metadata intact."

    def load_image_with_metadata(self, image):
        image_path = folder_paths.get_annotated_filepath(image)
        with Image.open(image_path) as img:
            output_images = []
            output_masks = []
            w, h = None, None

            excluded_formats = ['MPO']

            for frame in ImageSequence.Iterator(img):
                frame = ImageOps.exif_transpose(frame)
                if not output_images:
                    metadata = frame.info.copy()
                    w, h = frame.size
                if frame.size != (w, h):
                    continue

                # Older exports used a PNG text field with the same name as the tRNS chunk.
                if isinstance(frame.info.get("transparency"), str):
                    del frame.info["transparency"]
                gray16 = frame.mode.startswith("I;16") or (frame.mode == "I" and img.format == "PNG")
                if gray16:
                    samples = np.asarray(frame)
                    gray = torch.from_numpy(samples.astype(np.float32)).div_(65535)
                    output_images.append(gray[None, :, :, None].repeat(1, 1, 1, 3))
                else:
                    rgb_frame = frame.point(lambda x: x / 255) if frame.mode == "I" else frame
                    pixels = np.asarray(rgb_frame.convert("RGB"), dtype=np.float32)
                    output_images.append(torch.from_numpy(pixels).div_(255).unsqueeze(0))

                if 'A' in frame.getbands():
                    mask = np.array(frame.getchannel('A')).astype(np.float32) / 255.0
                    mask = 1. - torch.from_numpy(mask)
                elif gray16 and "transparency" in frame.info:
                    mask = torch.from_numpy((samples == frame.info["transparency"]).astype(np.float32))
                elif 'transparency' in frame.info:
                    mask = np.array(frame.convert('RGBA').getchannel('A')).astype(np.float32) / 255.0
                    mask = 1. - torch.from_numpy(mask)
                else:
                    mask = torch.zeros((64,64), dtype=torch.float32, device="cpu")
                output_masks.append(mask.unsqueeze(0))

            if len(output_images) > 1 and img.format not in excluded_formats:
                output_image = torch.cat(output_images, dim=0)
                output_mask = torch.cat(output_masks, dim=0)
            else:
                output_image = output_images[0]
                output_mask = output_masks[0]

        return (output_image, metadata, output_mask)


# Node to save image with metadata
class ImageMetadataSaver(ComfyNodeABC):
    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"
        self.prefix_append = ""
        self.compress_level = 4

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "images": ("IMAGE", {"tooltip": "The images to save."}),
                "filename_prefix": ("STRING", {"default": "ComfyUI", "tooltip": "The prefix for the file to save. Supports: %date:yyyy-MM-dd%, %date:yyyy-MM%, %date:yyyy%, %date:MM%, %date:dd%, %time:HH-mm-ss%, %time:HH%, %time:mm%, %time:ss%, %datetime:full% (filename only)."}),
                "subdirectory_name": ("STRING", {"default": "", "tooltip": "Optional subdirectory. Avoid using %datetime:full% here to prevent excessive nesting."})
            },
            "optional": {
                "metadata": ("METADATA", {})
            }
        }

    RETURN_TYPES = ()
    FUNCTION = "save_images"
    OUTPUT_NODE = True
    CATEGORY = "💡Lightx02/utilities"
    DESCRIPTION = "Saves images with metadata intact."

    def save_images(self, images, metadata=None, filename_prefix="ComfyUI", subdirectory_name=""):
        if metadata is None:
            metadata = {}

        if "%datetime:full%" in subdirectory_name:
            raise ValueError("The placeholder %datetime:full% is not allowed in subdirectory_name to avoid excessive folder nesting.")

        now = datetime.datetime.now()
        replacements = {
            "%date:yyyy-MM-dd%": now.strftime("%Y-%m-%d"),
            "%date:yyyy-MM%": now.strftime("%Y-%m"),
            "%date:yyyy%": now.strftime("%Y"),
            "%date:MM%": now.strftime("%m"),
            "%date:dd%": now.strftime("%d"),
            "%time:HH-mm-ss%": now.strftime("%H-%M-%S"),
            "%time:HH%": now.strftime("%H"),
            "%time:mm%": now.strftime("%M"),
            "%time:ss%": now.strftime("%S"),
            "%datetime:full%": now.strftime("%Y-%m-%d_%H-%M-%S")
        }

        for key, value in replacements.items():
            filename_prefix = filename_prefix.replace(key, value)
            if key != "%datetime:full%":
                subdirectory_name = subdirectory_name.replace(key, value)

        prefix = os.path.join(subdirectory_name, filename_prefix + self.prefix_append)
        full_output_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            prefix, self.output_dir, images.shape[2], images.shape[1]
        )
        pnginfo = PngImagePlugin.PngInfo()
        native = {}
        for key, value in metadata.items():
            if key in ("icc_profile", "exif") and isinstance(value, bytes):
                native[key] = value
            elif isinstance(value, str):
                pnginfo.add_text(key, value)
            elif not isinstance(value, bytes):
                pnginfo.add_text(key, json.dumps(value))

        results = []
        for (batch_number, image) in enumerate(images):
            i = 255. * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))

            filename_with_batch_num = filename.replace("%batch_num%", str(batch_number))
            file = f"{filename_with_batch_num}_{counter:05}_.png"

            img.save(os.path.join(full_output_folder, file), pnginfo=pnginfo, compress_level=self.compress_level, **native)
            results.append({
                "filename": file,
                "subfolder": subfolder,
                "type": self.type
            })
            counter += 1

        return {"ui": {"images": results}}


# Register both nodes with new names
NODE_CLASS_MAPPINGS = {
    "ImageMetadataLoader": ImageMetadataLoader,
    "ImageMetadataSaver": ImageMetadataSaver
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ImageMetadataLoader": "📝 Image Metadata Loader",
    "ImageMetadataSaver": "📝✅ Image Metadata Saver"

}




