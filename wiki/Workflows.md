# Workflows & Core Features Guide

This guide details the main features, tools, and workflows provided by **K-Tools: Texture Map Loader**.

---

## 1. One-Click Setup

The fastest way to set up a complete, production-ready PBR shader network.

### How to use:
1. Open the Shader Editor (`N` Sidebar > **K-Tools**).
2. Choose your shader engine preference:
   * **Use Principled (Checked):** Uses Blender's native `ShaderNodeBsdfPrincipled`. Ideal for asset export pipelines (glTF, FBX, USD, Unreal Engine, Unity).
   * **Use Principled (Unchecked):** Uses the custom **K-Tools BSDF** node group.
3. Toggle **Setup POM** if you want Parallax Occlusion Mapping pre-wired.
4. Click **One-Click Setup** (or press `Alt + T`).
5. Select your texture files in the file browser.

**What happens automatically:**
* Creates a **Mapping Control** node group for central UV & scale adjustment.
* Creates the **Image Loader** group with all selected textures assigned.
* Configures correct color spaces (`sRGB` for color maps, `Non-Color` for data).
* Creates the chosen shader (`Principled BSDF` or `K-Tools BSDF`) and connects all sockets.
* Connects the shader to the `Material Output`.
* Renames the material according to your Preferences naming rules.

---

## 2. ORM Texture Packing

Optimizing VRAM and draw calls by packing multiple grayscale channels into a single RGB texture:
* **Red Channel (R):** Ambient Occlusion (AO)
* **Green Channel (G):** Roughness
* **Blue Channel (B):** Metalness / Metallic

### Real-Time In-Blender Packing (`Pack Selected to ORM`):
* Available in the **Utility** sub-panel.
* Merges loaded AO, Roughness, and Metallic slots into a new packed image data-block on the fly.
* Automatically links the packed image to the Loader group's packed input socket.

### Disk ORM Converter (`Disk ORM Converter`):
* Batch process textures directly from your hard drive without needing to load them into the shader graph first.

---

## 3. Material & Shader Conversions

In the **Utility** section, you can convert between different shading paradigms without losing texture links:

* **Convert BSDF To Node Group:** Converts a native Principled BSDF shader setup into the modular K-Tools BSDF group.
* **Convert Node Group To Principled:** Converts an existing K-Tools BSDF setup back into Blender's native Principled BSDF shader.
* **Convert Images to Image Loader:** Bundles loose, standalone `ShaderNodeTexImage` nodes into an organized K-Tools Loader group.

---

## 4. Batch Texture Controls

Located in the **Map Loader** section:
* **Interpolation:** Quickly switch between `Linear`, `Cubic`, `Closest`, or `Smart` for all image nodes in the active target tree.
* **Projection:** Switch between `Flat`, `Box` (Triplanar), `Tube`, and `Sphere`.
  * **Blend Slider:** When `Box` projection is chosen, adjust the triplanar seam blending across all image nodes simultaneously.
* **Extension:** Change texture clamping (`Repeat`, `Extend`, `Clip`).
* **Get Settings (Eyedropper):** Read sampling parameters from the first image node and sync them to the panel controls.
* **Apply:** Force current batch settings onto all texture nodes.

---

[⬅️ Back to Wiki Index](README.md) | [Preferences Guide ➡️](Preferences.md)

