"""Run with the ComfyUI Python environment: python -m unittest discover -s tests."""
import asyncio
import copy
import hashlib
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image, PngImagePlugin
import torch

PACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACK.parent.parent))
sys.path.insert(0, str(PACK.parent))
from comfy.cli_args import args
args.cpu = True
nodes = importlib.import_module(PACK.name).NODE_CLASS_MAPPINGS
flux = importlib.import_module(f"{PACK.name}.Flux_Settings_Pipe")
lora = importlib.import_module(f"{PACK.name}.Loraloadertotext")
lmm = importlib.import_module(f"{PACK.name}.LMMExtractPromptsNode")


class NodeRegressionTests(unittest.TestCase):
    def test_registration_and_mixed_pipes(self):
        self.assertEqual(len(nodes), 17)
        hub = nodes["PipeHub"]()
        marker = torch.ones(2)
        for size in (5, 10, 20, 30, 40):
            fixed = nodes[f"Pipe_{size}CH_Any"]()
            self.assertEqual(len(fixed.INPUT_TYPES()["optional"]), size + 1)
            raw = fixed.execute(any1=marker, any2=0, **{f"any{size}": 42})[0]
            routed = hub.route(raw, in2=False)
            self.assertIs(routed[1], marker)
            self.assertIs(routed[2], False)
            self.assertIs(fixed.execute(routed[0])[1], marker)
            if size <= 30:
                self.assertEqual(routed[size], 42)
            self.assertEqual(fixed.execute(raw)[size], 42)
        self.assertEqual(hub.route({"slot30": "legacy"})[30], "legacy")

    def test_pipe_universal_stable_channels(self):
        universal = nodes["Lightx02PipeUniversal"]
        schema = universal.GET_SCHEMA()
        self.assertEqual([slot.id for slot in schema.inputs], ["pipe_in", *(f"in{i}" for i in range(1, 51))])
        self.assertTrue(all(slot.optional for slot in schema.inputs))
        self.assertEqual([slot.id for slot in schema.outputs], ["pipe", *(f"out{i}" for i in range(1, 51))])
        markers = [object() for _ in range(50)]
        for missing in range(1, 51):
            wired = {f"in{i}": value for i, value in enumerate(markers, 1) if i != missing}
            result = universal.execute(**wired).result
            expected = markers.copy()
            expected[missing - 1] = None
            self.assertEqual(result, (expected, *expected))
            self.assertEqual(universal.execute(result[0], **{f"in{missing}": markers[missing - 1]}).result,
                             (markers, *markers))
        fixed = nodes["Pipe_10CH_Any"]().execute(any7=7, any8=8)[0]
        result = universal.execute(fixed, in7=False, in50=0).result
        self.assertIs(result[7], False)
        self.assertEqual(result[8], 8)
        self.assertEqual(result[50], 0)
        self.assertEqual(nodes["PipeHub"]().route(result[0])[8], 8)

    def test_crop_and_mask_batches(self):
        image = torch.rand(2, 1, 8, 3)
        mask = torch.ones(1, 1, 8)
        crop = nodes["cropImage"]().auto_crop_images
        out, m = crop(0, 0, 1, 1, 0, image, mask)
        self.assertTrue(torch.equal(out, image[:, :, 1:-1]))
        self.assertEqual(m.shape, (1, 1, 6))
        self.assertEqual(crop(0, 0, 0, 0, 90, image, mask)[0].shape, (2, 8, 1, 3))
        preview = nodes["PreviewMask"]()
        with patch.object(preview, "save_images", side_effect=lambda img, *args: img):
            for mode in ("none", "image", "mask", "Gray"):
                out = preview.execute(False, mode, image, mask)
                self.assertEqual(out.shape[0], 1 if mode == "mask" else 2)
                if mode == "none":
                    self.assertTrue(torch.equal(out[..., 3], mask.expand(2, -1, -1)))

    def test_loader_changes_and_metadata_round_trip(self):
        import folder_paths
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "input.png")
            loader = nodes["ImageMetadataLoader"]()
            saver = nodes["ImageMetadataSaver"]()
            saver.output_dir = tmp
            with patch.object(folder_paths, "get_annotated_filepath", return_value=str(src)):
                image = Image.new("RGB", (4, 4), "red")
                image.save(src)
                previous = loader.IS_CHANGED(src.name)
                png = PngImagePlugin.PngInfo()
                png.add_text("parameters", "prompt")
                image.save(src, pnginfo=png, icc_profile=b"test profile")
                self.assertNotEqual(loader.IS_CHANGED(src.name), previous)
                batch, meta, _ = loader.load_image_with_metadata(src.name)
                item = saver.save_images(batch, meta, "set/look", "day")["ui"]["images"][0]
                self.assertEqual(Path(item["subfolder"]), Path("day/set"))
                with Image.open(Path(tmp, item["subfolder"], item["filename"])) as result:
                    self.assertEqual(result.info["icc_profile"], b"test profile")
                    self.assertEqual(result.info["parameters"], "prompt")

    def test_cached_workflow_reads_replaced_png_through_mixed_pipes(self):
        import execution
        import folder_paths
        import nodes as core

        graph = {
            "1": {"class_type": "ImageMetadataLoader", "inputs": {"image": "input.png"}},
            "2": {"class_type": "Pipe_5CH_Any", "inputs": {"any1": ["1", 0]}},
            "3": {"class_type": "PipeHub", "inputs": {"pipe_in": ["2", 0]}},
            "4": {"class_type": "Pipe_40CH_Any", "inputs": {"pipe": ["3", 0]}},
            "5": {"class_type": "ImageMetadataSaver", "inputs": {
                "images": ["4", 1], "subdirectory_name": "day", "filename_prefix": "set/old"}},
        }
        with tempfile.TemporaryDirectory() as tmp, patch.dict(core.NODE_CLASS_MAPPINGS, nodes), \
                patch.object(folder_paths, "input_directory", tmp), patch.object(folder_paths, "output_directory", tmp):
            engine = execution.PromptExecutor(Mock(), cache_type=execution.CacheType.CLASSIC, cache_args={"ram": 0, "ram_inactive": 0})
            for name, color in (("red", (255, 0, 0)), ("blue", (0, 0, 255))):
                Image.new("RGB", (4, 4), color).save(Path(tmp, "input.png"))
                prompt = copy.deepcopy(graph)
                prompt["5"]["inputs"]["filename_prefix"] = "set/" + name
                valid, error, outputs, _ = asyncio.run(execution.validate_prompt(name, prompt, None))
                self.assertTrue(valid, error)
                engine.execute(prompt, name, execute_outputs=outputs)
                self.assertTrue(engine.success, engine.status_messages)
                with Image.open(next(Path(tmp, "day/set").glob(name + "*.png"))) as image:
                    self.assertEqual(image.getpixel((0, 0)), color)

    def test_resolution_tables_and_effective_size(self):
        tables = importlib.import_module(f"{PACK.name}._resolutions").RESOLUTIONS
        universal = nodes["UniversalLatentSettings"]()
        allowed = universal.INPUT_TYPES()["required"]["resolution"][0]
        self.assertEqual(len(tables), 5)
        for family, options in tables.items():
            self.assertTrue(set(options).issubset(allowed))
            latent, w, h = universal.build(model_resolution=family, resolution=options[0],
                                           width_override=513, height_override=65)
            self.assertEqual((w, h), (512, 64))
            self.assertEqual(latent["samples"].shape[-2:], (8, 64))
        for cls in ("FluxSettingsPipe", "LatentSettings"):
            inputs = nodes[cls].INPUT_TYPES()["required"]
            for family in ("FLUX", "SDXL"):
                self.assertEqual(inputs["resolution_" + family.lower()][0], tables[family])
        flux_result = nodes["FluxSettingsPipe"]().execute(tables["FLUX"][0], width_override=513, height_override=65)
        self.assertEqual(flux_result[2:4], (512, 64))
        self.assertEqual(nodes["LatentSettings"]().build(width_override=513, height_override=65)[1:], (512, 64))

    def test_preset_rename_and_write(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(flux, "PRESET_DIR", tmp):
            flux._save_preset("Night", {"steps": 17})
            flux._rename_preset("Night", "night")
            flux._save_preset("Day", {"steps": 2})
            with self.assertRaises(FileExistsError):
                flux._rename_preset("night", "Day")
            with self.assertRaises(TypeError):
                flux._save_preset("night", {"bad": object()})
            items = {p["name"]: p["payload"] for p in flux._list_presets()}
            self.assertEqual(items, {"night": {"steps": 17}, "Day": {"steps": 2}})

    def test_lora_hash_changes_with_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "model.safetensors")
            with patch.object(lora.folder_paths, "get_full_path", return_value=str(path)):
                for value in (b"first", b"second"):
                    path.write_bytes(value)
                    actual = lora._get_or_compute_hash(path.name)
                    self.assertEqual(actual, hashlib.sha256(value).hexdigest()[:10].upper())

    def test_untitled_sampler_inputs(self):
        def encoder(idx, value, link):
            return {"id": idx, "type": "CLIPTextEncode", "widgets_values": [value],
                    "inputs": [{"name": "text", "type": "STRING", "link": None}],
                    "outputs": [{"links": [link]}, {"links": None}]}
        workflow = {"nodes": [encoder(1, "sun", 10), encoder(2, "fog", 11),
                              {"id": 3, "type": "KSampler", "inputs": [{"name": "negative"}, {"name": "positive"}]}],
                    "links": [[10, 1, 0, 3, 1, "CONDITIONING"], [11, 2, 0, 3, 0, "CONDITIONING"]]}
        self.assertEqual(lmm.extract_prompts_from_metadata({"workflow": json.dumps(workflow)}), ("sun", "fog"))
