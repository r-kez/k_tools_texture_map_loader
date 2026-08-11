import bpy
from bpy.types import Operator
from .. import assets
from .. import utils

class TML_OT_ConvertPrincipledToKTools(Operator):
    """Converts selected Principled BSDF to K-Tools BSDF keeping links and values"""
    bl_idname = "tml.convert_principled"
    bl_label = "Convert to K-Tools BSDF"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = getattr(context, "active_node", None)
        space = getattr(context, "space_data", None)
        return (node and node.type == 'BSDF_PRINCIPLED' and 
                space and getattr(space, "tree_type", "") == 'ShaderNodeTree')

    def execute(self, context):
        tree = context.space_data.node_tree
        old_node = context.active_node

        bsdf_group = assets.ensure_node_group("K-Tools: BSDF", link=False)
        if not bsdf_group:
            self.report({'ERROR'}, "K-Tools: BSDF group not found.")
            return {'CANCELLED'}

        new_node = tree.nodes.new('ShaderNodeGroup')
        new_node.node_tree = bsdf_group
        new_node.location = old_node.location
        new_node.width = old_node.width
        new_node.name = "K-Tools: BSDF"

        socket_map = {
            "Transmission Weight": "Transmission",
            "Specular IOR Level": "Specular",
            "Emission Color": "Emission",
            "Metallic": "Metalness",
            "Roughness": "Roughness",
        }

        for old_in in old_node.inputs:
            target_name = socket_map.get(old_in.name, old_in.name)
            new_in = new_node.inputs.get(target_name)
            
            if not new_in:
                continue

            if old_in.is_linked:
                for link in old_in.links:
                    tree.links.new(link.from_socket, new_in)
            else:
                try:
                    new_in.default_value = old_in.default_value
                except Exception:
                    pass 

        old_out = old_node.outputs.get("BSDF")
        new_out = new_node.outputs.get("BSDF")
        
        if old_out and new_out:
            for link in old_out.links:
                tree.links.new(new_out, link.to_socket)

        tree.nodes.remove(old_node)
        tree.nodes.active = new_node
        new_node.select = True

        self.report({'INFO'}, "Converted Principled BSDF to K-Tools BSDF.")
        return {'FINISHED'}


class TML_OT_ConvertKToolsToPrincipled(Operator):
    """Converts selected K-Tools BSDF to Principled BSDF keeping links and values"""
    bl_idname = "tml.convert_ktools_to_principled"
    bl_label = "Convert to Principled BSDF"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = getattr(context, "active_node", None)
        space = getattr(context, "space_data", None)
        return (node and node.type == 'GROUP' and node.node_tree and
                assets.BSDF_GROUP_NAME in node.node_tree.name and
                space and getattr(space, "tree_type", "") == 'ShaderNodeTree')

    def execute(self, context):
        tree = context.space_data.node_tree
        old_node = context.active_node

        new_node = tree.nodes.new('ShaderNodeBsdfPrincipled')
        new_node.location = old_node.location
        new_node.width = old_node.width
        new_node.name = "Principled BSDF"

        socket_map = {
            "Transmission": ["Transmission Weight", "Transmission"],
            "Specular": ["Specular IOR Level", "Specular"],
            "Emission": ["Emission Color", "Emission"],
            "Metalness": ["Metallic", "Metalness"],
            "Roughness": ["Roughness"],
            "Base Color": ["Base Color"],
            "Alpha": ["Alpha"],
            "Subsurface Weight": ["Subsurface Weight", "Subsurface"],
            "Normal": ["Normal"],
        }

        for old_in in old_node.inputs:
            candidates = socket_map.get(old_in.name, [old_in.name])
            new_in = None
            for cand in candidates:
                if cand in new_node.inputs:
                    new_in = new_node.inputs.get(cand)
                    break

            if not new_in:
                continue

            if old_in.name == "Normal" and old_in.is_linked:
                normal_map_node = tree.nodes.new('ShaderNodeNormalMap')
                normal_map_node.location = (new_node.location.x - 220, new_node.location.y - 150)
                for link in old_in.links:
                    tree.links.new(link.from_socket, normal_map_node.inputs['Color'])
                tree.links.new(normal_map_node.outputs['Normal'], new_in)
            elif old_in.is_linked:
                for link in old_in.links:
                    tree.links.new(link.from_socket, new_in)
            else:
                try:
                    new_in.default_value = old_in.default_value
                except Exception:
                    pass 

        old_out = old_node.outputs.get("BSDF")
        new_out = new_node.outputs.get("BSDF")
        
        if old_out and new_out:
            for link in old_out.links:
                tree.links.new(new_out, link.to_socket)

        # Handle Displacement passthrough conversion
        old_disp_in = old_node.inputs.get("Displacement")
        old_disp_out = old_node.outputs.get("Displacement")
        if old_disp_in and old_disp_out and old_disp_in.is_linked and old_disp_out.is_linked:
            disp_source = old_disp_in.links[0].from_socket
            disp_dest = old_disp_out.links[0].to_socket
            disp_node = tree.nodes.new('ShaderNodeDisplacement')
            disp_node.name = "Displacement"
            disp_node.location = (new_node.location.x, new_node.location.y - 250)
            tree.links.new(disp_source, disp_node.inputs['Height'])
            tree.links.new(disp_node.outputs['Displacement'], disp_dest)

        tree.nodes.remove(old_node)
        tree.nodes.active = new_node
        new_node.select = True

        self.report({'INFO'}, "Converted K-Tools BSDF to Principled BSDF.")
        return {'FINISHED'}


