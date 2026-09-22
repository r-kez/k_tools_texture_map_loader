import bpy
from bpy.types import Operator
from .. import utils
from ..preferences import get_addon_asset_path, is_asset_library_registered

class TML_OT_ToggleAssetLibrary(Operator):
    """Registers or unregisters the K-Tools asset library in Blender. Not mandatory"""
    bl_idname = "tml.toggle_asset_library"
    bl_label = "Toggle Asset Library"
    bl_options = {'REGISTER'}

    def execute(self, context):
        lib_name = "K-Tools Assets"
        asset_path = get_addon_asset_path()
        prefs = context.preferences.filepaths

        if is_asset_library_registered(lib_name):
            idx = prefs.asset_libraries.find(lib_name)
            if idx != -1:
                bpy.ops.preferences.asset_library_remove(index=idx)
                self.report({'INFO'}, f"Removed '{lib_name}' from Asset Browser.")
        else:
            bpy.ops.preferences.asset_library_add(directory=asset_path)
            if prefs.asset_libraries:
                prefs.asset_libraries[-1].name = lib_name
                
            self.report({'INFO'}, f"Registered '{lib_name}' to Asset Browser.")

        bpy.ops.wm.save_userpref()
        return {'FINISHED'}


class TML_OT_RegisterShortcut(Operator):
    """Restore the One-Click Setup shortcut to default (Alt + T)"""
    bl_idname = "tml.register_shortcut"
    bl_label = "Restore Default Shortcut"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        wm = context.window_manager
        kc = wm.keyconfigs.addon
        if not kc:
            self.report({'WARNING'}, "Addon keyconfig not found. Shortcut might not work in this Blender version.")
            return {'CANCELLED'}

        km = kc.keymaps.new(name='Node Editor', space_type='NODE_EDITOR')
        
        kmi = None
        for item in km.keymap_items:
            if item.idname == "tml.one_click_setup":
                kmi = item
                break
        
        if kmi:
            km.keymap_items.remove(kmi)
            self.report({'INFO'}, "Shortcut restored to default (Alt + T).")
        else:
            self.report({'INFO'}, "Shortcut 'Alt + T' registered.")
            
        km.keymap_items.new("tml.one_click_setup", 'T', 'PRESS', alt=True)
            
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'PREFERENCES':
                    area.tag_redraw()
                    
        return {'FINISHED'}


class TML_OT_RegisterReloadShortcut(Operator):
    """Restore the Reload Material Textures shortcut to default (Alt + R)"""
    bl_idname = "tml.register_reload_shortcut"
    bl_label = "Restore Default Reload Shortcut"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        wm = context.window_manager
        kc = wm.keyconfigs.addon
        if not kc:
            self.report({'WARNING'}, "Addon keyconfig not found. Shortcut might not work in this Blender version.")
            return {'CANCELLED'}

        km = kc.keymaps.new(name='Node Editor', space_type='NODE_EDITOR')
        
        kmi = None
        for item in km.keymap_items:
            if item.idname == "tml.reload_material_textures":
                kmi = item
                break
        
        if kmi:
            km.keymap_items.remove(kmi)
            self.report({'INFO'}, "Shortcut restored to default (Alt + R).")
        else:
            self.report({'INFO'}, "Shortcut 'Alt + R' registered.")
            
        km.keymap_items.new("tml.reload_material_textures", 'R', 'PRESS', alt=True)
            
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'PREFERENCES':
                    area.tag_redraw()
                    
        return {'FINISHED'}


class TML_OT_PackTextures(Operator):
    """Fuses internal AO, Roughness, and Metallic images into a single ORM map"""
    bl_idname = "tml.pack_textures"
    bl_label = "Pack Textures to ORM"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        space = getattr(context, "space_data", None)
        if not space or getattr(space, "tree_type", "") != 'ShaderNodeTree':
            return False

        node = getattr(context, "active_node", None)
        if node and utils.is_map_loader_node(node):
            return True

        return utils.find_map_loader_node(context) is not None

    def execute(self, context):
        node = getattr(context, "active_node", None)
        if not node or not utils.is_map_loader_node(node):
            node = utils.find_map_loader_node(context)

        if not node or not utils.is_map_loader_node(node):
            self.report({'WARNING'}, "Please select a K-Tools Map Loader node.")
            return {'CANCELLED'}

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        inner_tree = node.node_tree

        ao_img, rough_img, metal_img = None, None, None
        packed_node = None

        for n in inner_tree.nodes:
            if n.type == 'TEX_IMAGE':
                key, _ = utils.get_node_map_info(n, kw_map)
                if key == "AmbientOcclusion": ao_img = n.image
                elif key == "Roughness": rough_img = n.image
                elif key in ["Metalness", "Metallic"]: metal_img = n.image
                elif key == "Packed": packed_node = n

        if not ao_img and not rough_img and not metal_img:
            self.report({'WARNING'}, "No AO, Roughness, or Metallic images found in this Loader.")
            return {'CANCELLED'}

        mat = getattr(context, "material", None)
        mat_name = mat.name if mat else "Material"
        out_name = f"{mat_name}_ORM"

        save_disk = prefs.save_packed_to_disk if prefs else True
        pack_blend = prefs.pack_to_blend if prefs else False
        
        packed_img = utils.generate_packed_map(
            ao_img, rough_img, metal_img, 
            output_name=out_name, 
            save_to_disk=save_disk, 
            pack_to_blend=pack_blend
        )

        if not packed_img:
            self.report({'ERROR'}, "Failed to generate packed map.")
            return {'CANCELLED'}

        if packed_node:
            packed_node.image = packed_img

        pack_socket = node.inputs.get("Use Packed Texture")
        if pack_socket:
            pack_socket.default_value = True

        self.report({'INFO'}, f"Successfully created and assigned '{out_name}'.")
        return {'FINISHED'}
