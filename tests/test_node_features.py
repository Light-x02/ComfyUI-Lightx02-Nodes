import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image, ImageOps, PngImagePlugin
import torch

from test_nodes import PACK, flux, lmm, lora, nodes
import folder_paths


class NodeFeatureTests(unittest.TestCase):
    def test_exif_orientation_applied_once_on_round_trip(self):
        loader, saver = nodes["ImageMetadataLoader"](), nodes["ImageMetadataSaver"]()
        with tempfile.TemporaryDirectory() as tmp, patch.object(folder_paths, "input_directory", tmp):
            saver.output_dir = tmp
            for orientation in range(1, 9):
                exif = Image.Exif()
                exif[274], exif[315] = orientation, "Lightx02"
                photo = Image.new("RGB", (5, 3), "red")
                photo.putpixel((0, 0), (0, 255, 0))
                file = Path(tmp, "photo.jpg")
                photo.save(file, exif=exif)
                with Image.open(file) as jpg:
                    reference = np.array(ImageOps.exif_transpose(jpg))
                image, meta, _ = loader.load_image_with_metadata(file.name)
                record = saver.save_images(image, meta)["ui"]["images"][0]
                with Image.open(Path(tmp, record["filename"])) as saved:
                    self.assertEqual(saved.getexif().get(274, 1), 1)
                    self.assertEqual(saved.getexif()[315], "Lightx02")
                    np.testing.assert_array_equal(np.array(ImageOps.exif_transpose(saved)), reference)

    def test_png_gray16_precision_and_color_key_masks(self):
        loader = nodes["ImageMetadataLoader"]()
        with tempfile.TemporaryDirectory() as tmp, patch.object(folder_paths, "input_directory", tmp):
            values = np.array([[0, 256, 32768, 65535]], dtype=np.uint16)
            path = Path(tmp, "key.png")
            Image.fromarray(values).save(path, transparency=32768)
            rgb, _, mask = loader.load_image_with_metadata(path.name)
            torch.testing.assert_close(rgb[0], torch.from_numpy(values.astype(np.float32) / 65535)
                                       .unsqueeze(-1).expand(1, 4, 3), rtol=0, atol=0)
            self.assertEqual(mask.tolist(), [[[0, 0, 1, 0]]])
            for mode, key, opaque in (("RGB", (22, 33, 44), (22, 33, 45)), ("L", 13, 14), ("P", 1, 2)):
                src = Image.new(mode, (2, 1), key)
                if mode == "P":
                    src.putpalette(bytes(range(256)) * 3)
                src.putpixel((1, 0), opaque)
                src.save(path, transparency=key)
                self.assertEqual(loader.load_image_with_metadata(path.name)[2].tolist(), [[[1, 0]]])
            legacy = PngImagePlugin.PngInfo()
            legacy.add_text("transparency", "[10, 20, 30]")
            Image.new("RGB", (4, 3)).save(path, pnginfo=legacy)
            image, meta, mask = loader.load_image_with_metadata(path.name)
            self.assertEqual(image.shape, (1, 3, 4, 3))
            self.assertEqual(meta["transparency"], "[10, 20, 30]")
            self.assertFalse(mask.any())

    def test_rotation_precision_direction_device_and_mask(self):
        crop = nodes["cropImage"]().auto_crop_images
        devices = ["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]
        for device in devices:
            for dtype in (torch.float16, torch.bfloat16, torch.float32, torch.float64):
                values = torch.arange(24, device=device, dtype=dtype).reshape(1, 4, 6) / 47
                rgb = values.unsqueeze(-1).expand(-1, -1, -1, 3)
                for angle in (-90, 90, 180, 23, -37):
                    with self.subTest(device=device, dtype=dtype, angle=angle):
                        image, mask = crop(0, 0, 0, 0, angle, rgb, values)
                        self.assertEqual((image.device, mask.device), (values.device, values.device))
                        self.assertEqual((image.dtype, mask.dtype), (dtype, dtype))
                        self.assertTrue(torch.equal(image, mask.unsqueeze(-1).expand_as(image)))
                        if angle % 90 == 0:
                            self.assertTrue(torch.equal(mask, torch.rot90(values, -int(angle / 90), (1, 2))))
                        else:
                            ids = np.arange(24, dtype=np.uint8).reshape(4, 6)
                            ref = np.array(Image.fromarray(ids).rotate(-angle, expand=True, fillcolor=24))
                            palette = torch.cat((values.flatten(), values.new_ones(1)))
                            expected = palette[torch.tensor(ref, device=device, dtype=torch.long)]
                            self.assertTrue(torch.equal(mask[0], expected))

    def test_prompt_metadata_and_both_workflow_link_formats(self):
        workflow = {"nodes": [
            {"id": 1, "type": "Primitive", "widgets_values": ["sun"]},
            {"id": 2, "type": "CLIPTextEncode", "inputs": [{"type": "STRING", "link": 10}],
             "outputs": [{"links": [11]}]},
            {"id": 3, "type": "CLIPTextEncode", "widgets_values": ["fog"], "outputs": [{"links": [12]}]},
            {"id": 4, "type": "KSampler", "inputs": [{"name": "negative"}, {"name": "positive"}]},
        ]}
        rows = [[10, 1, 0, 2, 0, "STRING"], [11, 2, 0, 4, 1, "CONDITIONING"], [12, 3, 0, 4, 0, "CONDITIONING"]]
        fields = ("id", "origin_id", "origin_slot", "target_id", "target_slot", "type")
        for links in (rows, [dict(zip(fields, row)) for row in rows]):
            workflow["links"] = links
            for data in (workflow, json.dumps(workflow)):
                self.assertEqual(lmm.extract_prompts_from_metadata({"workflow": data}), ("sun", "fog"))
        items = [{"type": "image", "metadata": value} for value in
                 ("unknown metadata", [], json.dumps({"prompt": "seaside"}), {"workflow": "broken", "prompt": "lighthouse"})]
        self.assertEqual(nodes["LMMExtractPromptsNode"]().extract(json.dumps(items)), ("seaside lighthouse", "", ""))

    def test_invalid_lora_does_not_hide_valid_selections(self):
        entries = {"lora_" + str(i): {"on": True, "lora": name, "strength": strength}
                   for i, (name, strength) in enumerate([("one", "0.75"), ("bad", "unknown"), ("last", -0.5)])}
        prompt = {"1": {"class_type": "Power Lora Loader (rgthree)", "inputs": entries},
                  "2": {"inputs": {"model": ["1", 0]}}}
        with patch.object(lora, "_get_or_compute_hash", return_value="HASH"), self.assertLogs(level="WARNING") as logs:
            out = nodes["Loraloadertotext"]().extract(None, "2", prompt)
        self.assertEqual(out, ("one: HASH:0.75,\nlast: HASH:-0.5,",))
        self.assertIn("bad", logs.output[0])

    def test_registered_schemas(self):
        any_type = nodes["PipeHub"].RETURN_TYPES[1]
        self.assertTrue(any_type == "IMAGE")
        self.assertFalse(any_type != "MASK")
        for name, cls in nodes.items():
            with self.subTest(node=name):
                schema = cls.INPUT_TYPES()
                self.assertTrue("required" in schema or "optional" in schema)
                self.assertTrue(callable(getattr(cls, cls.FUNCTION)))

    def test_flux_unpack_noise_guidance_schedules(self):
        from comfy.model_sampling import ModelSamplingDiscrete
        model = Mock()
        model.get_model_object.return_value = ModelSamplingDiscrete()
        conditioning = [[torch.zeros(1, 2, 4), {"original": 1}]]
        for enabled, denoise in ((True, 1.0), (False, 0.5), (True, 0.0)):
            result = nodes["FluxSettingsPipe"]().execute("1536x1536 (1.0)", False,
                width_override=64, height_override=32, flip_orientation=True,
                batch_size=2, model=model, conditioning=conditioning, noise_seed=42,
                guidance=2.0, cfg=3.0, steps=4, apply_guidance_cfg=enabled, denoise=denoise)
            unpacked = nodes["FluxPipeUnpack"]().unpack(result[0])
            self.assertEqual(unpacked[2:4], (32, 64))
            self.assertEqual(unpacked[1]["samples"].shape, (2, 4, 8, 4))
            self.assertEqual(unpacked[5].numel(), 5 if denoise else 0)
            self.assertEqual(unpacked[7:9], (42, 3.0 if enabled else 0.0))
            self.assertEqual(unpacked[9][0][1].get("guidance"), 2.0 if enabled else None)
            self.assertNotIn("guidance", conditioning[0][1])
            latent = dict(unpacked[1], batch_index=[3, 3])
            a = unpacked[6].generate_noise(latent)
            self.assertTrue(torch.equal(a[0], a[1]))
            self.assertTrue(torch.equal(a, unpacked[6].generate_noise(latent)))
        self.assertEqual(nodes["FluxPipeUnpack"]().unpack({})[1]["samples"].shape, (1, 4, 64, 64))

    def test_preview_colors_transparency_padding_and_rotation(self):
        rgb = torch.zeros(2, 5, 6, 3)
        mask = torch.tensor([[255, 0]], dtype=torch.uint8)
        preview = nodes["PreviewMask"]()
        colors = {"Black": [0, 0, 0], "White": [1, 1, 1], "Gray": [0.5]*3,
                  "Red": [1, 0, 0], "Green": [0, 1, 0], "Blue": [0, 0, 1]}
        with patch.object(preview, "save_images", side_effect=lambda image, *args: image):
            for mode, color in colors.items():
                for invert in (True, False):
                    out = preview.execute(invert, mode, rgb, mask)
                    self.assertEqual(out[1, 0, int(not invert)].tolist(), color)
            self.assertEqual(preview.execute(False, "mask", rgb, mask).shape, (1, 5, 6, 3))
            self.assertEqual(preview.execute(False, "none", rgb, mask)[1, 0, 0, 3], 1)
            self.assertTrue(torch.equal(preview.execute(False, "image", rgb, mask), rgb))
        crop = nodes["cropImage"]().auto_crop_images
        for angle in (-90, 90, 180):
            frame = rgb.clone()
            frame[:, 1, 2] = 1
            image, alpha = crop(0, 0, 0, 0, angle, frame, frame[0, :, :, 0])
            self.assertTrue(torch.equal(image[0, :, :, 0], alpha[0]))
        self.assertEqual(crop(0, 0, 0, 0, 0), (None, None))
        with self.assertRaises(ValueError):
            crop(5, 0, 0, 0, 0, rgb)

    def test_prompt_formats_files_gallery_and_rgthree(self):
        params = "forêt <lora:wood:0.6>\nNegative prompt: bruit\nSteps: 12"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "forest.png")
            png = PngImagePlugin.PngInfo()
            png.add_text("parameters", params)
            Image.new("RGB", (4, 5)).save(path, pnginfo=png)
            items = [{"type": "image", "path": str(path)}, {"type": "image", "metadata": {"parameters": params}}]
            pos, neg, info = nodes["LMMExtractPromptsNode"]().extract(json.dumps(items))
            self.assertEqual((pos, neg), ("forêt forêt", "bruit bruit"))
            self.assertEqual(json.loads(info), ["<lora:wood:0.6>\nSteps: 12"] * 2)
            self.assertEqual(lmm.extract_prompts_from_metadata({"workflow": '{"positive":"cat","negative":"dust"}'}), ("cat","dust"))
            gallery = Path(tmp, "gallery")
            gallery.mkdir()
            (gallery / lora.METADATA_FILENAME).write_text('{"wood":{"hash":"adef0123456789"}}')
            cfg = {"on": True, "lora": "wood.safetensors", "strength": 0.65}
            rg = {"class_type": "Power Lora Loader (rgthree)", "inputs": {"lora_1": cfg}}
            gal = {"class_type": "LocalLoraGallery", "inputs": {"selection_data": json.dumps([cfg, dict(cfg,on=False)])}}
            with patch.object(lora.folder_paths, "get_full_path", return_value=None), \
                    patch.object(lora.folder_paths, "get_filename_list", return_value=[]), \
                    patch.object(lora.folder_paths, "get_folder_paths", return_value=[tmp]):
                for loader in (rg, gal):
                    prompt = {"1": loader, "2": {"inputs":{"model":["1",0]}}, "3": {"inputs":{"model":["2",0]}}}
                    self.assertEqual(nodes["Loraloadertotext"]().extract(None,"3",prompt), ("wood: ADEF012345:0.65,",))
            self.assertNotEqual(lora.Loraloadertotext.IS_CHANGED(), lora.Loraloadertotext.IS_CHANGED())

    def test_animated_image_batch_and_filename_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "frames.gif")
            Image.new("RGB", (4, 3), "red").save(path, save_all=True,
                append_images=[Image.new("RGB", (4, 3), "blue")], duration=100)
            loader = nodes["ImageMetadataLoader"]()
            with patch.object(folder_paths, "input_directory", tmp):
                self.assertIs(loader.VALIDATE_INPUTS("frames.gif"), True)
                self.assertIsInstance(loader.VALIDATE_INPUTS("absent.png"), str)
                batch, _, masks = loader.load_image_with_metadata("frames.gif")
            self.assertEqual(batch.shape, (2, 3, 4, 3))
            self.assertEqual(masks.shape[0], 2)
            saver = nodes["ImageMetadataSaver"]()
            saver.output_dir = tmp
            prefix = "%datetime:full%_%time:HH-mm-ss%_%time:HH%_%time:mm%_%time:ss%_%batch_num%"
            subdir = "%date:yyyy-MM-dd%/%date:yyyy-MM%/%date:yyyy%/%date:MM%/%date:dd%"
            results = saver.save_images(batch, {"example": {"a": 1}}, prefix, subdir)["ui"]["images"]
            for record, rgb in zip(results, [(255, 0, 0), (0, 0, 255)], strict=True):
                file = Path(tmp, record["subfolder"], record["filename"])
                self.assertNotIn("%", str(file))
                with Image.open(file) as frame:
                    self.assertEqual(frame.getpixel((0, 0)), rgb)
                    self.assertEqual(json.loads(frame.info["example"]), {"a": 1})

    def test_preset_routes_and_legacy_migration(self):
        from aiohttp import web
        from server import PromptServer
        from types import SimpleNamespace
        # Register handlers against an isolated router, without binding a server socket.
        with tempfile.TemporaryDirectory() as tmp, patch.object(PromptServer, "instance", SimpleNamespace(routes=web.RouteTableDef()), create=True):
            source = Path(tmp, "flux.py")
            shutil.copyfile(flux.__file__, source)
            spec = importlib.util.spec_from_file_location(PACK.name + "._audit_flux", source)
            handlers = importlib.util.module_from_spec(spec)
            # The module also performs preset discovery on import. Isolate that initialization.
            spec.loader.exec_module(handlers)
            root = Path(handlers.PRESET_DIR)
            Path(handlers.LEGACY_FILE).write_text('{"legacy":{"steps":7}}', encoding="utf-8")
            handlers._migrate_legacy_file_if_any()
            def invoke(handler, payload=None):
                async def body(): return payload
                coro = handler(SimpleNamespace(json=body))
                with self.assertRaises(StopIteration) as done:
                    coro.send(None)
                response = done.exception.value
                return response.status, json.loads(response.body)
            self.assertEqual(invoke(handlers.flux_list_presets)[1]["presets"][0]["name"], "legacy")
            self.assertEqual(invoke(handlers.flux_save_preset, {"name":"demo","payload":{"steps":11}})[0], 200)
            self.assertEqual(invoke(handlers.flux_save_preset, {"name":"demo","payload":[]})[0], 400)
            self.assertEqual(invoke(handlers.flux_rename_preset, {"old":"demo","new":"legacy"})[0], 409)
            self.assertEqual(invoke(handlers.flux_rename_preset, {"old":"demo","new":"new"})[0], 200)
            self.assertEqual(invoke(handlers.flux_rename_preset, {"old":"demo","new":"other"})[0], 404)
            self.assertEqual(invoke(handlers.flux_delete_preset, {"name":"new"})[0], 200)
            self.assertEqual([p.stem for p in root.glob("*.json")], ["legacy"])
