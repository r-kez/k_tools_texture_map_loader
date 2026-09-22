import bpy
from bpy.types import Operator
from .. import utils
from ..tool_properties import TML_ToolProperties

class TML_OT_GetBatchSettings(Operator):
    bl_idname = "tml.get_batch_settings"
    bl_label = "Get Batch Settings"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        """Verifica se há uma árvore alvo (material ou grupo)."""
        return utils.get_target_node_tree(context) is not None

    def execute(self, context):
        target_tree = utils.get_target_node_tree(context)
        if not target_tree:
            return {'CANCELLED'}

        image_nodes = utils.get_sorted_image_nodes(target_tree, context)
        tool_props = context.scene.tml_tool_props

        if not image_nodes:
            self.report({'ERROR'}, "No Image Nodes found in target tree.")
            return {'CANCELLED'}

        source_node = image_nodes[0]

        try:
            prop_interp = TML_ToolProperties.__annotations__['interpolation']
            prop_proj = TML_ToolProperties.__annotations__['projection']
            prop_blend = TML_ToolProperties.__annotations__['projection_blend']
            prop_ext = TML_ToolProperties.__annotations__['extension']
            prop_source = TML_ToolProperties.__annotations__.get('image_source')
        except: 
            self.report({'ERROR'}, "Tool props definition error.")
            return {'CANCELLED'}
            
        update_interp = prop_interp.keywords.get('update')
        update_proj = prop_proj.keywords.get('update')
        update_blend = prop_blend.keywords.get('update')
        update_ext = prop_ext.keywords.get('update')
        update_source = prop_source.keywords.get('update') if prop_source else None
        
        if update_interp: prop_interp.keywords['update'] = None
        if update_proj: prop_proj.keywords['update'] = None
        if update_blend: prop_blend.keywords['update'] = None
        if update_ext: prop_ext.keywords['update'] = None
        if update_source: prop_source.keywords['update'] = None
        
        try:
            tool_props.interpolation = source_node.interpolation
            tool_props.projection = source_node.projection
            tool_props.projection_blend = source_node.projection_blend
            tool_props.extension = source_node.extension
            if source_node.image and hasattr(source_node.image, "source"):
                tool_props.image_source = source_node.image.source
        finally:
            if update_interp: prop_interp.keywords['update'] = update_interp
            if update_proj: prop_proj.keywords['update'] = update_proj
            if update_blend: prop_blend.keywords['update'] = update_blend
            if update_ext: prop_ext.keywords['update'] = update_ext
            if update_source: prop_source.keywords['update'] = update_source
            
        self.report({'INFO'}, f"Copied settings from '{source_node.name}'")
        return {'FINISHED'}


class TML_OT_ApplyBatchSettings(Operator):
    """
    Aplica manualmente as configurações de lote aos nós na árvore alvo.
    """
    bl_idname = "tml.apply_batch_settings"
    bl_label = "Apply Batch Settings"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        """Verifica se há uma árvore alvo."""
        return utils.get_target_node_tree(context) is not None

    def execute(self, context):
        tool_props = context.scene.tml_tool_props

        target_tree = utils.get_target_node_tree(context)
        if not target_tree:
            self.report({'ERROR'}, "No target node tree found.")
            return {'CANCELLED'}

        if tool_props.recursive_search:
            image_nodes = utils.find_image_nodes_recursive(target_tree, tool_props.recursion_depth)
        else:
            image_nodes = utils.find_image_nodes_in_tree(target_tree)

        if not image_nodes:
            self.report({'INFO'}, "No Image Nodes found in target tree.")
            return {'CANCELLED'}

        count = 0
        for node in image_nodes:
            try:
                node.interpolation = tool_props.interpolation
                node.projection = tool_props.projection
                if node.projection == 'BOX':
                    node.projection_blend = tool_props.projection_blend
                node.extension = tool_props.extension
                if node.image and hasattr(node.image, "source"):
                    node.image.source = tool_props.image_source
                count += 1
            except Exception as e:
                print(f"TML Apply Error on {node.name}: {e}")

        self.report({'INFO'}, f"Applied settings to {count} nodes.")
        return {'FINISHED'}


class TML_OT_ApplyMaterialSettings(Operator):
    """Applies default material settings defined in Add-on Preferences"""
    bl_idname = "tml.apply_material_settings"
    bl_label = "Apply Material Settings"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        space = getattr(context, "space_data", None)
        if not space or space.type != 'NODE_EDITOR' or getattr(space, "tree_type", "") != 'ShaderNodeTree':
            return False
        mat = utils.get_material_from_context(context)
        return mat is not None

    def execute(self, context):
        mat = utils.get_material_from_context(context)
        prefs = utils.get_addon_preferences(context)
        
        if not mat or not prefs:
            return {'CANCELLED'}

        # ==========================================
        # 1. EEVEE & GLOBAL SETTINGS
        # ==========================================
        if hasattr(mat, "displacement_method"):
            mat.displacement_method = prefs.default_disp_method
        if hasattr(mat, "max_vertex_displacement"):
            mat.max_vertex_displacement = prefs.displacement_max_distance

        if hasattr(mat, "use_backface_culling"): 
            mat.use_backface_culling = prefs.use_backface_culling
        if hasattr(mat, "use_backface_culling_shadow"): 
            mat.use_backface_culling_shadow = prefs.use_backface_culling_shadow
        if hasattr(mat, "use_backface_culling_lightprobe_volume"): 
            mat.use_backface_culling_lightprobe_volume = prefs.use_backface_culling_light_probe

        if hasattr(mat, "surface_render_method"): # Blender 4.2+ (EEVEE Next)
            try:
                mat.surface_render_method = prefs.default_render_method
            except TypeError: pass
            if hasattr(mat, "use_transparent_shadow"):
                mat.use_transparent_shadow = prefs.use_transparent_shadows
                
        elif hasattr(mat, "blend_method"): # Blender 4.1 ou inferior (Legacy)
            try:
                mat.blend_method = prefs.default_render_method
                if prefs.use_transparent_shadows and prefs.default_render_method != 'OPAQUE':
                    mat.shadow_method = 'HASHED'
                else:
                    mat.shadow_method = 'OPAQUE'
            except TypeError: pass

        if hasattr(mat, "use_raytrace_refraction"): 
            mat.use_raytrace_refraction = prefs.use_raytraced_transmission
        if hasattr(mat, "thickness_mode"): 
            mat.thickness_mode = prefs.thickness_mode
        if hasattr(mat, "volume_intersection_method"): 
            mat.volume_intersection_method = prefs.volume_intersection_method

        # ==========================================
        # 2. CYCLES SETTINGS
        # ==========================================
        if hasattr(mat, "cycles"):
            cy = mat.cycles
            
            if hasattr(cy, "displacement_method"): 
                cy.displacement_method = prefs.default_disp_method
            if hasattr(cy, "use_transparent_shadow"): 
                cy.use_transparent_shadow = prefs.use_transparent_shadows
            if hasattr(cy, "emission_sampling"): 
                cy.emission_sampling = prefs.emission_sampling
            if hasattr(cy, "use_bump_map_correction"): 
                cy.use_bump_map_correction = prefs.bump_map_correction
            if hasattr(cy, "volume_sampling"): 
                cy.volume_sampling = prefs.volume_sampling
            if hasattr(cy, "volume_interpolation"): 
                cy.volume_interpolation = prefs.volume_interpolation

        self.report({'INFO'}, "Material settings applied successfully.")
        return {'FINISHED'}
