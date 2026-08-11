import bpy
from bpy.types import Operator
from .. import assets
from .. import utils

SOCKET_MAP_CONNECT = {
    "Base Color":           ("Base Color",        "Diffuse"),
    "Metalness":            ("Metalness",         "Metalness"),
    "Roughness":            ("Roughness",         "Roughness"),
    "Alpha":                ("Alpha",             "Alpha"),
    "Normal":               ("Normal",            "Normal"),
    "Transmission":         ("Transmission",      "Transmission"),
    "Displacement":         ("Displacement",      "Displacement"),
    "Ambient Occlusion":    ("Ambient Occlusion", "AmbientOcclusion"),
    "Emission Color":       ("Emission Color",    "Emission"),
    "Subsurface Weight":    ("Subsurface Weight", "Subsurface Weight"),
}

MAPPING_LOADER_SOCKET_MAP = {
    "Vector": "Vector",
    "Rotation Angle": "Rotation Angle",
    "Flip X": "Flip X",
    "Flip Y": "Flip Y",
}

PRINCIPLED_SOCKET_MAP_CONNECT = {
    "Base Color":           (["Base Color"], "Diffuse"),
    "Metalness":            (["Metallic", "Metalness"], "Metalness"),
    "Roughness":            (["Roughness"], "Roughness"),
    "Alpha":                (["Alpha"], "Alpha"),
    "Transmission":         (["Transmission Weight", "Transmission"], "Transmission"),
    "Emission Color":       (["Emission Color", "Emission"], "Emission"),
    "Subsurface Weight":    (["Subsurface Weight", "Subsurface"], "Subsurface Weight"),
}

