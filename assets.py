# File: k_tools_texture_map_loader/assets.py

import bpy
import os

MAP_LOADER_GROUP_NAME = "K-Tools: Map Loader"
MAPPING_GROUP_NAME = "K-Tools: Mapping"
BSDF_GROUP_NAME = "K-Tools: BSDF"
ADV_TRANS_GROUP = "K-Tools: Advanced Transparency"
ADV_NOISE_GROUP = "K-Tools: Advanced Noise"
ASSET_FILENAME_LEGACY = "assets_tml.blend"
ASSET_FILENAME_V5 = "assets_tml_v5.blend"
ASSET_FOLDER_NAME = "blend_assets"

# Mapping of base group names to their version-specific names inside the assets_tml_v5.blend file (for Blender 5.0+).
# The list is in format: ((major, minor, subversion), "versioned_name")
# It must be sorted in ascending order of the version thresholds.
NODE_GROUP_VERSION_MAPS = {
    BSDF_GROUP_NAME: [
        ((5, 0, 0), "K-Tools: BSDF v5.0"), # For Blender versions 5.0+ up to 5.2
        ((5, 2, 0), "K-Tools: BSDF v5.2"), # For Blender versions 5.2+ onwards
    ]
}

def get_versioned_group_name(base_name):
    """
    Returns the version-specific node group name from the mapping based on the current Blender version.
    If no mapping exists or current version is lower than the lowest threshold, it returns the base_name.
    """
    if bpy.app.version < (5, 0, 0):
        # Versioning is only active for Blender 5.0+ (using the new assets_tml_v5.blend file).
        # Blender < 5.0.0 uses assets_tml.blend which contains the unversioned group names.
        return base_name

    version_map = NODE_GROUP_VERSION_MAPS.get(base_name)
    if not version_map:
        return base_name

    current_version = bpy.app.version
    resolved_name = base_name

    for ver_threshold, name in sorted(version_map, key=lambda x: x[0]):
        if current_version >= ver_threshold:
            resolved_name = name

    return resolved_name

def get_asset_filepath():
    """
    Encontra o caminho absoluto para o arquivo de assets apropriado
    com base na versão do Blender. Retorna None se não encontrar.
    """
    addon_dir = os.path.dirname(__file__)
    asset_folder = os.path.join(addon_dir, ASSET_FOLDER_NAME)

    filename_to_use = ASSET_FILENAME_V5 if bpy.app.version >= (5, 0, 0) else ASSET_FILENAME_LEGACY
    filepath = os.path.join(asset_folder, filename_to_use)

    if os.path.exists(filepath) and os.path.isfile(filepath): # Check primary file more robustly
        return filepath
    else:
        print(f"TML Asset WARNING: Expected asset file not found or not a file: '{filepath}'")
        fallback_filename = ASSET_FILENAME_LEGACY if bpy.app.version >= (5, 0, 0) else ASSET_FILENAME_V5
        fallback_filepath = os.path.join(asset_folder, fallback_filename)
        if os.path.exists(fallback_filepath) and os.path.isfile(fallback_filepath): # Check fallback file more robustly
            print(f"TML Asset WARNING: Using fallback asset file: '{fallback_filename}'")
            return fallback_filepath
        else:
            print(f"TML Asset ERROR: Neither expected nor fallback asset file found in '{asset_folder}'. Cannot load assets.")
            return None # Return None if neither exists or is a file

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

    # --- Refined Loading Logic ---
    group_found_in_blend = False
    loaded_group = None

    # Check if it *already* exists (important for append/link logic)
    # If linking, existing is fine. If appending, we still load to get a fresh copy source.
    existing_group = bpy.data.node_groups.get(group_name)
    if existing_group and link: # If linking and it exists, we are done
        print(f"TML Asset: Using existing linked group '{group_name}'")
        return existing_group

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

    if not group_found_in_blend:
        return None # Should not happen if previous check passed

    # Find the newly loaded group in bpy.data.node_groups
    # It might have been renamed by Blender (e.g., "Group.001")
    # Check original name first
    loaded_group = bpy.data.node_groups.get(group_name)

    # If not found by original name, search for appended versions
    if not loaded_group:
        potential_matches = [ng for ng in bpy.data.node_groups if ng.name.startswith(group_name + ".")]
        if potential_matches:
            # Sort by suffix number (highest is likely the newest)
            potential_matches.sort(key=lambda ng: int(ng.name.split('.')[-1]) if ng.name.split('.')[-1].isdigit() else -1, reverse=True)
            loaded_group = potential_matches[0] # Take the one with the highest suffix
            print(f"TML Asset: Found loaded group with suffix: '{loaded_group.name}'")


    if not loaded_group:
        print(f"TML Asset Error: Group '{group_name}' load initiated but object not found in bpy.data after.")
    else:
        # --- LIMPEZA DO STATUS DE ASSET ---
        if loaded_group.asset_data:
            loaded_group.asset_clear()

    # print(f"TML Asset: Successfully loaded '{loaded_group.name if loaded_group else 'None'}'") # Debug
    return loaded_group


def ensure_node_group(group_name, link=False):
    """
    Ensures a node group exists. Loads from the asset file if needed.
    Handles linking vs appending.
    """
    # 1. Resolve the actual name of the group inside the blend file
    resolved_name = get_versioned_group_name(group_name)

    existing_group = bpy.data.node_groups.get(group_name)

    # If linking and it exists, we're done.
    if link and existing_group:
        return existing_group

    # If appending and it exists, we still might need to load (if it's linked)
    # or just return the existing one if it's already local.
    if not link and existing_group and not existing_group.library:
        # print(f"TML Asset: Using existing local group '{group_name}'") # Debug
        return existing_group

    # If we need to load (either doesn't exist, or it's linked and we need local)
    asset_file = get_asset_filepath()
    loaded_group = load_node_group(asset_file, resolved_name, link=link)

    if not loaded_group:
        return None

    # Rename the loaded group back to its canonical name if a versioned suffix was loaded
    if loaded_group.name != group_name:
        loaded_group.name = group_name

    # After loading, try getting by original name again, might exist now
    final_group = bpy.data.node_groups.get(group_name)
    if final_group:
        return final_group
    else:
        # If original name still not found, return whatever load_node_group found (could have suffix)
        return loaded_group


def append_map_loader_group(material_name=""):
    """
    Appends 'K-Tools: Map Loader' as a unique, local copy and renames it.
    """
    base_name = MAP_LOADER_GROUP_NAME
    # Use ensure_node_group with link=False. This will load it if needed,
    # or return an existing local copy.
    source_group = ensure_node_group(base_name, link=False)

    if not source_group:
        print(f"TML Asset Error: Could not ensure presence of source group '{base_name}' for copying.")
        return None

    # --- Create Unique Name ---
    new_name_base = f"{base_name}"
    if material_name:
        safe_material_name = "".join(c if c.isalnum() else "_" for c in material_name)
        new_name_base = f"{base_name}.{safe_material_name}"

    new_name = new_name_base
    count = 1
    while bpy.data.node_groups.get(new_name):
        new_name = f"{new_name_base}.{count:03d}"
        count += 1

    # --- Copy the source group ---
    # source_group is guaranteed to be local because ensure_node_group used link=False
    new_group = source_group.copy()
    new_group.name = new_name

    # Ensure the copy is local (should be by default from .copy())
    if new_group.library:
        new_group.library = None

    print(f"TML Asset: Created unique copy '{new_name}' from '{source_group.name}'")
    return new_group
