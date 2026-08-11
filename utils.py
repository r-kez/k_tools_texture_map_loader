import bpy
import re
import os
import numpy as np

from .preferences import DEFAULT_KEYWORDS


# =============================================================================
# SECTION 1: CONSTANTS & PRIORITY MAP
# =============================================================================

PRIORITY_MAP_ORDER = [
    "Diffuse",
    "Metalness",
    "Roughness",
    "Alpha",
    "Normal",
    "Displacement",
    "Transmission",
    "AmbientOcclusion",
    "Emission",
    "Subsurface",
]

PRIORITY_LOOKUP = {map_type: i for i, map_type in enumerate(PRIORITY_MAP_ORDER)}


# =============================================================================
# SECTION 2: PREFERENCES & KEYWORD MAP
# =============================================================================

def get_addon_preferences(context):
    """
    Safely retrieves the addon's preferences object.
    Returns None if the preferences cannot be found.
    """
    try:
        return context.preferences.addons[__package__].preferences
    except (KeyError, AttributeError):
        print(f"Error: Could not find addon preferences for {__package__}")
        return None


def build_keyword_map(prefs):
    """
    Builds a fast keyword lookup map from the addon preferences.
    Falls back to DEFAULT_KEYWORDS if preferences are empty or invalid.
    Safely handles stale preferences that lack the 'data_type' attribute.

    Returns:
        dict: { keyword (str): (map_type (str), data_type (str)) }
    """
    keyword_map = {}

    if prefs and len(prefs.keyword_list) > 0:
        for item in prefs.keyword_list:
            map_type = item.map_type
            data_type = item.data_type if hasattr(item, "data_type") else "UTILITY"
            keywords = [k.strip().lower() for k in item.keywords.split(",")]
            for keyword in keywords:
                if keyword:
                    keyword_map[keyword] = (map_type, data_type)
    else:
        print("--- TML: Building keyword map from DEFAULT_KEYWORDS (prefs empty or invalid).")
        for map_type, (keywords_list, data_type) in DEFAULT_KEYWORDS.items():
            for keyword in keywords_list:
                keyword_map[keyword.lower().strip()] = (map_type, data_type)

    return keyword_map


# =============================================================================
# SECTION 3: NODE TREE HELPERS
# =============================================================================

def get_active_shader_tree(context):
    """
    Returns the top-level shader tree (the material), also known as 'edit_tree'.
    Returns None if the context is invalid or not a Shader Node Editor.
    """
    if not context or not hasattr(context, "space_data"):
        return None

    space = context.space_data
    if space.type == "NODE_EDITOR" and space.tree_type == "ShaderNodeTree":
        return space.edit_tree

    return None


def get_active_group_node(context):
    """
    Checks whether the currently active node is a group node.
    Returns the group node if it is, otherwise None.
    """
    if not context or not hasattr(context, "active_node"):
        return None

    active_node = context.active_node

    if active_node and active_node.type == "GROUP" and active_node.node_tree:
        return active_node

    return None


def get_target_node_tree(context):
    """
    Determines the target node tree (full material or selected group)
    based on the current 'search_mode' tool property.

    Returns:
        NodeTree | None: The target tree, or None if unavailable.
    """
    if not context or not hasattr(context, "scene") or not hasattr(context, "space_data"):
        return None

    tool_props = context.scene.tml_tool_props
    space = context.space_data

    if space.type != "NODE_EDITOR" or space.tree_type != "ShaderNodeTree":
        return None

    material_tree = space.edit_tree
    if not material_tree:
        return None

    if tool_props.search_mode == "FULL_MATERIAL":
        return material_tree

    elif tool_props.search_mode == "ACTIVE_GROUP":
        active_node = context.active_node
        if active_node and active_node.type == "GROUP" and active_node.node_tree:
            return active_node.node_tree
        return None

    return None


