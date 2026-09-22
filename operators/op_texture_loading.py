import bpy
from bpy.props import StringProperty, CollectionProperty, BoolProperty
from bpy.types import Operator, OperatorFileListElement
from .. import utils

class TML_OT_LoadTextureSet(Operator, OperatorFileListElement):
    bl_idname = "tml.load_texture_set"
    bl_label = "Load Texture Set"
    bl_options = {'REGISTER', 'UNDO'}
    
    files: CollectionProperty(type=OperatorFileListElement) # type: ignore
    directory: StringProperty(subtype='DIR_PATH') # type: ignore

    @classmethod
    def poll(cls, context):
        return utils.get_target_node_tree(context) is not None

    def execute(self, context):
        target_tree = utils.get_target_node_tree(context)
        if not target_tree or not self.files: return {'CANCELLED'}

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        files_to_load = utils.filter_redundant_maps(self.files, kw_map, prefs)

        loaded_count, skipped_files, packed_loaded = utils.load_texture_files(context, target_tree, self.directory, files_to_load)

        # Assign displacement to mapping node group if present
        material = utils.get_material_from_context(context)
        disp_assigned = utils.assign_displacement_to_mapping(context, material, self.directory, files_to_load, kw_map, prefs)
        if disp_assigned:
            disp_filename = None
            for f in files_to_load:
                file_map_key, _ = utils.get_file_map_info(f.name, kw_map)
                if file_map_key == "Displacement":
                    disp_filename = f.name
                    break
            if disp_filename and disp_filename in skipped_files:
                skipped_files.remove(disp_filename)
                loaded_count += 1

        active_node = context.active_node
        is_valid_node = active_node and active_node.type == 'GROUP' and active_node.node_tree == target_tree

        if is_valid_node:
            # Tenta executar o Auto-Pack
            if not packed_loaded:
                if utils.attempt_auto_pack(context, active_node, prefs, kw_map):
                    packed_loaded = True # Flag atualizada caso o auto-pack tenha gerado o mapa
            
            # Se já tinha Packed ou gerou um novo, garante que a UI ative o switch
            if packed_loaded and prefs.prefer_packed_map:
                input_sw = active_node.inputs.get("Use Packed Texture")
                if input_sw:
                    input_sw.default_value = True

        report_message = f"Loaded {loaded_count} textures."
        if skipped_files:
            report_message += f" Skipped {len(skipped_files)} files (see console)."
            self.report({'WARNING'}, report_message)
        else:
            self.report({'INFO'}, report_message)

        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


