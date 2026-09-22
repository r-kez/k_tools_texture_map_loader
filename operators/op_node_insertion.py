import bpy
from mathutils import Vector
from bpy.props import StringProperty, BoolProperty
from bpy.types import Operator
from .. import assets
from .. import utils

# --- Variáveis Globais para Rastrear Posição ---
last_added_node_location = None
last_view_center = None
NODE_OFFSET_Y = -100
VIEW_CENTER_RESET_THRESHOLD = 50.0
DEFAULT_NODE_WIDTH = 250.0

def get_node_editor_view_center(context):
    """
    Encontra o centro da visão 2D do Node Editor ativo no espaço
    de coordenadas correto para 'node.location'.
    Retorna um Vector((x, y)) ou Vector((0, 0)).
    """
    area = context.area
    if area and area.type == 'NODE_EDITOR':
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region:
            cx = region.width / 2
            cy = region.height / 2
            view_center_co = region.view2d.region_to_view(cx, cy)
            return Vector(view_center_co)
    return Vector((0.0, 0.0))


class TML_OT_AddAssetGroupBase(Operator):
    """Classe base para operadores que adicionam node groups."""
    bl_idname = "tml.add_asset_group_base"
    bl_label = "Add Asset Group Base"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    group_name_to_add: StringProperty() # type: ignore
    append_unique: BoolProperty(default=False) # type: ignore

    @classmethod
    def poll(cls, context):
        mat = getattr(context, "material", None)
        return mat is not None and mat.use_nodes

    def execute(self, context):
        global last_added_node_location
        global last_view_center

        active_mat = context.material
        if not active_mat or not active_mat.use_nodes:
            self.report({'ERROR'}, "No active material selected.")
            return {'CANCELLED'}

        node_group = None
        if self.append_unique:
            node_group = assets.append_unique_node_group(self.group_name_to_add, active_mat.name)
        else:
            node_group = assets.ensure_node_group(self.group_name_to_add, link=False)
        if not node_group:
            self.report({'ERROR'}, f"Failed to load/find node group: {self.group_name_to_add}")
            return {'CANCELLED'}

        mat_tree = active_mat.node_tree
        new_node = mat_tree.nodes.new('ShaderNodeGroup')
        new_node.node_tree = node_group
        new_node.name = node_group.name
        new_node.label = node_group.name.split(':')[-1].strip()
        new_node.width = DEFAULT_NODE_WIDTH

        current_center = get_node_editor_view_center(context)
        apply_offset = False

        if last_view_center and last_added_node_location:
            distance = (current_center - last_view_center).length
            if distance <= VIEW_CENTER_RESET_THRESHOLD:
                apply_offset = True

        if apply_offset:
            target_location = last_added_node_location.copy()
            target_location.y += NODE_OFFSET_Y
        else:
            target_location = current_center.copy()

        new_node.location = target_location

        last_added_node_location = new_node.location.copy()
        last_view_center = current_center.copy()

        for node in mat_tree.nodes: node.select = False
        new_node.select = True
        mat_tree.nodes.active = new_node

        self.report({'INFO'}, f"Added '{node_group.name}' node.")
        return {'FINISHED'}


class TML_OT_AddMappingNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_mapping_node"
    bl_label = "Add Mapping Node"
    group_name_to_add: StringProperty(default=assets.MAPPING_GROUP_NAME) # type: ignore
    append_unique: BoolProperty(default=False) # type: ignore


class TML_OT_AddMapLoaderNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_map_loader_node"
    bl_label = "Add Map Loader Node"
    group_name_to_add: StringProperty(default=assets.MAP_LOADER_GROUP_NAME) # type: ignore
    append_unique: BoolProperty(default=True) # type: ignore


class TML_OT_AddBsdfNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_bsdf_node"
    bl_label = "Add BSDF Node"
    group_name_to_add: StringProperty(default=assets.BSDF_GROUP_NAME) # type: ignore
    append_unique: BoolProperty(default=False) # type: ignore


class TML_OT_AddAdvTrans(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_adv_trans"
    bl_label = "Add Advanced Transparency"
    group_name_to_add: StringProperty(default=assets.ADV_TRANS_GROUP) # type: ignore
    append_unique: BoolProperty(default=False) # type: ignore


class TML_OT_AddAdvNoise(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_adv_noise"
    bl_label = "Add Advanced Noise"
    group_name_to_add: StringProperty(default=assets.ADV_NOISE_GROUP) # type: ignore
    append_unique: BoolProperty(default=False) # type: ignore


class TML_OT_AddParallaxNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_parallax_node"
    bl_label = "Add Parallax Node"
    group_name_to_add: StringProperty(default=assets.PARALLAX_GROUP_NAME) # type: ignore
    append_unique: BoolProperty(default=True) # type: ignore


class TML_OT_SelectMapLoader(Operator):
    """Select and focus the Map Loader node in the Shader Editor"""
    bl_idname = "tml.select_map_loader"
    bl_label = "Select Map Loader"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        mat = utils.get_material_from_context(context)
        return bool(mat and mat.use_nodes and utils.find_map_loader_node(mat))

    def execute(self, context):
        mat = utils.get_material_from_context(context)
        if not mat or not mat.use_nodes:
            self.report({'WARNING'}, "No active material with nodes found.")
            return {'CANCELLED'}

        loader = utils.find_map_loader_node(mat)
        if not loader:
            self.report({'WARNING'}, "No Map Loader node found in this material.")
            return {'CANCELLED'}

        for n in mat.node_tree.nodes:
            n.select = False
        loader.select = True
        mat.node_tree.nodes.active = loader
        self.report({'INFO'}, f"Selected Map Loader: {loader.name}")
        return {'FINISHED'}