def get_target_group_tree(context):
    """
    Finds the target group NodeTree using space.path for the 'tabbed-in' state.

    Returns:
        NodeTree | None: The group's NodeTree, or None if not found.
    """
    print("\n" + "=" * 10 + " get_target_group_tree " + "=" * 10)

    if not context or not hasattr(context, "space_data"):
        print("DEBUG: Invalid context.")
        return None

    space = context.space_data
    if space.type != "NODE_EDITOR" or space.tree_type != "ShaderNodeTree":
        print("DEBUG: Not Shader Node Editor.")
        return None

    viewed_tree   = space.node_tree
    material_tree = space.edit_tree
    active_node   = context.active_node
    path          = space.path

    print(f"DEBUG: Viewed Tree   : '{viewed_tree.name if viewed_tree else 'None'}' (ID: {id(viewed_tree)})")
    print(f"DEBUG: Material Tree : '{material_tree.name if material_tree else 'None'}' (ID: {id(material_tree)})")
    print(f"DEBUG: Active Node   : '{active_node.name if active_node else 'None'}'")
    print(f"DEBUG: Path Length   : {len(path)}")
    for i, p in enumerate(path):
        print(f"  Path[{i}]: {p.node_tree.name if hasattr(p, 'node_tree') else 'N/A'}")
    print(f"DEBUG: Viewed == Material? : {viewed_tree == material_tree}")

    if not material_tree:
        print("DEBUG: No material tree found.")
        return None

    # Case 1 — "Selected": we are at the material level
    if viewed_tree == material_tree:
        print("DEBUG: Condition: At Material Level (viewed == material)")
        if active_node and active_node.type == "GROUP" and active_node.node_tree:
            target = active_node.node_tree
            print(f"DEBUG: RESULT = Selected Group Tree: '{target.name}'")
            return target
        print("DEBUG: RESULT = No group selected at material level.")
        return None

    # Case 2 — "Tabbed-in": the visible tree differs from the material tree
    else:
        print("DEBUG: Condition: Inside Group (viewed != material)")
        if path and len(path) > 1:
            last_path_item = path[-1]
            if hasattr(last_path_item, "node_tree"):
                target = last_path_item.node_tree
                if target and target != material_tree:
                    print(f"DEBUG: RESULT = Tree from Path: '{target.name}'")
                    return target
                print("DEBUG: Tree from path is invalid or is the material tree.")
            else:
                print("DEBUG: Last path item has no node_tree attribute.")

        # Fallback if path logic fails
        print("DEBUG: Path logic failed or insufficient. Trying viewed_tree as fallback.")
        if viewed_tree and viewed_tree != material_tree:
            print(f"DEBUG: RESULT = Fallback to Viewed Tree: '{viewed_tree.name}'")
            return viewed_tree

        print("DEBUG: RESULT = Tabbed-in fallback failed. No target found.")
        return None


def _get_active_group_tree_internal(context):
    """
    Internal helper that resolves the active group tree using space.path.
    Used to avoid code duplication in non-debug contexts.

    Returns:
        NodeTree | None
    """
    if not context or not hasattr(context, "space_data"):
        return None

    space = context.space_data
    if space.type != "NODE_EDITOR" or space.tree_type != "ShaderNodeTree":
        return None

    viewed_tree   = space.node_tree
    material_tree = space.edit_tree

    if not material_tree:
        return None

    if viewed_tree == material_tree:
        active_node = context.active_node
        if active_node and active_node.type == "GROUP" and active_node.node_tree:
            return active_node.node_tree
        return None

    path = space.path
    if path and len(path) > 1:
        last_path_item = path[-1]
        if hasattr(last_path_item, "node_tree"):
            target_tree = last_path_item.node_tree
            if target_tree and target_tree != material_tree:
                return target_tree

    if viewed_tree and viewed_tree != material_tree:
        return viewed_tree

    return None


# =============================================================================
# SECTION 4: IMAGE NODE SEARCH
# =============================================================================

def find_image_nodes_in_tree(node_tree):
    """
    Returns all Image Texture nodes found directly inside a node tree.

    Returns:
        list[bpy.types.ShaderNodeTexImage]
    """
    if not node_tree:
        return []
    return [node for node in node_tree.nodes if node.type == "TEX_IMAGE"]