class TML_OT_ConnectGroups(Operator):
    """
    Connects selected K-Tools groups (Mapping > Loader > BSDF / Principled BSDF)
    and optionally connects BSDF to Material Output.
    Select 2, 3 or 4 nodes (Mapping, Loader, BSDF, Material Output).
    """
    bl_idname = "tml.connect_groups"
    bl_label = "Connect Selected Nodes"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        mat = getattr(context, "material", None)
        space = getattr(context, "space_data", None)
        if not (mat and mat.use_nodes and
                space and space.type == 'NODE_EDITOR' and
                getattr(space, "tree_type", "") == 'ShaderNodeTree'):
            return False

        selected = context.selected_nodes
        count = len(selected)

        if not (2 <= count <= 6):
            return False

        allowed_types = {'GROUP', 'OUTPUT_MATERIAL', 'BSDF_PRINCIPLED', 'NORMAL_MAP', 'DISPLACEMENT'}
        if not all(n.type in allowed_types for n in selected):
            return False

        has_ktool_node = any(
            (n.type == 'GROUP' and n.node_tree and (
                n.node_tree.name.startswith(assets.MAP_LOADER_GROUP_NAME) or
                n.node_tree.name.startswith(assets.BSDF_GROUP_NAME) or
                n.node_tree.name.startswith(assets.MAPPING_GROUP_NAME) or
                n.node_tree.name.startswith(assets.PARALLAX_GROUP_NAME)
            )) or n.type == 'BSDF_PRINCIPLED' for n in selected
        )
        return has_ktool_node

    def execute(self, context):
        mat_tree = context.material.node_tree
        selected = context.selected_nodes
        loader_node, bsdf_node, mapping_node, output_node = None, None, None, None
        pow_node = None

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)

        for node in selected:
            if node.type == 'GROUP' and node.node_tree:
                if assets.MAP_LOADER_GROUP_NAME in node.node_tree.name: loader_node = node
                elif assets.BSDF_GROUP_NAME in node.node_tree.name: bsdf_node = node
                elif assets.MAPPING_GROUP_NAME in node.node_tree.name: mapping_node = node
                elif assets.PARALLAX_GROUP_NAME in node.node_tree.name: pow_node = node
            elif node.type == 'BSDF_PRINCIPLED':
                bsdf_node = node
            elif node.type == 'OUTPUT_MATERIAL' and node.is_active_output:
                output_node = node

        can_connect_map_load = mapping_node and loader_node
        can_connect_load_bsdf = loader_node and bsdf_node
        can_connect_bsdf_out = bsdf_node and output_node

        if not (can_connect_map_load or can_connect_load_bsdf or can_connect_bsdf_out):
            self.report({'WARNING'}, "Select at least two connectable nodes.")
            return {'CANCELLED'}

        links = mat_tree.links
        links_created = 0
        report_messages = []
        skipped_load_bsdf_due_to_no_image = False

        if can_connect_map_load:
            count_before = links_created
            if pow_node:
                # Route Vector through Parallax node
                out_sock = mapping_node.outputs.get("Vector")
                in_sock = pow_node.inputs.get("Vector")
                if out_sock and in_sock and not in_sock.is_linked:
                    links.new(out_sock, in_sock)
                    links_created += 1

                out_sock = pow_node.outputs.get("Vector")
                in_sock = loader_node.inputs.get("Vector")
                if out_sock and in_sock and not in_sock.is_linked:
                    links.new(out_sock, in_sock)
                    links_created += 1

                # Connect other mapping outputs directly to Map Loader
                for map_out_name in ["Rotation Angle", "Flip X", "Flip Y"]:
                    out_sock = mapping_node.outputs.get(map_out_name)
                    in_sock = loader_node.inputs.get(map_out_name)
                    if out_sock and in_sock and not in_sock.is_linked:
                        links.new(out_sock, in_sock)
                        links_created += 1
            else:
                for map_out_name, load_in_name in MAPPING_LOADER_SOCKET_MAP.items():
                    out_sock = mapping_node.outputs.get(map_out_name)
                    in_sock = loader_node.inputs.get(load_in_name)
                    if not out_sock or not in_sock or in_sock.is_linked: continue
                    links.new(out_sock, in_sock)
                    links_created += 1
            if links_created > count_before: report_messages.append("Map->Load")

        if can_connect_load_bsdf:
            count_before = links_created
            links_in_block = 0
            
            is_packed_active = False
            packed_socket = loader_node.inputs.get("Use Packed Texture")
            if packed_socket:
                is_packed_active = packed_socket.default_value
                
            packed_keys = {"Roughness", "Metalness", "Ambient Occlusion", "AmbientOcclusion", "Metallic"}

            if bsdf_node.type == 'BSDF_PRINCIPLED':
                for loader_out_name, (cand_inputs, internal_img_node_name) in PRINCIPLED_SOCKET_MAP_CONNECT.items():
                    out_sock = loader_node.outputs.get(loader_out_name)
                    in_sock = None
                    for cand in cand_inputs:
                        if cand in bsdf_node.inputs:
                            in_sock = bsdf_node.inputs.get(cand)
                            break

                    if not out_sock or not in_sock or in_sock.is_linked: continue

                    should_connect = False
                    if is_packed_active and internal_img_node_name in packed_keys:
                        should_connect = True 
                    else:
                        should_connect = utils.has_internal_image(loader_node.node_tree, internal_img_node_name, kw_map)

                    if not should_connect:
                        skipped_load_bsdf_due_to_no_image = True
                        continue

                    links.new(out_sock, in_sock)
                    links_created += 1
                    links_in_block += 1

                # Normal map handling for Principled BSDF
                norm_out = loader_node.outputs.get("Normal")
                norm_in = bsdf_node.inputs.get("Normal")
                if norm_out and norm_in and not norm_in.is_linked:
                    if utils.has_internal_image(loader_node.node_tree, "Normal", kw_map):
                        # Find existing Normal Map node or create a new one
                        normal_map_node = next((n for n in mat_tree.nodes if n.type == 'NORMAL_MAP'), None)
                        if not normal_map_node:
                            normal_map_node = mat_tree.nodes.new('ShaderNodeNormalMap')
                            normal_map_node.name = "Normal Map"
                            normal_map_node.location = (bsdf_node.location.x - 380, bsdf_node.location.y - 180)
                        
                        if not normal_map_node.inputs['Color'].is_linked:
                            links.new(norm_out, normal_map_node.inputs['Color'])
                            links_created += 1
                            links_in_block += 1
                        if not norm_in.is_linked:
                            links.new(normal_map_node.outputs['Normal'], norm_in)
                            links_created += 1
                            links_in_block += 1
            else:
                for loader_out_name, (bsdf_in_name, internal_img_node_name) in SOCKET_MAP_CONNECT.items():
                    out_sock = loader_node.outputs.get(loader_out_name)
                    in_sock = bsdf_node.inputs.get(bsdf_in_name)
                    if not out_sock or not in_sock or in_sock.is_linked: continue
                    
                    should_connect = False
                    
                    if is_packed_active and internal_img_node_name in packed_keys:
                        should_connect = True 
                    else:
                        should_connect = utils.has_internal_image(loader_node.node_tree, internal_img_node_name, kw_map)
                        
                    if not should_connect:
                        skipped_load_bsdf_due_to_no_image = True
                        continue
                        
                    links.new(out_sock, in_sock)
                    links_created += 1
                    links_in_block += 1
                
            if links_in_block > 0: report_messages.append("Load->BSDF")

        if can_connect_bsdf_out:
            count_before = links_created

            if bsdf_node.type == 'BSDF_PRINCIPLED':
                bsdf_out_sock = bsdf_node.outputs.get("BSDF")
                output_in_sock = output_node.inputs.get("Surface")
                if bsdf_out_sock and output_in_sock and not output_in_sock.is_linked:
                    links.new(bsdf_out_sock, output_in_sock)
                    links_created += 1

                # Displacement handling for Principled BSDF / Material Output
                if getattr(prefs, "auto_connect_displacement", True) and loader_node:
                    disp_out = loader_node.outputs.get("Displacement")
                    disp_in = output_node.inputs.get("Displacement")
                    if disp_out and disp_in and not disp_in.is_linked:
                        if utils.has_internal_image(loader_node.node_tree, "Displacement", kw_map):
                            disp_node = next((n for n in mat_tree.nodes if n.type == 'DISPLACEMENT'), None)
                            if not disp_node:
                                disp_node = mat_tree.nodes.new('ShaderNodeDisplacement')
                                disp_node.name = "Displacement"
                                disp_node.location = (output_node.location.x - 290, output_node.location.y - 180)

                            if not disp_node.inputs['Height'].is_linked:
                                links.new(disp_out, disp_node.inputs['Height'])
                                links_created += 1
                            if not disp_in.is_linked:
                                links.new(disp_node.outputs['Displacement'], disp_in)
                                links_created += 1
            else:
                BSDF_OUTPUT_SOCKET_MAP = {
                    "BSDF":           ("Surface",       None),
                    "Displacement":   ("Displacement",  "auto_connect_displacement"),
                    "Volume":         ("Volume",        "auto_connect_volume"),
                    "Thickness":      ("Thickness",     "auto_connect_thickness"),
                }

                for bsdf_out_name, (output_in_name, pref_flag) in BSDF_OUTPUT_SOCKET_MAP.items():
                    if pref_flag and not getattr(prefs, pref_flag, True):
                        continue

                    bsdf_out_sock  = bsdf_node.outputs.get(bsdf_out_name)
                    output_in_sock = output_node.inputs.get(output_in_name)

                    if bsdf_out_sock and output_in_sock and not output_in_sock.is_linked:
                        links.new(bsdf_out_sock, output_in_sock)
                        links_created += 1

            if links_created > count_before:
                report_messages.append("BSDF->Out")

        final_message = ""
        report_type = {'INFO'}

        if links_created > 0:
            final_message = f"Created {links_created} link(s) ({', '.join(report_messages)})."
            if can_connect_load_bsdf and skipped_load_bsdf_due_to_no_image:
                final_message += " (Note: Some maps were empty and not connected)"
        else:
            final_message = "No new links needed."

        self.report(report_type, final_message)
        return {'FINISHED'}