class TML_OT_OneClickSetup(Operator, OperatorFileListElement):
    """Setup material with one click: adds nodes, loads textures, and connects them."""
    bl_idname = "tml.one_click_setup"
    bl_label = "One-Click Setup"
    bl_options = {'REGISTER', 'UNDO'}

    files: CollectionProperty(type=OperatorFileListElement) # type: ignore
    directory: StringProperty(subtype='DIR_PATH') # type: ignore
    
    clear_graph: BoolProperty( # type: ignore
        name="Clear Existing Nodes",
        description="Delete all nodes in the material before setting up (except Material Output)",
        default=True
    )

    @classmethod
    def poll(cls, context):
        mat = getattr(context, "material", None)
        return mat is not None and mat.use_nodes

    def execute(self, context):
        mat_tree = context.material.node_tree
        if not mat_tree or not self.files: return {'CANCELLED'}

        if self.clear_graph:
            for node in list(mat_tree.nodes): 
                if node.type != 'OUTPUT_MATERIAL':
                    mat_tree.nodes.remove(node)

        bpy.ops.tml.add_mapping_node('EXEC_DEFAULT')
        n_map = context.active_node

        # Try to add POM node group if enabled and present in assets
        n_pow = None
        tool_props = context.scene.tml_tool_props
        if tool_props.add_pom:
            try:
                bpy.ops.tml.add_parallax_node('EXEC_DEFAULT')
                n_pow = context.active_node
            except Exception as e:
                print(f"TML Info: Parallax node group not found or could not be loaded: {e}")

        bpy.ops.tml.add_map_loader_node('EXEC_DEFAULT', append_unique=True)
        n_load = context.active_node

        if tool_props.use_principled_bsdf:
            n_bsdf = mat_tree.nodes.new('ShaderNodeBsdfPrincipled')
            n_bsdf.name = "Principled BSDF"
        else:
            bpy.ops.tml.add_bsdf_node('EXEC_DEFAULT')
            n_bsdf = context.active_node

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        files_to_load = utils.filter_redundant_maps(self.files, kw_map, prefs)

        loader_inner_tree = n_load.node_tree
        loaded_count, skipped_files, packed_loaded = utils.load_texture_files(context, loader_inner_tree, self.directory, files_to_load)

        # Assign displacement to Parallax node group if present
        material = utils.get_material_from_context(context)
        disp_assigned = utils.assign_displacement_to_mapping(context, material, self.directory, files_to_load, kw_map, prefs)
        if disp_assigned:
            disp_filename = None
            for f in files_to_load:
                file_map_key, _ = utils.get_file_map_info(f.name, kw_map)
                if file_map_key == "Displacement":
                    disp_filename = f.name
                    break
            if disp_filename and disp_filename in skipped_files:
                skipped_files.remove(disp_filename)
                loaded_count += 1

        # Injeção do Auto-Pack
        if not packed_loaded:
            if utils.attempt_auto_pack(context, n_load, prefs, kw_map):
                packed_loaded = True

        if packed_loaded and prefs.prefer_packed_map:
            input_sw = n_load.inputs.get("Use Packed Texture")
            if input_sw:
                input_sw.default_value = True

        if prefs:
            utils.apply_auto_rename(context.material, n_load, self.directory, files_to_load, prefs, kw_map)

        n_out = None
        for node in mat_tree.nodes: 
            node.select = False
            if node.type == 'OUTPUT_MATERIAL':
                n_out = node
                node.select = True
        
        n_map.select = True
        if n_pow:
            n_pow.select = True
        n_load.select = True
        n_bsdf.select = True
        mat_tree.nodes.active = n_load 

        bpy.ops.tml.connect_groups('EXEC_DEFAULT')

        if tool_props.use_principled_bsdf:
            if n_pow:
                n_map.location = (-1350, 0)
                n_pow.location = (-1000, 0)
                n_load.location = (-650, 0)
                n_bsdf.location = (100, 0)
                if n_out:
                    n_out.location = (750, 0)
            else:
                n_map.location = (-1050, 0)
                n_load.location = (-650, 0)
                n_bsdf.location = (100, 0)
                if n_out:
                    n_out.location = (750, 0)

            normal_map_node = next((n for n in mat_tree.nodes if n.type == 'NORMAL_MAP'), None)
            if normal_map_node:
                normal_map_node.location = (-280, -180)

            disp_node = next((n for n in mat_tree.nodes if n.type == 'DISPLACEMENT'), None)
            if disp_node:
                disp_node.location = (460, -180)
        else:
            if n_pow:
                n_map.location = (-1100, 0)
                n_pow.location = (-800, 0)
                n_load.location = (-500, 0)
                n_bsdf.location = (-200, 0)
                if n_out:
                    n_out.location = (100, 0)
            else:
                n_map.location = (-900, 0)
                n_load.location = (-550, 0)
                n_bsdf.location = (-200, 0)
                if n_out:
                    n_out.location = (150, 0)

        n_map.select = False
        if n_pow:
            n_pow.select = False
        n_bsdf.select = False

        # Keep Map Loader selected and active so it is focused in the UI & Shader Editor
        n_load.select = True
        mat_tree.nodes.active = n_load

        if prefs and getattr(prefs, "auto_apply_settings", True):
            bpy.ops.tml.apply_material_settings('EXEC_DEFAULT')

        self.report({'INFO'}, f"One-Click Setup complete! Loaded {loaded_count} maps.")
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