def find_image_nodes_recursive(node_tree, max_depth, current_depth=0, visited_trees=None):
    """
    Recursively searches for Image Texture nodes up to a given depth.
    Uses a copy of 'visited_trees' per branch to prevent infinite loops.

    Returns:
        list[bpy.types.ShaderNodeTexImage]
    """
    if not node_tree or current_depth >= max_depth:
        return []

    if visited_trees is None:
        visited_trees = set()

    if node_tree in visited_trees:
        return []

    visited_trees.add(node_tree)

    image_nodes = []
    for node in node_tree.nodes:
        if node.type == "TEX_IMAGE":
            image_nodes.append(node)
        elif node.type == "GROUP" and node.node_tree:
            branch_visited = visited_trees.copy()
            image_nodes.extend(
                find_image_nodes_recursive(
                    node.node_tree,
                    max_depth,
                    current_depth + 1,
                    branch_visited,
                )
            )

    return image_nodes


def get_sorted_image_nodes(node_tree, context):
    """
    Retrieves all image nodes from the target tree and returns them
    sorted by map type priority, then by node name.

    Returns:
        list[bpy.types.ShaderNodeTexImage]
    """
    tool_props   = context.scene.tml_tool_props
    target_tree  = get_target_node_tree(context)

    if not node_tree or not context:
        return []

    if tool_props.recursive_search:
        nodes = find_image_nodes_recursive(target_tree, tool_props.recursion_depth)
    else:
        nodes = find_image_nodes_in_tree(target_tree)

    if not nodes:
        return []

    prefs       = get_addon_preferences(context)
    keyword_map = build_keyword_map(prefs)

    def sort_key(node):
        map_type = get_node_map_info(node, keyword_map)[0]
        priority = PRIORITY_LOOKUP.get(map_type, 999)
        return (priority, node.name)

    return sorted(nodes, key=sort_key)


# =============================================================================
# SECTION 5: MAP INFO HELPERS
# =============================================================================

def get_node_map_info(node, keyword_map):
    """
    Determines the map type and data type for a node by matching
    its label/name parts against the keyword map.
    Parts are read in reverse to prioritize suffixes (e.g., '_diff').

    Returns:
        tuple[str, str]: (map_type, data_type)
    """
    name_to_check = node.label if node.label else node.name
    parts = re.split(r"[\._ -]", name_to_check.lower())
    for part in reversed(parts):
        if part in keyword_map:
            return keyword_map[part]
    return ("Unknown", "UTILITY")


def get_file_map_info(filename, keyword_map):
    """
    Determines the map type and data type for a file by matching
    its name parts against the keyword map.
    Parts are read in reverse to prioritize suffixes.

    Returns:
        tuple[str, str]: (map_type, data_type)
    """
    name_only = os.path.splitext(filename)[0]
    parts = re.split(r"[\._ -]", name_only.lower())
    for part in reversed(parts):
        if part in keyword_map:
            return keyword_map[part]
    return ("Unknown", "UTILITY")


# =============================================================================
# SECTION 6: TEXTURE LOADING
# =============================================================================