class TML_OT_ResetGroupInputs(Operator):
    """
    Resets all unconnected input sockets of the active
    Node Group to their default values (like pressing Backspace
    on each one).
    """
    bl_idname = "tml.reset_group_inputs"
    bl_label = "Reset Node Group Inputs"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        mat = getattr(context, "material", None)
        space = getattr(context, "space_data", None)
        if not (mat and mat.use_nodes and space and space.type == 'NODE_EDITOR'):
            return False
        
        active_node = context.active_node
        return (active_node is not None and
                active_node.type == 'GROUP' and
                active_node.node_tree is not None)

    def execute(self, context):
        node = context.active_node
        if not node or node.type != 'GROUP' or not node.node_tree:
            return {'CANCELLED'}

        node_tree = node.node_tree
        instance_sockets = node.inputs
        
        reset_count = 0
        
        for iface_item in node_tree.interface.items_tree:
            if iface_item.item_type != 'SOCKET' or iface_item.in_out != 'INPUT':
                continue
            
            inst_sock = None
            for sock in instance_sockets:
                if sock.identifier == iface_item.identifier:
                    inst_sock = sock
                    break
            
            if not inst_sock:
                continue

            if inst_sock.is_linked:
                continue

            if not hasattr(iface_item, 'default_value') or not hasattr(inst_sock, 'default_value'):
                continue

            default_val = iface_item.default_value
            current_val = inst_sock.default_value
            is_same = False
            
            if hasattr(current_val, '__len__') and not isinstance(current_val, str):
                try:
                    is_same = all(abs(a - b) < 0.0001 for a, b in zip(current_val, default_val))
                except (TypeError, ValueError):
                    is_same = False
            else:
                try:
                    is_same = (abs(current_val - default_val) < 0.0001 if isinstance(current_val, float) 
                                else current_val == default_val)
                except (TypeError, ValueError):
                    is_same = False

            if is_same:
                continue

            try:
                inst_sock.default_value = default_val
                reset_count += 1
            except Exception as e:
                print(f"TML Reset Error: Failed to reset '{inst_sock.name}': {e}")

        if reset_count > 0:
            self.report({'INFO'}, f"Reset {reset_count} input(s) on '{node.name}' to default values")
        else:
            self.report({'INFO'}, "All unconnected inputs are already at default values")

        return {'FINISHED'}


