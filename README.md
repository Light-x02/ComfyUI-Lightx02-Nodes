⭐ **Give a star, it shines and keeps us motivated! ✨**

# ComfyUI-Lightx02-Nodes

![ComfyUI](https://img.shields.io/badge/ComfyUI-custom%20nodes-5a67d8)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/status-active-brightgreen)

**Description**: Custom nodes for ComfyUI by Light-x02. Optimize and simplify workflows, adding utilities, samplers, schedulers and various tools (Flux, images, etc.) to enrich and extend ComfyUI’s capabilities.

This repository brings together several custom nodes developed to make ComfyUI more powerful and modular.

---

## 🌐 Links & Support
- ☕ **Ko-fi** → [https://ko-fi.com/light_x02](https://ko-fi.com/light_x02)  
- 🖼️ **Civitai** → [https://civitai.com/user/Light_x02](https://civitai.com/user/Light_x02)  
- 📷 **Facebook** → [https://www.facebook.com/Unrealeterna](https://www.facebook.com/Unrealeterna)

---

## 🧩 Installation

### Method 1: Install via ComfyUI Manager

2. Go to the **Custom Nodes** section in the interface.
3. Search for **"ComfyUI-Lightx02-Nodes"** and install it directly from the ComfyUI Manager.
4. **Restart ComfyUI**  
   Restart ComfyUI to load the node.

### Method 2: Clone the Repository
1. Open a terminal or command prompt.
2. Run the following command to clone the repository:
   ```bash
   git clone https://github.com/Light-x02/ComfyUI-Lightx02-Nodes.git
   ```
3. **Restart ComfyUI**  
   Once the files are in place, restart ComfyUI to load the node.

---

## Compatibility
Compatible with the extension [ComfyUI-ImageMetadataExtension](https://github.com/edelvarden/ComfyUI-ImageMetadataExtension). This integration ensures metadata compatibility with **Civitai**, allowing details such as sampler, steps, guidance, prompt, and seed to be correctly captured and displayed on the Civitai platform.

---

<details>
<summary>CHANGELOG</summary>

#### Changelog

##### 1.3.0 · December 3, 2026

**Added**

- 🔗 **Pipe Universal** starts with four channel inputs and three outputs. Connecting input 4 reveals output 4 and input 5. It grows to 50 channels and keeps later wires in place when you disconnect a middle channel.
- A [Z-Image Turbo example workflow](workflows/Z-Image_Turbo_Pipe_WiFi.json) shows three ways to send a pipe wirelessly with KJNodes Set/Get, including a Set and Get inside a subgraph. A wired branch provides a reference.

**Changed**

- Fixed-size Pipes, Pipe Hub and Pipe Universal can share a bundle. Connecting a local input replaces that channel’s incoming value. Disconnecting it restores the upstream value.
- Pipe sockets inherit their labels and colors through chained Pipes in Nodes 2.0. An `IMAGE` channel stays blue in the default theme on both sides of the receiving Pipe.
- Crop Image keeps images and masks on their original device and preserves their precision when rotating. Quarter turns preserve every pixel exactly.

**Fixed**

- Restored channel positions when loading older Pipe Hub workflows with gaps. Disconnecting channel 7 leaves a connected channel 8 in place.
- Fixed preset rename collisions and prevented an unreadable preset file from being overwritten. Latent settings now report the dimensions used to create the latent.
- Fixed double rotation on EXIF-oriented photos, lost midtones in 16-bit grayscale PNGs and missing masks in PNGs with a transparent color. Replacing an input image under the same filename now refreshes the loader’s cache.
- Fixed prompt extraction for workflows with either link format and for plain-text prompts. One invalid LoRA weight no longer hides the remaining selections. Preview Mask can apply a single mask to a batch of images.

##### Earlier updates

- **2025-12-16 — Fixed**: 🧱 Universal Latent Settings (FLUX / SDXL / Z-image): After switching workflows and coming back, the node could generate at **1536×1536** even if another resolution was displayed. The selected resolution is now always applied correctly.

</details>

---

## 🧩 Custom Nodes

<details>
<summary>⚙️ Flux/SDXL Settings Pipe & 📤 Settings Pipe Unpack</summary>

### ComfyUI — ⚙️ Flux/SDXL Settings Pipe & 📤 Settings Pipe Unpack

> These two nodes are designed to simplify **Flux** and **SDXL** workflows: a single node to configure resolution and sampling parameters, and a second node to unpack fields from the **pipe**.

---

### ⚙️ Flux/SDXL Settings Pipe

#### Description
Central node that **prepares settings** for **Flux** *or* **SDXL**. It offers two lists of model-specific resolutions (Flux vs SDXL) and a **switch** (`mode_resolution`) to toggle between them. It computes and outputs a **pipe** (structured object) containing everything needed for proper sampling, along with individual outputs (latent, width/height, sampler, sigmas, etc.).

#### Main Features
- **Flux/SDXL switchable mode** (`mode_resolution`) with **resolutions adapted** to each model family.
- **Preset resolutions** + **overrides** (`width_override`, `height_override`) and **flip orientation** (swap W/H) for faster setup.
- **Sampler & Scheduler**: select from ComfyUI’s official samplers and schedulers.
- **Steps & Denoise**: fine control over iteration count and denoising strength.
- **Guidance & CFG**: manage guidance (written into conditioning) and expose a dedicated **CFG**.
- **Seed & Noise**: generates a reusable **custom noise generator** and exposes the **seed**.
- **Colored Section Headers**: section titles in the node are **clickable**; you can change their background color.  
  - Colors are **saved locally** in your web browser (via localStorage).  
  - Each header keeps its chosen color between ComfyUI sessions.  
- **Pipe Output**: returns a full **FLUX_PIPE**, ideal for keeping workflows **clean and modular**.

#### Example Usage
1. Place **⚙️ Flux/SDXL Settings Pipe** and select **Flux** or **SDXL** using `mode_resolution`.
2. Choose `sampler_name`, `scheduler`, `steps`, `denoise`. Adjust `guidance` or `cfg` as needed.
3. Click on the **colored section headers** to adjust their background color if desired (saved in your browser).
4. Connect the **`pipe`** output to **📤 Settings Pipe Unpack** (to access clean individual outputs).


---

### 📤 Settings Pipe Unpack

#### Description
Unpacks a **FLUX_PIPE** to retrieve **all useful outputs** without cluttering the workflow. The first PIPE output allows you to **extend** the chain from the same object if needed (best practice to keep the graph clean and modular).

#### Why Use It?
- **Centralize**: a single cable from the main node to the unpack → fewer wires everywhere.
- **Extendable**: keeps `pipe` as the first output to chain other compatible nodes.
- **Readable**: results in cleaner, more maintainable workflows.

---

### Presets — Management and Best Practices

These nodes include a **preset system** (UI button **Manage presets**) that lets you **save/load** the state of the **⚙️ Flux/SDXL Settings Pipe** node.

#### What Gets Saved
- The **main widget values** of the node (resolution, Flux/SDXL mode, steps, denoise, sampler, scheduler, guidance, cfg, etc.).
- Purely **UI elements** (colored headers, management button) are **not** saved.

#### Available Operations
- **Apply to node**: apply the selected preset to the current node.
- **Save (overwrite)**: overwrite the selected preset with the node’s current values.
- **Save As…**: create a **new preset**.
- **Rename…**: rename a preset.
- **Delete**: remove a preset.
- **Export / Import**: exchange presets via JSON files.

#### Where Are Presets Stored?
- One **JSON file per preset** in the extension’s `presets/` subfolder.

---

### Compatibility
- Compatible with **Flux** and **SDXL** (resolution lists designed for each model family).
- The **pipe** is designed to remain **stable and extendable**, preventing cable clutter.

---

### Example Workflow

![Flux/SDXL Workflow 1](assets/221814.png) ![Flux/SDXL Workflow 2](assets/221924.png)

</details>

---

<details>
<summary>🧱 Universal Latent Settings (FLUX / SDXL / Z-image)</summary>

### 🧱 Universal Latent Settings (FLUX / SDXL / Z-image)

![Universal Latent Settings](assets/13867634.png)

#### Description
A single **latent-only** node that generates an **empty LATENT** at the correct size, with a clean UI designed to quickly switch between **FLUX**, **SDXL**, and the new **Z-image** resolution sets.

The resolution list is dynamic thanks to JavaScript:
- The **Model resolution** dropdown lets you choose the model family.
- The **Resolution** dropdown updates instantly with the matching list.

---

#### Inputs
- **model_resolution**: `FLUX`, `SDXL`, `Z-image (1024)`, `Z-image (1280)`, `Z-image (1536)`
- **resolution**: list dynamically filtered according to the selected model
- **flip_orientation**: swaps width/height
- **batch_size**: latent batch size
- **width_override / height_override**: optional manual override (takes priority over the selected resolution)

---

#### Outputs
- **LATENT**
- **width**
- **height**

---

#### Notes
- The dynamic UI is handled by the script located in the extension’s `js/` folder.

</details>

---

<details>
<summary>⚙️ Node Presets Universal</summary>

# Node Presets Universal

## Description
**Node Presets Universal** is a **ComfyUI extension** that allows you to **save, load, rename, delete, export, and import presets** for **any node** directly via the **right-click context menu**.  

Unlike node-specific preset systems, this extension is **universal**: it works on almost all nodes without requiring code modifications.

⚠️ **Limitation**: Some nodes that rely heavily on JavaScript for dynamic UI (e.g., *Power Lora Loader*) may not be fully compatible.

---

## Features

### Context Menu Integration
- Adds a **"Presets" submenu** to **all nodes** in ComfyUI.
- Accessed by right-clicking a node → **Presets**.

### Preset Management
- **Save Preset…**: Save the current widget values of the node as a preset.
- **Load Preset…**: Load a previously saved preset into the node.
- **Delete Preset…**: Permanently delete a saved preset.
- **Manage…**: Open a **dedicated management dialog** with advanced options.

### Manage Dialog
A lightweight UI that lets you:
- **Apply to node**: Load the selected preset onto the node.
- **Save (overwrite)**: Overwrite the current preset with the node’s values.
- **Save As…**: Save the current configuration under a new preset name.
- **Rename…**: Rename a preset without losing its values.
- **Delete**: Remove the selected preset.
- **Export (selected)**: Export one preset to JSON.
- **Export (all)**: Export all presets of a node type to JSON.
- **Import**: Import presets from JSON files.

### Storage System
- **One file per node type**: presets are stored per node type in a `.json` file.
- **Location**: stored under `ComfyUI\User\default\preset_nodes`.
- Presets are saved differently depending on ComfyUI’s storage mode:
  - **Server mode** → stored via API.
  - **Local mode** → stored in browser localStorage.

### Current Preset Tracking
- The currently applied preset name is stored per node ID in localStorage.
- This is **cosmetic**: it helps you remember which preset was last used.

---

## Example Workflow

1. Right-click on any node → **Presets → Save preset…**.  
2. Give it a name (e.g., *High Quality Sampling*).  
3. Later, right-click the node → **Presets → Load preset… → High Quality Sampling**.  
4. Use **Manage…** for advanced actions like renaming, exporting, or batch importing presets.

---

## Limitations
- Some JavaScript-based nodes with dynamic UIs (e.g. *Power Lora Loader*) may not correctly serialize/restore all widget values.  
- Only widgets with standard serializable values (combo, int, float, text, checkbox, etc.) are supported. Buttons, separators, and UI-only widgets are ignored.  

</details>

---

<details>
<summary>🎨 Link Colors (I/O)</summary>

# 🎨 Link Colors (I/O) — Quick Explanation

## What does it do?

This extension colors the **workflow links** based on the **type of the output** and **input**, then falls back to ComfyUI’s default color if nothing is defined. The rendering remains faithful to the ComfyUI/LiteGraph color palette.

---

## How the color is chosen

Order of resolution (from most specific to most generic):

1. **Color of the output type** (global mapping `LGraphCanvas.link_type_colors`).
2. **Color of the input type** (same mapping).
3. **Color provided by the renderer** (`renderLink`, if present) as a fallback.
4. **`LiteGraph.LINK_COLOR`**: default color (green) if nothing else is found.

> Note: “generic” types (`*`, `ANY`, etc.) are not blended; the most specific available color is preferred.

---

## Why this extension?

In some graphs, the link color stayed stuck with the **default color** when the path passed through “generic” nodes (e.g. **Reroute**, **Any Switch**/**Any**), even if the actual source was a specific type (e.g. **VAE**). This extension fixes that by evaluating the **actual output and input** of each link, **prioritizing specific types**, and avoiding mixing with generic ones. This way, the link correctly inherits a **color consistent with its real type** instead of staying on the fallback.

---

## Turning link colors on or off

Use **Lightx02** in the canvas context menu or the **Color links by input and output type** setting. When disabled, link colors follow the renderer’s default behavior.

> The state is saved in `localStorage` (`linkcolors_enabled`) and persists between sessions.

---

## Summary

- **Respects** the global ComfyUI palette (including the **default green**).
- **I/O-aware**: considers both input and output types.
- **Reversible**: toggle that **restores native behavior** when disabled.
- **Persistent**: your preference is automatically saved.

---

### Example Before/After

[🎥 Watch the demo on YouTube](https://www.youtube.com/watch?v=_RBKrX7o9zQ)

</details>

---

<details>
<summary>📝 ComfyUI Image Metadata Nodes</summary>

### ComfyUI Image Metadata Nodes

**Version**: 1.1.0

#### Description
Use these nodes to carry generation text, ICC profiles and EXIF metadata through image operations such as upscaling.

#### How It Works
- **Image Metadata Loader** applies EXIF orientation once, preserves 16-bit grayscale values in the image tensor and exposes alpha or PNG color-key transparency through its `MASK` output.
- **Image Metadata Saver** writes an 8-bit PNG with the supplied metadata.

Connect the loader’s `METADATA` output to the saver’s `METADATA` input to preserve metadata across transformations.

#### Features
- **Supported formats**: PNG (metadata embedded).  
- **Optional Mask Output** from the loader.  
- **Dynamic metadata management** for complex workflows.  
- **Advanced compatibility**: metadata correctly embedded in the final PNG file.  
- **Dynamic pathing** with date/time placeholders.

#### Supported Prefixes
| Placeholder         | Description              | Scope                |
|---------------------|--------------------------|----------------------|
| `%date:yyyy%`       | Year (e.g. 2025)         | ✅ Filename / Subdir |
| `%date:yy%`         | Year short (e.g. 25)     | ✅ Filename / Subdir |
| `%date:MM%`         | Month (01–12)            | ✅ Filename / Subdir |
| `%date:dd%`         | Day (01–31)              | ✅ Filename / Subdir |
| `%date:yyyy-MM%`    | Year-Month               | ✅ Filename / Subdir |
| `%date:yyyy-MM-dd%` | Full Date                | ✅ Filename / Subdir |
| `%time:HH%`         | Hour (24h)               | ✅ Filename / Subdir |
| `%time:mm%`         | Minute                   | ✅ Filename / Subdir |
| `%time:ss%`         | Second                   | ✅ Filename / Subdir |
| `%time:HH-mm-ss%`   | Full Time                | ✅ Filename / Subdir |
| `%datetime:full%`   | Full datetime            | ✅ Filename only ⚠️  |

> ⚠️ `%datetime:full%` is **not allowed** in `subdirectory_name`.

#### Usage

**Image Metadata Loader**  
- **Outputs**:  
  - `IMAGE`: The loaded image.  
  - `METADATA`: The raw metadata.  
  - `MASK`: Optional mask output.

**Image Metadata Saver**  
- **Inputs**:  
  - `IMAGE`: The image to save.  
  - `METADATA`: The metadata to include (optional).  
- **Options**:  
  - **Filename Prefix** (e.g., `%date:yyyy-MM-dd%`).  
  - **Subdirectory Name** (can be dynamically generated).

#### Example Workflow
1. Load image & metadata with **Image Metadata Loader**.  
2. Process image (e.g., upscale).  
3. Connect `METADATA` (loader) → `METADATA` (saver).  
4. Save with **Image Metadata Saver**.

![Metadata Workflow Example](assets/ComfyUI-Image-Metadata-Nodes.png)

#### Additional Notes
For txt2img metadata in PNG, I use **ComfyUI-ImageMetadataExtension**:  
<https://github.com/edelvarden/ComfyUI-ImageMetadataExtension>

#### Contribution
Issues/PRs welcome:  
<https://github.com/Light-x02/ComfyUI-Image-Metadata-Nodes>

</details>

---

<details>
<summary>✂️ Crop Image</summary>

### Crop Image

`CropImage` is a **ComfyUI** node to crop an image (and optionally its mask) using **pixel values**.

#### Features
- Crop from all 4 sides: `crop_top`, `crop_bottom`, `crop_left`, `crop_right`  
- Values are given directly in **pixels**  
- Supports images and masks  
- Clockwise **rotation** preserves the image and mask dtype and device, with white fill (1 for normalized masks)
- No automatic resizing → output keeps the exact cropped size  

#### Parameters
- **crop_top**: pixels to crop from the top  
- **crop_bottom**: pixels to crop from the bottom  
- **crop_left**: pixels to crop from the left  
- **crop_right**: pixels to crop from the right  
- **rotation**: rotation angle in degrees (clockwise), with expansion and white fill

#### Returns
- **image**: the cropped (and rotated) image  
- **mask**: the cropped mask (if provided)

#### Example usage
Crop an image of 2600×1104 to keep only the area `x=1352, y=136, width=1248, height=832`:  
- `crop_left = 1352`  
- `crop_right = 0`  
- `crop_top = 136`  
- `crop_bottom = 136`  

Output will be **1248×832**.

---

✦ Category: `lightx02`  
✦ Display name in ComfyUI: **Crop Image**

![Node preview](assets/CropImage.png)

</details>

---

<details>
<summary>🔗 Pipe 5–40 CH Any</summary>

### 🔗 Pipe 5–40 CH Any

![Pipe 5–40 CH Any](assets/43876789.png)

#### Description
These five **Pipe** nodes are designed to carry and propagate **any type of data** through a workflow using a single, clean connection.

They are ideal for keeping graphs readable by grouping multiple signals into one structure, then forwarding everything downstream via the **`pipe` output**.

They are also **compatible with Subgraphs**, making them useful for modular workflows where you want to pass a whole “bundle” of data across graph boundaries.

---

#### Nodes Included
- **Pipe 5 CH Any**
- **Pipe 10 CH Any**
- **Pipe 20 CH Any**
- **Pipe 30 CH Any**
- **Pipe 40 CH Any**

---

#### How It Works
- Each node provides:
  - one main **`pipe`** input and output (to propagate the bundle),
  - multiple **`any`** channels (5 / 10 / 20 / 30 / 40) to carry any data type (`IMAGE`, `LATENT`, `MODEL`, `VAE`, `MASK`, `CONDITIONING`, etc.).
- You can:
  - inject data into any channel,
  - forward everything through **`pipe`**,
  - retrieve the same channels later in the workflow by connecting another Pipe node.

---

#### Why Use It?
- Cleaner workflows: fewer long cables crossing the graph.
- Easier modularity: bundle data once, reuse it anywhere.
- Subgraph-friendly: pass a single connection in and out of Subgraphs while keeping all signals intact.

</details>

---

<details>
<summary>🔗 Pipe Universal</summary>

### 🔗 Pipe Universal

#### How It Works

Start with the `pipe_in` and `pipe` sockets plus four channel inputs and three channel outputs. Connect input 4 to reveal output 4 and a spare input 5. The node grows this way up to 50 channels.

An incoming pipe supplies values for its numbered channels. A cable plugged directly into input 7 overrides channel 7. Unplug it to use the incoming value again. Channel 8 and its connections stay in place throughout.

</details>

---

<details>
<summary>🔗 Pipe Hub</summary>

# 🔗 Pipe Hub

Video: ![🔗 Pipe Hub](assets/040025.mp4)
![🔗 Pipe Hub](assets/041034.png)

## 🧩 Description

The **🔗 Pipe Hub** is a universal node designed to **carry and merge any type of data** within ComfyUI.\
It acts as an **intelligent multiplexer**, capable of linking multiple data streams — `IMAGE`, `MASK`, `LATENT`, `VAE`, `MODEL`, etc. — inside a single, unified “pipe.”\
It helps to **keep workflows clean and readable**, avoiding messy wires crossing the workspace by grouping everything into a single organized flow.

Both **inputs and outputs** of the Pipe Hub accept any connection type (`AnyType("*")`).\
This allows you to freely connect heterogeneous nodes without worrying about data types.

---

#### Channels and the Fix Button

`pipe_in` receives the upstream bundle and `pipe` forwards it. Pipe Hub exposes up to 30 numbered input/output pairs. Disconnecting a middle input leaves its channel available and keeps later connections on their original numbers. Only unused trailing pairs are removed.

Names and socket colors refresh automatically when you rewire a Pipe. Use **Fix** to refresh the labels and layout manually.

#### Wireless Pipes and Subgraphs

Use a KJNodes **Set** to name a pipe and a **Get** to receive it in the same graph or inside a subgraph. You can also pass a pipe through a subgraph input and use Set/Get entirely inside that subgraph. To send a pipe back to the parent graph, expose a subgraph output of type `pipe`.

The Z-Image Turbo example requires KJNodes, the Z-Image Turbo model, Qwen3 4B and a compatible VAE. Select your installed files in the three loaders before running it.

[Example workflow](workflows/Z-Image_Turbo_Pipe_WiFi.json) · [Pipe Hub guide](Docs/pipe_hub.md) · [ComfyUI-KJNodes](https://github.com/kijai/ComfyUI-KJNodes)

</details>

---

<details>
<summary>📝 LMM Extract Prompts</summary>

**Purpose**  
ComfyUI node that interfaces with **Local Media Manager** by **Firetheft** to extract:
- **positive_prompt** (with `<lora:...>` tags removed),
- **negative_prompt** (with `<lora:...>` tags removed),
- **info** (only `<lora:...>` tags + the section starting at `Steps:`).

> Connects to Firetheft’s **Local Media Manager** node:  
> https://github.com/Firetheft/ComfyUI_Local_Media_Manager

---

## Connection
- **Input**: `paths` (connect the **`paths`** output from the *Local Media Manager* node).
- **Outputs**:  
  - `positive_prompt : STRING`  
  - `negative_prompt : STRING`  
  - `info : STRING`

---

## Behavior
- Removes all `<lora:...>` tags from **positive/negative** prompts.
- `info` **keeps** `<lora:...>` tags and includes only the `Steps: ...` block (sampler, steps, cfg, seed, model, VAE, hashes, etc.).
- Multi-selection: concatenates prompts from multiple images.
- Ignores non-image items.

![Node preview](assets/191927.png)

</details>

---

## ⚠️ Notes — Avoid Duplicate Installations

If you already installed the **standalone** versions of these nodes from my other repositories, **please uninstall those standalones** to prevent duplicate registration and conflicts:

- **✂️ Crop Image** — standalone repo: https://github.com/Light-x02/ComfyUI_Crop_Image_By_Lightx02
- **📝 ComfyUI Image Metadata Nodes** — standalone repo: https://github.com/Light-x02/ComfyUI-Image-Metadata-Nodes

**How to remove duplicates**
1. Go to your `ComfyUI/custom_nodes/` folder.
2. Delete the folders for the standalone versions listed above (if present).
3. Restart ComfyUI.

**Symptoms of duplicates**: nodes appearing twice, “node already registered” errors, or import failures when starting ComfyUI.


## 📄 License
Unless otherwise stated in the repository, this project is released under the **MIT License**.