class TML_OT_CleanImageNodes(Operator):
    """
    Removes the assigned image from all Image Texture nodes
    within the target tree (respecting search mode and recursion).
    """
    bl_idname = "tml.clean_image_nodes"
    bl_label = "Clean All Image Nodes"
    bl_description = "Remove images from all Image Texture nodes in the target (Group/Material)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        """Verifica se há uma árvore alvo."""
        return utils.get_target_node_tree(context) is not None

    def execute(self, context):
        tool_props = context.scene.tml_tool_props
        target_tree = utils.get_target_node_tree(context)

        if not target_tree:
            self.report({'WARNING'}, "No target tree found (check mode).")
            return {'CANCELLED'}

        # Encontrar nós de imagem respeitando as configurações de busca
        if tool_props.recursive_search:
            image_nodes = utils.find_image_nodes_recursive(target_tree, tool_props.recursion_depth)
        else:
            image_nodes = utils.find_image_nodes_in_tree(target_tree)

        if not image_nodes:
            self.report({'INFO'}, f"No Image Texture nodes found in '{target_tree.name}'. Nothing to clean.")
            return {'CANCELLED'}

        cleaned_count = 0
        # Iterar pelos nós encontrados e limpar a propriedade 'image'
        for node in image_nodes:
            if node.image: # Limpar apenas se houver uma imagem
                node.image = None
                cleaned_count += 1

        if cleaned_count > 0:
            self.report({'INFO'}, f"Cleaned images from {cleaned_count} node(s) in '{target_tree.name}'.")
        else:
            # Se nenhum nó tinha imagem para limpar
            self.report({'INFO'}, f"No assigned images found to clean in '{target_tree.name}'.")

        return {'FINISHED'}


class TML_OT_ImageListInfo(Operator):
    """Shows what each icon in the image list means"""
    bl_idname = "tml.image_list_info"
    bl_label = "Icon Legend"
    bl_options = {'REGISTER', 'INTERNAL'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=220)

    def draw(self, context):
        layout = self.layout
        layout.label(text="Image Status Legend:", icon='INFO')
        layout.separator()
        
        col = layout.column(align=True)
        col.label(text="Image successfully loaded", icon='CHECKMARK')
        col.label(text="No image assigned", icon='X')
        col.label(text="Handled by Packed (ORM/ARM) map", icon='LINKED')

    def execute(self, context):
        return {'FINISHED'}


class TML_OT_ReloadMaterialTextures(Operator):
    """
    Reloads all image textures associated with the active material or target tree (like Alt + R).
    """
    bl_idname = "tml.reload_material_textures"
    bl_label = "Reload Material Textures"
    bl_description = "Reload all image files in the current material/node group (Alt + R)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return utils.get_target_node_tree(context) is not None or utils.get_material_from_context(context) is not None

    def execute(self, context):
        tool_props = getattr(context.scene, "tml_tool_props", None)
        recursive = tool_props.recursive_search if tool_props else True
        depth = tool_props.recursion_depth if tool_props else 2

        # Collect target trees: target_tree and material node_tree
        trees_to_search = set()
        target_tree = utils.get_target_node_tree(context)
        if target_tree:
            trees_to_search.add(target_tree)
        mat = utils.get_material_from_context(context)
        if mat and mat.use_nodes and mat.node_tree:
            trees_to_search.add(mat.node_tree)

        images_to_reload = set()
        for tree in trees_to_search:
            if recursive:
                nodes = utils.find_image_nodes_recursive(tree, depth)
            else:
                nodes = utils.find_image_nodes_in_tree(tree)
            for node in nodes:
                if node.image and node.image not in images_to_reload:
                    images_to_reload.add(node.image)

        if not images_to_reload:
            self.report({'INFO'}, "No textures to reload.")
            return {'FINISHED'}

        reloaded_count = 0
        failed_count = 0
        for img in images_to_reload:
            try:
                img.reload()
                reloaded_count += 1
            except Exception as e:
                print(f"TML Warning: Could not reload image '{img.name}': {e}")
                failed_count += 1

        # Force redraw of node editor and 3d views
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type in {'NODE_EDITOR', 'VIEW_3D', 'IMAGE_EDITOR'}:
                    area.tag_redraw()

        msg = f"Reloaded {reloaded_count} texture(s)."
        if failed_count > 0:
            msg += f" ({failed_count} failed - see console)"
            self.report({'WARNING'}, msg)
        else:
            self.report({'INFO'}, msg)

        return {'FINISHED'}