def load_texture_files(context, target_tree, directory, file_list):
    """
    Loads image files from a directory into matching Image Texture nodes
    inside the target node tree.

    Returns:
        tuple[int, list[str], bool]:
            - loaded_count: number of successfully loaded images
            - skipped_files: list of filenames that had no matching node
            - packed_loaded: True if a Packed (ORM/ARM) map was loaded
    """
    prefs      = get_addon_preferences(context)
    kw_map     = build_keyword_map(prefs)
    tool_props = context.scene.tml_tool_props

    loaded_count  = 0
    skipped_files = []
    packed_loaded = False

    # Build a fast lookup from map key -> existing node
    internal_node_map = {}
    for node in target_tree.nodes:
        if node.type == "TEX_IMAGE":
            map_key, _ = get_node_map_info(node, kw_map)
            if map_key != "Unknown":
                internal_node_map[map_key] = node

    for f in file_list:
        file_map_key, data_type = get_file_map_info(f.name, kw_map)
        target_node = internal_node_map.get(file_map_key)

        # Fallback: match by node label or name
        if not target_node:
            for node in target_tree.nodes:
                if node.type == "TEX_IMAGE" and (node.label == file_map_key or node.name == file_map_key):
                    target_node = node
                    break

        if target_node:
            img_path    = os.path.join(directory, f.name)
            img         = bpy.data.images.load(img_path, check_existing=True)
            target_node.image = img

            if file_map_key == "Packed":
                packed_loaded = True

            # Apply texture settings
            target_node.interpolation = tool_props.interpolation
            target_node.projection    = tool_props.projection
            if target_node.projection == "BOX":
                target_node.projection_blend = tool_props.projection_blend
            target_node.extension = tool_props.extension

            # Apply color space
            target_cs = prefs.color_space_color if data_type == "COLOR" else prefs.color_space_utility
            try:
                cs_exists = any(
                    cs.identifier == target_cs
                    for cs in img.colorspace_settings.bl_rna.properties["name"].enum_items
                )
                if cs_exists:
                    img.colorspace_settings.name = target_cs
            except Exception:
                pass

            loaded_count += 1
        else:
            skipped_files.append(f.name)

    return loaded_count, skipped_files, packed_loaded


def filter_redundant_maps(file_list, kw_map, prefs):
    """
    Filters out redundant maps to avoid wasting VRAM.

    - If 'Prefer Packed' is ON: keeps the Packed map and drops individual maps.
    - If 'Prefer Packed' is OFF: keeps individual maps and drops the Packed map.

    Returns:
        list: Filtered file list.
    """
    packed_files   = []
    singular_files = []
    other_files    = []

    redundant_keys = {"AmbientOcclusion", "Roughness", "Metalness", "Metallic"}

    for f in file_list:
        map_key, _ = get_file_map_info(f.name, kw_map)
        if map_key == "Packed":
            packed_files.append(f)
        elif map_key in redundant_keys:
            singular_files.append(f)
        else:
            other_files.append(f)

    # No conflict: return everything as-is
    if not packed_files or not singular_files:
        return list(file_list)

    if prefs and prefs.prefer_packed_map:
        return packed_files + other_files
    else:
        return singular_files + other_files


def has_internal_image(group_tree, map_key, kw_map):
    """
    Checks if a node matching the given map_key inside a group tree
    has a valid image assigned.

    Returns:
        bool
    """
    for node in group_tree.nodes:
        if node.type == "TEX_IMAGE":
            node_key, _ = get_node_map_info(node, kw_map)
            if node_key == map_key:
                return node.image is not None
    return False


# =============================================================================
# SECTION 7: COLOR SPACE & TRACKER
# =============================================================================

def apply_colorspace_and_update_tracker(group_name, node_name, target_colorspace, new_image_name):
    """
    Safely locates a node by group and node name, applies the specified
    color space, and updates the tml_props tracker property.
    Safe to call outside of a draw context (e.g., from a timer).
    """
    node  = None
    group = bpy.data.node_groups.get(group_name)
    if group:
        node = group.nodes.get(node_name)

    if not node:
        print(f"TML Timer: Could not find node '{node_name}' in group '{group_name}'.")
        return

    if node.image and target_colorspace:
        try:
            node.image.colorspace_settings.name = target_colorspace
            print(f"TML Timer: Set '{node.name}' color space to '{target_colorspace}'")
        except TypeError:
            print(f"TML Warning: Color space '{target_colorspace}' not found.")
        except Exception as e:
            print(f"TML Timer Error setting color space: {e}")

    try:
        node.tml_props.previous_image_name = new_image_name
    except Exception as e:
        print(f"TML Timer Error setting tracker: {e}")


# =============================================================================
# SECTION 8: MATERIAL RENAMING
# =============================================================================

