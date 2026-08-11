# K-Tools: Texture Map Loader

An intuitive, fast, and automated PBR texture loading & material workflow addon for **Blender 4.x / 5.x**.

Streamline your shading workflow: load texture sets, assign color spaces, pack ORM channels, and connect shaders in seconds — with zero tedious manual wiring.

---

## Quick Start

1. Open the **Shader Editor** and press `N` to open the sidebar.
2. Go to the **K-Tools** tab.
3. Click **One-Click Setup** and select your texture files (e.g. `Albedo`, `Roughness`, `Normal`, `Metallic`).
4. Everything is created, mapped, assigned with correct color spaces, and connected automatically!

---

## Key Features

### One-Click Material Setup
* Automatically builds the entire node tree: **Mapping Control ➔ Texture Loader ➔ Shader ➔ Material Output**.
* Choose between **Blender Native Principled BSDF** (ideal for glTF / FBX / Unreal / Unity game-engine exports) or the pre-configured **K-Tools BSDF**.
* Optional **Parallax Occlusion Mapping (POM)** setup toggle.

### Smart Map Detection & Auto Color Space
* Intelligently assigns loaded textures to matching slots (`Base Color`, `Roughness`, `Metallic`, `Normal`, `Height/Displacement`, `Alpha`, `Emission`, `AO`, etc.).
* Sets the correct Color Space automatically (`sRGB` for color data, `Non-Color` / `Raw` for data maps).
* Fully customizable keyword naming conventions in Addon Preferences.

### ORM Texture Packing & Optimization
* **Pack to ORM:** Combine Ambient Occlusion (R), Roughness (G), and Metallic (B) into a single packed image in real time to save VRAM.
* **Disk ORM Converter:** Batch-pack ORM texture files directly on disk.
* Smart UI indicators show which channels are loaded or driven by packed maps.

### Material Converters & Utilities
* **Bidirectional Shader Conversion:** Convert between **Principled BSDF** and **K-Tools BSDF** with preserved connections.
* **Convert Images to Loader:** Package loose texture image nodes into a clean K-Tools Loader group.
* **Connect Selected Nodes:** Smart auto-link between selected group sockets.
* **Reset & Update Group Inputs:** Refresh node groups to match updated templates.

### Batch Texture Settings
* Change **Interpolation** (*Linear, Cubic, Closest, Smart*), **Projection** (*Flat, Box with Blend/Triplanar, Tube, Sphere*), and **Extension** (*Repeat, Extend, Clip*) across all textures in the tree simultaneously.
* **Get Settings (Eyedropper):** Sample settings from existing nodes with one click.

---

## UI Overview

| Section | Description |
|---|---|
| **One-Click Setup** | Instant material builder with shader selector (`Principled` / `K-Tools`) and POM toggle. |
| **Search Mode** | Switch target between `Full Material` (all nodes) or `Active Group` (focused group editing) with recursive search. |
| **Node Groups** | Modular buttons to insert `Mapping`, `Loader`, `BSDF`, `Adv. Transparency`, and `Adv. Noise`. |
| **Utility** | ORM Packing, Disk Converter, Shader/Loader format converters, and auto-wiring tools. |
| **Map Loader & Batch** | Batch texture importer, global sampling settings (Triplanar Blend, Interpolation), and live image slot manager. |

---

## Preferences & Customization

Go to `Edit > Preferences > Add-ons > K-Tools: Texture Map Loader`.

For a full explanation of every preference setting and option, check the [Preferences Wiki Guide](wiki/Preferences.md).

---

## Wiki & Documentation

Explore the complete guides and version history:
* [Preferences Guide](wiki/Preferences.md) — Detailed breakdown of all 9 Preferences tabs.
* [Workflows & Core Features](wiki/Workflows.md) — One-Click Setup, Principled vs K-Tools BSDF, ORM Packing, and conversions.
* [Release Notes & Changelog](release_notes/README.md) — Version history and release notes.

---

## Requirements & Compatibility

* **Blender:** 4.2 LTS / 5.x+
* **License:** GPL-3.0-or-later
