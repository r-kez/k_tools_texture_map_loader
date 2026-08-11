# File: k_tools_texture_map_loader/assets.py

import bpy
import os

MAP_LOADER_GROUP_NAME = "K-Tools: Map Loader"
MAPPING_GROUP_NAME = "K-Tools: Mapping"
PARALLAX_GROUP_NAME = "K-Tools: Parallax Occlusion Mapping"
BSDF_GROUP_NAME = "K-Tools: BSDF"
ADV_TRANS_GROUP = "K-Tools: Advanced Transparency"
ADV_NOISE_GROUP = "K-Tools: Advanced Noise"

ASSET_FOLDER_NAME = "blend_assets"

def get_asset_filepath():
    """
    Encontra o caminho absoluto para o arquivo de assets.
    Como seguimos um sistema linear de atualização, há apenas um arquivo blend de assets: assets_tml.blend.
    Retorna None se não encontrar.
    """
    addon_dir = os.path.dirname(__file__)
    asset_folder = os.path.join(addon_dir, ASSET_FOLDER_NAME)
    filepath = os.path.join(asset_folder, "assets_tml.blend")

    if os.path.exists(filepath) and os.path.isfile(filepath):
        return filepath
    else:
        print(f"TML Asset ERROR: Asset file not found: '{filepath}'")
        return None


def load_node_group(filepath, group_name, link=False):
    """
    Loads a specific node group from a .blend file, handling potential renaming.
    Returns the loaded node group object or None.
    """
    if not os.path.exists(filepath):
        print(f"TML Asset Error: File not found at '{filepath}'")
        return None
    if not os.path.isfile(filepath):
        print(f"TML Asset Error: Path is not a file: '{filepath}'")
        return None

    # Check if it *already* exists (important for append/link logic)
    existing_group = bpy.data.node_groups.get(group_name)
    if existing_group and link:
        print(f"TML Asset: Using existing linked group '{group_name}'")
        return existing_group

    group_found_in_blend = False

    # Load the library
    try:
        with bpy.data.libraries.load(filepath, link=link) as (data_from, data_to):
            if group_name in data_from.node_groups:
                data_to.node_groups = [group_name]
                group_found_in_blend = True
            else:
                print(f"TML Asset Error: Node group '{group_name}' not found inside '{filepath}'")
                return None
    except Exception as e:
        print(f"TML Asset Error: Failed to load library '{filepath}'. Error: {e}")
        return None

    # Find the newly loaded group in bpy.data.node_groups
    loaded_group = bpy.data.node_groups.get(group_name)

    # If not found by original name, search for appended versions
    if not loaded_group:
        potential_matches = [ng for ng in bpy.data.node_groups if ng.name.startswith(group_name + ".")]
        if potential_matches:
            potential_matches.sort(key=lambda ng: int(ng.name.split('.')[-1]) if ng.name.split('.')[-1].isdigit() else -1, reverse=True)
            loaded_group = potential_matches[0]
            print(f"TML Asset: Found loaded group with suffix: '{loaded_group.name}'")

    if not loaded_group:
        print(f"TML Asset Error: Group '{group_name}' load initiated but object not found in bpy.data after.")
    else:
        if loaded_group.asset_data:
            loaded_group.asset_clear()

    return loaded_group


def ensure_node_group(group_name, link=False):
    """
    Ensures a node group exists. Loads from the asset file if needed.
    Handles linking vs appending.
    """
    existing_group = bpy.data.node_groups.get(group_name)

    if link and existing_group:
        return existing_group

    if not link and existing_group and not existing_group.library:
        return existing_group

    asset_file = get_asset_filepath()
    if not asset_file:
        return None
        
    loaded_group = load_node_group(asset_file, group_name, link=link)

    if not loaded_group:
        return None

    # Rename the loaded group back to its canonical name if it was loaded under a different name
    if loaded_group.name != group_name and not loaded_group.library:
        try:
            loaded_group.name = group_name
        except AttributeError:
            pass

    final_group = bpy.data.node_groups.get(group_name)
    if final_group:
        return final_group
    else:
        return loaded_group


def append_unique_node_group(group_name, material_name=""):
    """
    Appends a node group as a unique, local copy and renames it.
    """
    source_group = ensure_node_group(group_name, link=False)

    if not source_group:
        print(f"TML Asset Error: Could not ensure presence of source group '{group_name}' for copying.")
        return None

    # --- Create Unique Name ---
    new_name_base = f"{group_name}"
    if material_name:
        safe_material_name = "".join(c if c.isalnum() else "_" for c in material_name)
        new_name_base = f"{group_name}.{safe_material_name}"

    new_name = new_name_base
    count = 1
    while bpy.data.node_groups.get(new_name):
        new_name = f"{new_name_base}.{count:03d}"
        count += 1

    # --- Copy the source group ---
    new_group = source_group.copy()
    new_group.name = new_name

    if new_group.library:
        new_group.library = None

    print(f"TML Asset: Created unique copy '{new_name}' from '{source_group.name}'")
    return new_group


def append_map_loader_group(material_name=""):
    """
    Appends 'K-Tools: Map Loader' as a unique, local copy and renames it.
    """
    return append_unique_node_group(MAP_LOADER_GROUP_NAME, material_name)