class TML_OT_ConvertImagesToLoader(Operator):
    bl_idname = "tml.convert_images"
    bl_label = "Convert Images to Loader"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        space = getattr(context, "space_data", None)
        mat = getattr(context, "material", None)
        return (space and getattr(space, "tree_type", "") == 'ShaderNodeTree' and 
                mat is not None)

    def execute(self, context):
        tree = context.space_data.node_tree
        tool_props = context.scene.tml_tool_props
        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        
        bsdf_node = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED' or (n.type == 'GROUP' and "BSDF" in (n.node_tree.name if n.node_tree else ""))), None)

        extracted_images, nodes_to_delete, vector_source = utils.extract_material_images(tree, bsdf_node, kw_map)

        if not extracted_images:
            self.report({'WARNING'}, "No images found to convert.")
            return {'CANCELLED'}

        bpy.ops.tml.add_map_loader_node('EXEC_DEFAULT', append_unique=True)
        n_load = context.active_node
        
        node_map = {}
        for node in n_load.node_tree.nodes:
            if node.type == 'TEX_IMAGE':
                map_info = utils.get_node_map_info(node, kw_map)
                map_type = map_info[0]
                if map_type != "Unknown" and map_type not in node_map:
                    node_map[map_type] = node

        for map_key, img in extracted_images.items():
            target_node = node_map.get(map_key)
            
            if target_node:
                map_info = utils.get_node_map_info(target_node, kw_map)
                data_type = map_info[1]
                
                target_node.image = img
                
                target_node.interpolation = tool_props.interpolation
                target_node.projection = tool_props.projection
                if target_node.projection == 'BOX': 
                    target_node.projection_blend = tool_props.projection_blend
                target_node.extension = tool_props.extension
                
                target_cs = prefs.color_space_color if data_type == 'COLOR' else prefs.color_space_utility
                try:
                    cs_exists = any(cs.identifier == target_cs for cs in img.colorspace_settings.bl_rna.properties["name"].enum_items)
                    if cs_exists: 
                        img.colorspace_settings.name = target_cs
                except Exception: 
                    pass

        for n in nodes_to_delete:
            try: tree.nodes.remove(n)
            except Exception: pass

        if bsdf_node:
            n_load.location = (bsdf_node.location.x - 350, bsdf_node.location.y)
        
        for node in tree.nodes: 
            node.select = False
            
        n_load.select = True
        selected_list = [n_load]

        if bsdf_node: 
            bsdf_node.select = True
            selected_list.append(bsdf_node)
        
        tree.nodes.active = n_load

        with context.temp_override(active_node=n_load, selected_nodes=selected_list):
            try:
                bpy.ops.tml.connect_groups('EXEC_DEFAULT')
            except RuntimeError:
                self.report({'WARNING'}, "Nodes converted, but auto-connect failed.")

        self.report({'INFO'}, f"Converted {len(extracted_images)} images into Map Loader.")
        return {'FINISHED'}