def generate_material_name(file_list, directory, kw_map, prefs):
    """
    Generates a material name either from the folder name or by stripping
    the map type keyword from the first file's name.

    Returns:
        str: The generated material name.
    """
    if not file_list:
        return "Material"

    base_name = ""

    # Option 1: Use folder name
    if prefs.use_folder_name and directory:
        base_name = os.path.basename(os.path.normpath(directory))

    # Option 2: Extract name from the first valid file
    else:
        first_file = file_list[0].name
        name_only  = os.path.splitext(first_file)[0]

        # Split while keeping delimiters to allow reconstruction
        parts = re.split(r"([\._ -])", name_only)

        for i in range(len(parts) - 1, -1, -1):
            if parts[i].lower() in kw_map:
                parts.pop(i)
                # Clean up the adjacent delimiter to avoid doubles (e.g., '__')
                if i < len(parts) and re.match(r"[\._ -]", parts[i]):
                    parts.pop(i)
                elif i - 1 >= 0 and re.match(r"[\._ -]", parts[i - 1]):
                    parts.pop(i - 1)
                break

        base_name = "".join(parts).strip("-_ .")

    if not base_name:
        base_name = "Material"

    # Optional name sanitization
    if prefs.sanitize_name:
        base_name = re.sub(r"[-_]", " ", base_name)
        base_name = re.sub(r"([a-z])([A-Z])", r"\1 \2", base_name)
        base_name = " ".join(word.capitalize() for word in base_name.split())

    return f"{prefs.name_prefix}{base_name}{prefs.name_suffix}"


def apply_auto_rename(material, loader_node, directory, file_list, prefs, kw_map):
    """
    Renames the material and its loader node tree if 'auto_rename' is enabled
    in preferences and a valid file list is provided.
    """
    if not prefs or not prefs.auto_rename or not file_list:
        return

    new_name = generate_material_name(file_list, directory, kw_map, prefs)

    if new_name:
        try:
            material.name = new_name
        except AttributeError:
            pass
            
        if loader_node and loader_node.node_tree and not loader_node.node_tree.library:
            try:
                loader_node.node_tree.name = f"K-Tools: Map Loader.{new_name}"
            except AttributeError:
                pass

        # Also rename the POM node group if present
        if material.use_nodes and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == 'GROUP' and node.node_tree:
                    if node.node_tree.name.startswith("K-Tools: Parallax Occlusion Mapping") and not node.node_tree.library:
                        try:
                            node.node_tree.name = f"K-Tools: Parallax Occlusion Mapping.{new_name}"
                        except AttributeError:
                            pass


# =============================================================================
# SECTION 9: MATERIAL IMAGE EXTRACTION (CONVERSION)
# =============================================================================

