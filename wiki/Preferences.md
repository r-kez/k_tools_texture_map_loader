# Addon Preferences Guide

The **K-Tools: Texture Map Loader** preferences allow you to fine-tune how textures are identified, packed, connected, and named, as well as customize rendering properties and keyboard shortcuts.

To access the preferences in Blender:
1. Go to **Edit > Preferences**.
2. Select **Add-ons** from the left sidebar.
3. Search for **K-Tools: Texture Map Loader** and expand its panel.

---

## 📑 Preferences Navigation Tabs

The preferences are divided into 9 dedicated tabs:

| Tab | Icon | Description |
|---|---|---|
| [1. Map Types](#1-map-types) | `IMAGE_RGB` | Keyword dictionary for automatic texture map detection. |
| [2. Loading](#2-loading) | `FILE_IMAGE` | Packing behavior and ORM automation during texture import. |
| [3. Auto Connect](#3-auto-connect) | `CENTER_ONLY` | Automatic shader socket wiring to Material Output. |
| [4. Material Settings](#4-material-settings) | `MATERIAL` | Default EEVEE and Cycles engine parameters for new materials. |
| [5. Color Space](#5-color-space) | `COLOR` | Default color space profiles for Color vs. Utility data. |
| [6. Naming Conventions](#6-naming-conventions) | `OUTLINER_OB_FONT` | Automated material and node group naming rules. |
| [7. Shortcuts](#7-shortcuts) | `KEYINGSET` | Keymap assignment for quick execution. |
| [8. Assets](#8-assets) | `ASSET_MANAGER` | Blender Asset Browser library registration. |
| [9. Support](#9-support) | `HELP` | Documentation links and issue reporting. |

---

## 1. Map Types

This tab defines the keyword recognition engine used when importing texture sets.

| Setting | Type | Description |
|---|---|---|
| **Map Type** | Text | The internal PBR slot identifier (e.g., `Diffuse`, `Normal`, `Roughness`, `Metalness`, `Displacement`, `AmbientOcclusion`, `Packed`, etc.). |
| **Keywords** | Text (Comma-separated) | Words, abbreviations, or substrings searched in image filenames and node labels (e.g., `albedo, diff, basecolor, _col`). Matching is case-insensitive. |
| **Data Type** | Enum (`Color` / `Utility`) | Determines whether the loaded map uses the default Color space (`sRGB`) or Utility data space (`Non-Color`). |

### Action Buttons:
* **Add:** Creates a new custom keyword entry.
* **Remove:** Deletes the selected keyword row.
* **Restore Defaults:** Reverts all map types, keywords, and data types back to factory defaults.

---

## 2. Loading

Controls how individual texture channels and combined (ORM/ARM) maps are handled during texture loading.

| Setting | Default | Description |
|---|---|---|
| **Prefer Packed Map (ORM/ARM)** | `False` | When enabled, if an ORM/ARM packed texture file is detected in the selected files, the addon automatically ignores separate Ambient Occlusion, Roughness, and Metallic textures to prevent redundant node assignments. |
| **Convert to Packed Map when Loading** | `False` | When enabled, automatically generates an ORM packed texture on-the-fly by fusing separate AO, Roughness, and Metallic images into a single RGB texture during loading. |
| **Save Packed to Disk** | `True` | *(Active when Convert to Packed is ON)* Saves the newly created ORM texture as an image file in the same directory as the source textures. |
| **Pack to Blend File** | `False` | *(Active when Convert to Packed is ON)* Embeds the generated ORM texture directly inside the `.blend` file with a Fake User to prevent data loss. |

---

## 3. Auto Connect

Specifies which non-surface outputs of the shader node group should be automatically wired to the **Material Output** node during setup.

| Setting | Default | Description |
|---|---|---|
| **Connect Volume** | `True` | Automatically connects the `Volume` output of the shader group to the `Volume` input of the Material Output node. |
| **Connect Displacement** | `True` | Automatically connects the `Displacement` output of the shader group to the `Displacement` input of the Material Output node. |
| **Connect Thickness** | `True` | Automatically connects the `Thickness` output of the shader group to the `Thickness` input of the Material Output node (EEVEE Next / Blender 4.2+). |

---

## 4. Material Settings

Automates material render parameters applied during **One-Click Setup**.

| Setting | Default | Description |
|---|---|---|
| **Auto-Apply Settings on Setup** | `True` | Master switch. When enabled, automatically applies the engine settings configured below whenever a material is created or set up. |
| **Engine View Switcher** | `EEVEE` | Toggles between displaying EEVEE-specific settings and Cycles-specific settings. |

### EEVEE Settings:
* **Displacement Method:** Choose between `Bump Only`, `Displacement Only`, or `Displacement and Bump`.
* **Displacement Max Distance:** Sets the maximum allowable vertex displacement distance to prevent rendering artifacts.
* **Transparent Shadows:** Enables transparent shadow casting for materials with alpha or transparency.
* **Render Method (Surface):** Selects EEVEE's surface transparency blend method (`Dithered`, `Blended`, etc.).
* **Backface Culling Camera:** Hides back-facing polygons from camera rays.
* **Backface Culling Shadow:** Ignores back faces during shadow ray evaluation.
* **Light Probe Volume:** Treats the material as single-sided during light probe volume capture to reduce light leaking.
* **Raytraced Transmission:** Uses screen-space/raytraced transmission for glass and transparent materials.
* **Thickness Mode:** Chooses the geometric approximation for subsurface and refraction scattering (`Sphere` or `Slab`).
* **Volume Intersection:** Calculation method for volume medium interfaces (`Fast` or `Accurate`).

### Cycles Settings:
* **Displacement Method:** Selects `Bump Only`, `Displacement Only`, or `Displacement and Bump`.
* **Emission Sampling:** Controls surface light contribution for emissive shaders (`Auto`, `None`, `Front`, `Back`, `Front and Back`).
* **Transparent Shadows:** Allows transparent light rays through alpha surfaces.
* **Bump Map Correction:** Solves shadow terminator artifacts caused by steep normal/bump vectors.
* **Volume Sampling:** Volume light evaluation algorithm (`Distance`, `Equiangular`, `Multiple Importance`).
* **Volume Interpolation:** Sampling quality for volumetric smoke/fog (`Linear` or `Cubic`).

---

## 5. Color Space

Sets the default color management profiles applied automatically when texture images are imported.

| Setting | Default | Description |
|---|---|---|
| **Color Data Default** | `sRGB` | The target Color Space identifier assigned to image textures marked as `Color` (e.g. Albedo, Base Color, Emission, Subsurface). |
| **Utility Data Default** | `Non-Color` | The target Color Space identifier assigned to image textures marked as `Utility` (e.g. Normal, Roughness, Metallic, Height, AO, ORM). |

---

## 6. Naming Conventions

Automates the naming of materials and internal node groups when texture sets are loaded.

| Setting | Default | Description |
|---|---|---|
| **Auto Rename Materials** | `True` | Automatically names the active material and the Image Loader group based on the imported texture files. |
| **Use Folder Name** | `False` | Uses the parent directory name instead of image file stems (useful when texture files have generic names like `diffuse.png`, `normal.png`). |
| **Format Name (CamelCase / Clean)** | `False` | Strips underscores, hyphens, and formats words with capital letters (e.g., `wood_planks_01` ➔ `WoodPlanks01`). |
| **Prefix** | `""` | Optional text prepended to the generated material name (e.g., `M_` ➔ `M_WoodPlanks`). |
| **Suffix** | `""` | Optional text appended to the generated material name (e.g., `_Mat` ➔ `WoodPlanks_Mat`). |

---

## 7. Shortcuts

Configures keybindings for fast execution inside the Shader Editor.

* **One-Click Setup Shortcut:** Default is `Alt + T` in the Node Editor.
* **Customization:** Click the keybinding box to assign any custom key combination.
* **Restore Default:** Re-registers the shortcut if changed or unregistered.

---

## 8. Assets

Manages integration with Blender's built-in **Asset Browser**.

* **Status:** Displays whether `K-Tools Assets` is currently registered in Blender's File Paths.
* **Add to Asset Browser:** Automatically adds the addon's `blend_assets` folder as an official asset library in Blender Preferences.
* **Remove from Asset Browser:** Deregisters the library path from Blender.

---

## 9. Support

Quick access to external resources:
* **Online Documentation:** Opens the GitHub Wiki in your web browser.
* **Report a Bug:** Opens GitHub Issues to submit bug reports or feature requests.

---

[⬅️ Back to Wiki Index](README.md) | [Workflows & Features Guide ➡️](Workflows.md)