class TML_OT_UpdateNodeGroup(Operator):
    """Updates the selected Mapping, BSDF, or Map Loader group to the latest version"""
    bl_idname = "tml.update_node_group"
    bl_label = "Update Node Group"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = getattr(context, "active_node", None)
        return node and node.type == 'GROUP' and node.node_tree and node.node_tree.name.startswith("K-Tools:")

    def execute(self, context):
        node = context.active_node
        old_tree = node.node_tree
        old_tree_name = old_tree.name
        
        base_name = old_tree_name.split(".")[0]

        if any(name in old_tree_name for name in ("Map Loader", "Maps Loader")):
            return self._update_map_loader(context, node, old_tree, old_tree_name)
        else:
            return self._update_generic_group(context, node, old_tree, base_name, old_tree_name)

    def _update_map_loader(self, context, node, old_tree, old_tree_name):
        texture_data = {}
        for inner_node in old_tree.nodes:
            if inner_node.type == 'TEX_IMAGE' and inner_node.image:
                texture_data[inner_node.name] = {
                    'image': inner_node.image,
                    'colorspace': inner_node.image.colorspace_settings.name
                }

        if not old_tree.library:
            try:
                old_tree.name = old_tree_name + "_OLD"
            except AttributeError:
                pass

        asset_name = "K-Tools: Map Loader" 
        
        conflict_tree = bpy.data.node_groups.get(asset_name)
        if conflict_tree and not conflict_tree.library:
            try:
                conflict_tree.name = asset_name + "_CONFLICT_BAK"
            except AttributeError:
                pass

        new_tree_source = assets.ensure_node_group(asset_name, link=False)
        
        if not new_tree_source:
            if not old_tree.library:
                try:
                    old_tree.name = old_tree_name
                except AttributeError:
                    pass
            if conflict_tree and not conflict_tree.library:
                try:
                    conflict_tree.name = asset_name
                except AttributeError:
                    pass
            self.report({'ERROR'}, f"Failed to load '{asset_name}' from assets.")
            return {'CANCELLED'}

        new_tree = new_tree_source.copy()
        if not new_tree.library:
            try:
                new_tree.name = old_tree_name 
            except AttributeError:
                pass

        for inner_node in new_tree.nodes:
            if inner_node.type == 'TEX_IMAGE' and inner_node.name in texture_data:
                data = texture_data[inner_node.name]
                inner_node.image = data['image']
                try:
                    inner_node.image.colorspace_settings.name = data['colorspace']
                except TypeError:
                    pass

        node.node_tree = new_tree

        try:
            if old_tree.users == 0:
                bpy.data.node_groups.remove(old_tree)
        except Exception:
            pass
        try:
            if conflict_tree and conflict_tree.users == 0:
                bpy.data.node_groups.remove(conflict_tree)
        except Exception:
            pass

        self.report({'INFO'}, "Map Loader updated successfully.")
        return {'FINISHED'}

    def _update_generic_group(self, context, node, old_tree, base_name, old_tree_name):
        actual_old_name = old_tree_name
        if not old_tree.library:
            try:
                old_tree.name = old_tree_name + "_OLD"
                actual_old_name = old_tree.name 
            except AttributeError:
                pass

        conflict_tree = bpy.data.node_groups.get(base_name)
        if conflict_tree and not conflict_tree.library:
            try:
                conflict_tree.name = base_name + "_CONFLICT_BAK"
            except AttributeError:
                pass

        new_tree = assets.ensure_node_group(base_name, link=False)

        if not new_tree:
            if not old_tree.library:
                try: 
                    old_tree.name = old_tree_name 
                except (AttributeError, ReferenceError): 
                    pass
                
            if conflict_tree and not conflict_tree.library:
                try:
                    conflict_tree.name = base_name
                except (AttributeError, ReferenceError):
                    pass
                
            self.report({'ERROR'}, "Failed to load the new node group from assets.")
            return {'CANCELLED'}

        swap_count = utils.hot_swap_node_group(actual_old_name, new_tree)
        
        if not new_tree.library:
            try:
                new_tree.name = base_name
            except AttributeError:
                pass

        try:
            if conflict_tree and conflict_tree.users == 0:
                bpy.data.node_groups.remove(conflict_tree)
        except (Exception, ReferenceError):
            pass

        try:
            if old_tree.users == 0:
                bpy.data.node_groups.remove(old_tree)
        except (Exception, ReferenceError):
            pass

        self.report({'INFO'}, f"Updated '{base_name}' in {swap_count} nodes across all materials.")
        return {'FINISHED'}