def extract_material_images(tree, bsdf_node, kw_map):
    """
    Extracts image data from an existing material node tree by tracing
    connections from the BSDF shader, the Material Output displacement,
    and falling back to a name-based scan.

    Returns:
        tuple:
            - extracted_images (dict): { map_key (str): bpy.types.Image }
            - nodes_to_remove (list): nodes that were identified and can be cleaned up
            - vector_source (NodeSocket | None): the UV/vector source socket, if found
    """
    extracted_images = {}
    nodes_to_remove  = set()

    # Blender socket name -> addon map key
    bsdf_mapping = {
        "Base Color"        : "Diffuse",
        "Metallic"          : "Metalness",
        "Roughness"         : "Roughness",
        "Normal"            : "Normal",
        "Emission Color"    : "Emission",
        "Emission"          : "Emission",
        "Alpha"             : "Alpha",
        "Transmission Weight": "Transmission",
    }

    # Step 1: Trace via BSDF connections
    if bsdf_node:
        for blender_socket, addon_key in bsdf_mapping.items():
            sock = bsdf_node.inputs.get(blender_socket)
            if not (sock and sock.is_linked):
                continue

            prev_node = sock.links[0].from_node

            if prev_node.type == "TEX_IMAGE" and prev_node.image:
                extracted_images[addon_key] = prev_node.image
                nodes_to_remove.add(prev_node)

            elif prev_node.type == "NORMAL_MAP":
                nodes_to_remove.add(prev_node)
                c_sock = prev_node.inputs.get("Color")
                if c_sock and c_sock.is_linked:
                    img_node = c_sock.links[0].from_node
                    if img_node.type == "TEX_IMAGE" and img_node.image:
                        extracted_images[addon_key] = img_node.image
                        nodes_to_remove.add(img_node)

    # Step 2: Trace displacement from Material Output
    mat_out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if mat_out:
        disp_sock = mat_out.inputs.get("Displacement")
        if disp_sock and disp_sock.is_linked:
            disp_node = disp_sock.links[0].from_node
            nodes_to_remove.add(disp_node)

            if disp_node.type == "DISPLACEMENT":
                h_sock = disp_node.inputs.get("Height")
                if h_sock and h_sock.is_linked:
                    img_node = h_sock.links[0].from_node
                    if img_node.type == "TEX_IMAGE" and img_node.image:
                        extracted_images["Displacement"] = img_node.image
                        nodes_to_remove.add(img_node)
            elif disp_node.type == "TEX_IMAGE" and disp_node.image:
                extracted_images["Displacement"] = disp_node.image

    # Step 3: Fallback — scan all remaining image nodes by name
    for node in tree.nodes:
        if node.type == "TEX_IMAGE" and node.image and node not in nodes_to_remove:
            img_name       = node.image.name
            map_key, _     = get_file_map_info(img_name, kw_map)

            if map_key == "Unknown":
                map_key, _ = get_node_map_info(node, kw_map)

            if map_key != "Unknown" and map_key not in extracted_images:
                extracted_images[map_key] = node.image
                nodes_to_remove.add(node)

    # Step 4: Capture vector/UV source from any identified image node
    vector_source = None
    for n in nodes_to_remove:
        if n.type == "TEX_IMAGE":
            v_sock = n.inputs.get("Vector")
            if v_sock and v_sock.is_linked:
                vector_source = v_sock.links[0].from_socket
                break

    return extracted_images, list(nodes_to_remove), vector_source


# =============================================================================
# SECTION 10: NODE GROUP MANAGEMENT
# =============================================================================

def hot_swap_node_group(old_tree_name, new_tree):
    """
    Replaces all instances of the old node group with 'new_tree' across
    all materials, then removes the old group and renames the new one.

    Returns:
        int | bool: Number of swapped instances, or False if old group not found.
    """
    old_tree = bpy.data.node_groups.get(old_tree_name)
    if not old_tree:
        return False

    swap_count = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "GROUP" and node.node_tree == old_tree:
                node.node_tree = new_tree
                swap_count += 1

    try:
        if not old_tree.library:
            bpy.data.node_groups.remove(old_tree)
    except Exception:
        pass
        
    if not new_tree.library:
        try:
            new_tree.name = old_tree_name
        except AttributeError:
            pass

    return swap_count


# =============================================================================
# SECTION 11: PACKED MAP GENERATION (ORM / ARM)
# =============================================================================

def generate_packed_map(ao_img, rough_img, metal_img, output_name="Packed_Map", save_to_disk=True, pack_to_blend=False):
    """
    Generates an ORM (Occlusion, Roughness, Metallic) packed image using NumPy.

    Channel layout:
        R = Ambient Occlusion
        G = Roughness
        B = Metallic
        A = 1.0

    Handles saving to disk or packing into the .blend file.

    Returns:
        bpy.types.Image | None: The generated packed image, or None on failure.
    """
    base_img = ao_img or rough_img or metal_img
    if not base_img:
        return None

    width, height  = base_img.size
    num_pixels     = width * height
    packed_pixels  = np.zeros((num_pixels, 4), dtype=np.float32)

    def get_red_channel(img, fallback=1.0):
        """Extracts the red channel from a Blender image as a NumPy array."""
        if img:
            if not img.has_data:
                img.pixels  # Force load
            pixels = np.empty(num_pixels * 4, dtype=np.float32)
            img.pixels.foreach_get(pixels)
            return pixels.reshape((num_pixels, 4))[:, 0]
        return np.full(num_pixels, fallback, dtype=np.float32)

    packed_pixels[:, 0] = get_red_channel(ao_img,    fallback=1.0)   # R: Ambient Occlusion
    packed_pixels[:, 1] = get_red_channel(rough_img, fallback=0.5)   # G: Roughness
    packed_pixels[:, 2] = get_red_channel(metal_img, fallback=0.0)   # B: Metallic
    packed_pixels[:, 3] = 1.0                                         # A: Alpha

    new_img = bpy.data.images.new(
        name=output_name, width=width, height=height, alpha=False, is_data=True
    )
    new_img.colorspace_settings.name = "Non-Color"
    new_img.pixels.foreach_set(packed_pixels.ravel())
    new_img.update()
    new_img.gl_load()

    saved_to_disk = False

    # Attempt disk save only if option is enabled and source image has a filepath
    if save_to_disk and base_img.filepath and not base_img.packed_file:
        base_dir = os.path.dirname(bpy.path.abspath(base_img.filepath))
        if os.path.exists(base_dir):
            file_path = os.path.join(base_dir, f"{output_name}.png")
            new_img.filepath_raw = file_path
            new_img.file_format  = "PNG"
            try:
                new_img.save()
                saved_to_disk = True
            except Exception as e:
                print(f"K-Tools Warning: Permission denied when saving to disk: {e}")

    # Pack into .blend if disk save failed, was skipped, or source was already packed
    if not saved_to_disk or pack_to_blend or base_img.packed_file:
        new_img.pack()
        new_img.use_fake_user = True

    return new_img


def attempt_auto_pack(context, loader_node, prefs, kw_map):
    """
    Executes the Auto-Pack logic during texture load if preferences allow it.
    Identifies AO, Roughness, and Metallic nodes, generates a packed ORM map
    using NumPy, and assigns the result to the 'Packed' node slot.

    Returns:
        bool: True if packing succeeded, False otherwise.
    """
    print("\n--- K-Tools Debug: Starting Auto-Pack attempt ---")

    if not prefs.pack_on_load:
        print("ABORTED: 'Convert to Packed Map' is disabled in preferences.")
        return False

    inner_tree = loader_node.node_tree
    ao_node = rough_node = metal_node = packed_node = None
    has_existing_packed = False

    for n in inner_tree.nodes:
        if n.type != "TEX_IMAGE":
            continue

        key        = get_node_map_info(n, kw_map)[0]
        node_name  = n.name.lower()
        node_label = n.label.lower() if n.label else ""

        if key == "Packed" or "packed" in node_name or "packed" in node_label:
            packed_node = n
            if n.image:
                has_existing_packed = True
        elif key == "AmbientOcclusion" or "ambient occlusion" in node_name or "ao" in node_name:
            ao_node = n
        elif key == "Roughness" or "roughness" in node_name:
            rough_node = n
        elif key in ("Metalness", "Metallic") or "metal" in node_name:
            metal_node = n

    if not packed_node:
        print("ABORTED: 'Packed' node not found inside the Map Loader group.")
        return False

    if has_existing_packed:
        print("ABORTED: A Packed image was already loaded — no conversion needed.")
        return False

    ao_img    = ao_node.image    if ao_node    else None
    rough_img = rough_node.image if rough_node else None
    metal_img = metal_node.image if metal_node else None

    if not (ao_img or rough_img or metal_img):
        print("ABORTED: No AO, Roughness, or Metallic image found in the nodes.")
        return False

    print("SUCCESS: All conditions met. Running NumPy packing engine...")

    mat_name   = context.material.name if hasattr(context, "material") and context.material else "Material"
    out_name   = f"{mat_name}_ORM"
    save_disk  = getattr(prefs, "save_packed_to_disk", True)
    pack_blend = getattr(prefs, "pack_to_blend", False)

    packed_img = generate_packed_map(
        ao_img, rough_img, metal_img,
        output_name=out_name,
        save_to_disk=save_disk,
        pack_to_blend=pack_blend,
    )

    if packed_img:
        packed_node.image = packed_img

        for node in (ao_node, rough_node, metal_node):
            if node and node.image:
                bpy.data.images.remove(node.image)
                node.image = None

        pack_socket = loader_node.inputs.get("Use Packed Texture")
        if pack_socket:
            pack_socket.default_value = True

        print(f"DONE: Image '{out_name}' generated and connected successfully.")
        return True

    print("ERROR: NumPy packing engine failed to return an image.")
    return False


# =============================================================================
# SECTION 12: DISPLACEMENT TO MAPPING ASSIGNMENT
# =============================================================================

def get_material_from_context(context):
    """
    Safely retrieves the active material from the context.
    Falls back to space_data.id_user if in a shader node editor.
    """
    mat = getattr(context, "material", None)
    if mat:
        return mat
    
    space = getattr(context, "space_data", None)
    if space and space.type == 'NODE_EDITOR' and space.tree_type == 'ShaderNodeTree':
        id_user = space.id_user
        if id_user and isinstance(id_user, bpy.types.Material):
            return id_user
            
    return None


def assign_displacement_to_mapping(context, material, directory, file_list, kw_map, prefs):
    """
    Finds a displacement file, loads it, and assigns it to all matching
    Image Texture nodes inside the 'K-Tools: Parallax Occlusion Mapping' group.
    Designed to be modular and easy to customize.
    """
    # --- CONFIGURATION CONSTANTS (Easy to modify later) ---
    TARGET_POW_GROUP     = "K-Tools: Parallax Occlusion Mapping"
    TARGET_IMAGE_NODE    = "Displacement"
    # ------------------------------------------------------

    if not material or not file_list:
        return False

    try:
        # 1. Identify displacement file
        disp_file = None
        for f in file_list:
            file_map_key, _ = get_file_map_info(f.name, kw_map)
            if file_map_key == "Displacement":
                disp_file = f
                break

        if not disp_file:
            return False

        # 2. Find target Parallax Occlusion Mapping group node
        pow_node = None
        if material.use_nodes and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == 'GROUP' and node.node_tree:
                    if node.node_tree.name.startswith(TARGET_POW_GROUP) or "Parallax Occlusion Mapping" in node.node_tree.name:
                        pow_node = node
                        break

        if not pow_node or not pow_node.node_tree:
            print(f"TML Info: No target '{TARGET_POW_GROUP}' node found in material to assign displacement to.")
            return False

        # 3. Find Displacement Image nodes inside the Parallax tree recursively
        disp_nodes = []
        all_image_nodes = find_image_nodes_recursive(pow_node.node_tree, max_depth=5)
        for node in all_image_nodes:
            node_name = node.name.lower()
            node_label = node.label.lower() if node.label else ""
            target_lower = TARGET_IMAGE_NODE.lower()
            if target_lower in node_name or target_lower in node_label:
                disp_nodes.append(node)

        if not disp_nodes:
            print(f"TML Info: No '{TARGET_IMAGE_NODE}' image nodes found inside Parallax node tree.")
            return False

        # 4. Load the image file
        img_path = os.path.join(directory, disp_file.name)
        img = bpy.data.images.load(img_path, check_existing=True)

        # 5. Apply settings matching current tool preferences
        tool_props = context.scene.tml_tool_props
        for disp_node in disp_nodes:
            disp_node.image = img
            disp_node.interpolation = tool_props.interpolation
            disp_node.projection    = tool_props.projection
            if disp_node.projection == "BOX":
                disp_node.projection_blend = tool_props.projection_blend
            disp_node.extension = tool_props.extension

        # 6. Apply color space (typically utility/Non-Color)
        _, data_type = get_file_map_info(disp_file.name, kw_map)
        target_cs = prefs.color_space_color if data_type == "COLOR" else prefs.color_space_utility
        try:
            cs_exists = any(
                cs.identifier == target_cs
                for cs in img.colorspace_settings.bl_rna.properties["name"].enum_items
            )
            if cs_exists:
                img.colorspace_settings.name = target_cs
        except Exception:
            pass

        print(f"TML Info: Successfully loaded and assigned displacement image '{img.name}' to {len(disp_nodes)} Parallax nodes.")
        return True
    except Exception as e:
        print(f"TML Warning: Could not assign displacement to Parallax: {e}")
        return False