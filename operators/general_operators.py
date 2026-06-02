import bpy
from mathutils import Vector
from bpy.props import StringProperty, CollectionProperty, BoolProperty
from bpy.types import Operator, OperatorFileListElement
from .. import utils
from ..tool_properties import TML_ToolProperties
from .. import assets
from ..preferences import get_addon_asset_path, is_asset_library_registered
#####################################################################
#
#####################################################################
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
    
    clear_graph: BoolProperty(
        name="Clear Existing Nodes",
        description="Delete all nodes in the material before setting up (except Material Output)",
        default=True
    ) # type: ignore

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

        bpy.ops.tml.add_map_loader_node('EXEC_DEFAULT', append_unique=True)
        n_load = context.active_node

        bpy.ops.tml.add_bsdf_node('EXEC_DEFAULT')
        n_bsdf = context.active_node

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        files_to_load = utils.filter_redundant_maps(self.files, kw_map, prefs)

        loader_inner_tree = n_load.node_tree
        loaded_count, skipped_files, packed_loaded = utils.load_texture_files(context, loader_inner_tree, self.directory, files_to_load)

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
        n_load.select = True
        n_bsdf.select = True
        mat_tree.nodes.active = n_load 

        bpy.ops.tml.connect_groups('EXEC_DEFAULT')

        n_map.location = (-900, 0)
        n_load.location = (-550, 0)
        n_bsdf.location = (-200, 0)
        
        if n_out:
            n_out.location = (150, 0)

        n_map.select = False
        n_load.select = False
        n_bsdf.select = False

        if prefs and getattr(prefs, "auto_apply_settings", True):
            bpy.ops.tml.apply_material_settings('EXEC_DEFAULT')

        self.report({'INFO'}, f"One-Click Setup complete! Loaded {loaded_count} maps.")
        return {'FINISHED'}

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

#####################################################################
#
#####################################################################
class TML_OT_GetBatchSettings(Operator):
    bl_idname = "tml.get_batch_settings"
    bl_label = "Get Batch Settings"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        """Verifica se há uma árvore alvo (material ou grupo)."""
        return utils.get_target_node_tree(context) is not None # USAR NOVA FUNÇÃO

    def execute(self, context):
        target_tree = utils.get_target_node_tree(context) # USAR NOVA FUNÇÃO
        if not target_tree:
            return {'CANCELLED'}

        # Usar 'context' passado para get_sorted_image_nodes
        image_nodes = utils.get_sorted_image_nodes(target_tree, context)
        tool_props = context.scene.tml_tool_props

        if not image_nodes:
            self.report({'ERROR'}, "No Image Nodes found in target tree.")
            return {'CANCELLED'}

        source_node = image_nodes[0]

        # (Lógica de desativar/reativar callbacks permanece a mesma)
        try:
            prop_interp = TML_ToolProperties.__annotations__['interpolation']
            prop_proj = TML_ToolProperties.__annotations__['projection']
            prop_blend = TML_ToolProperties.__annotations__['projection_blend']
            prop_ext = TML_ToolProperties.__annotations__['extension']
        except: self.report({'ERROR'}, "Tool props definition error."); return {'CANCELLED'}
        update_interp = prop_interp.keywords.get('update')
        update_proj = prop_proj.keywords.get('update')
        update_blend = prop_blend.keywords.get('update')
        update_ext = prop_ext.keywords.get('update')
        if update_interp: prop_interp.keywords['update'] = None
        if update_proj: prop_proj.keywords['update'] = None
        if update_blend: prop_blend.keywords['update'] = None
        if update_ext: prop_ext.keywords['update'] = None
        try:
            tool_props.interpolation = source_node.interpolation
            tool_props.projection = source_node.projection
            tool_props.projection_blend = source_node.projection_blend
            tool_props.extension = source_node.extension
        finally:
            if update_interp: prop_interp.keywords['update'] = update_interp
            if update_proj: prop_proj.keywords['update'] = update_proj
            if update_blend: prop_blend.keywords['update'] = update_blend
            if update_ext: prop_ext.keywords['update'] = update_ext
        self.report({'INFO'}, f"Copied settings from '{source_node.name}'")
        return {'FINISHED'}

#####################################################################
#
#####################################################################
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
                count += 1
            except Exception as e:
                print(f"TML Apply Error on {node.name}: {e}")

        self.report({'INFO'}, f"Applied settings to {count} nodes.")
        return {'FINISHED'}


# --- Variáveis Globais para Rastrear Posição ---
last_added_node_location = None
last_view_center = None # NOVO: Armazena o último centro da visão
NODE_OFFSET_Y = -100
# Distância mínima (em unidades do Node Editor) para resetar o offset
VIEW_CENTER_RESET_THRESHOLD = 50.0


# --- Função Auxiliar (Inalterada) ---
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
    # print("TML Warning: Could not find node editor view center, using (0,0).")
    return Vector((0.0, 0.0))

#####################################################################
#
#####################################################################
DEFAULT_NODE_WIDTH = 250.0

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
        # Acessar/Modificar as variáveis globais
        global last_added_node_location
        global last_view_center

        active_mat = context.material
        if not active_mat or not active_mat.use_nodes:
            self.report({'ERROR'}, "No active material selected.")
            return {'CANCELLED'}

        # (Carregamento do node group - inalterado)
        node_group = None
        if self.append_unique:
            node_group = assets.append_map_loader_group(active_mat.name)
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
        apply_offset = False # Flag para saber se aplicamos offset

        # Verificar se a visão mudou significativamente
        if last_view_center and last_added_node_location:
            distance = (current_center - last_view_center).length
            if distance <= VIEW_CENTER_RESET_THRESHOLD:
                # Visão NÃO mudou muito, aplicar offset
                apply_offset = True
            # else: # Visão mudou, NÃO aplicar offset (usará current_center)
                # print(f"TML DEBUG: View moved {distance:.1f} units. Resetting offset.") # Debug

        # Calcular a posição alvo
        if apply_offset:
            # Usar a posição Y do último nó + offset
            target_location = last_added_node_location.copy() # Copiar para não modificar o original
            target_location.y += NODE_OFFSET_Y
            # Manter o X do último nó para alinhar verticalmente
            # target_location.x = last_added_node_location.x # Opcional: Descomentar para alinhar X
        else:
            # Usar o centro da visão atual (sem offset)
            target_location = current_center.copy()

        new_node.location = target_location

        # Salvar a localização deste nó E o centro da visão atual
        last_added_node_location = new_node.location.copy()
        last_view_center = current_center.copy() # Salva o centro usado para este nó
        # --- FIM DA LÓGICA DE POSICIONAMENTO ---

        # (Seleção do nó - inalterada)
        for node in mat_tree.nodes: node.select = False
        new_node.select = True
        mat_tree.nodes.active = new_node

        self.report({'INFO'}, f"Added '{node_group.name}' node.")
        return {'FINISHED'}


# --- Novos Operadores ---
class TML_OT_AddMappingNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_mapping_node"
    bl_label = "Add Mapping Node"
    group_name_to_add: StringProperty(default=assets.MAPPING_GROUP_NAME) # type: ignore
    append_unique: bpy.props.BoolProperty(default=False) # type: ignore

class TML_OT_AddMapLoaderNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_map_loader_node"
    bl_label = "Add Map" \
    " Loader Node"
    group_name_to_add: StringProperty(default=assets.MAP_LOADER_GROUP_NAME) # type: ignore
    append_unique: bpy.props.BoolProperty(default=True) # type: ignore

class TML_OT_AddBsdfNode(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_bsdf_node"
    bl_label = "Add BSDF Node"
    group_name_to_add: StringProperty(default=assets.BSDF_GROUP_NAME) # type: ignore
    append_unique: bpy.props.BoolProperty(default=False) # type: ignore

class TML_OT_AddAdvTrans(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_adv_trans"
    bl_label = "Add Advanced Transparency"
    group_name_to_add: StringProperty(default=assets.ADV_TRANS_GROUP) # type: ignore
    append_unique: bpy.props.BoolProperty(default=False) # type: ignore

class TML_OT_AddAdvNoise(TML_OT_AddAssetGroupBase):
    bl_idname = "tml.add_adv_noise"
    bl_label = "Add Advanced Noise"
    group_name_to_add: StringProperty(default=assets.ADV_NOISE_GROUP) # type: ignore
    append_unique: bpy.props.BoolProperty(default=False) # type: ignore


# HOW TO USE IT
#class TML_OT_AddCustomNode(TML_OT_AddAssetGroupBase):
#    """Wildcard operator to inject any node group for testing/expansion"""
#    bl_idname = "tml.add_custom_node"
#    bl_label = "Add Custom Node"
#    
#    # Redeclaramos as propriedades aqui para garantir que a UI do Blender consiga injetar os valores
#    group_name_to_add: bpy.props.StringProperty() # type: ignore
#    append_unique: bpy.props.BoolProperty(default=False) # type: ignore

### # No seu painel (draw method):
### col = layout.column(align=True)
### 
### # Botão Coringa para o seu nó experimental
### op = col.operator("tml.add_custom_node", text="Add Meu Nó Experimental", icon='NODETREE')
### op.group_name_to_add = "Nome_Exato_do_Grupo_no_seu_Blend_de_Assets"
### op.append_unique = False

#####################################################################
#
#####################################################################
# "Loader Output Name": ("BSDF Input Name", "Internal Image Node Name"),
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
    "Vector": "Vector",               # Saída Mapping : Entrada Loader
    "Rotation Angle": "Rotation Angle", # Saída Mapping : Entrada Loader
    "Flip X": "Flip X",
    "Flip Y": "Flip Y",
}

# --- OPERADOR CONNECT ---
class TML_OT_ConnectGroups(Operator):
    """
    Connects selected K-Tools groups (Mapping > Loader > BSDF)
    and optionally connects BSDF to Material Output.
    Select 2, 3 or 4 nodes (Mapping, Loader, BSDF, Material Output).
    """
    bl_idname = "tml.connect_groups" # Mantendo idname
    bl_label = "Connect Selected Nodes" # Label atualizado
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # Requer material, editor correto
        if not (context.material and context.material.use_nodes and
                context.space_data.type == 'NODE_EDITOR' and
                context.space_data.tree_type == 'ShaderNodeTree'):
            return False

        selected = context.selected_nodes
        count = len(selected)

        # Aceitar 2, 3 ou 4 nós selecionados
        if not (2 <= count <= 4):
            return False

        # Verificar tipos: Apenas GROUP ou OUTPUT_MATERIAL permitidos
        allowed_types = {'GROUP', 'OUTPUT_MATERIAL'}
        if not all(n.type in allowed_types for n in selected):
            return False

        # Verificar se há pelo menos um dos nós K-Tools (para evitar conectar Mapeamento->Output)
        has_ktool_node = any(
            n.type == 'GROUP' and n.node_tree and (
                n.node_tree.name.startswith(assets.MAP_LOADER_GROUP_NAME) or
                n.node_tree.name.startswith(assets.BSDF_GROUP_NAME) or
                n.node_tree.name.startswith(assets.MAPPING_GROUP_NAME)
            ) for n in selected
        )
        return has_ktool_node

    def execute(self, context):
        mat_tree = context.material.node_tree
        selected = context.selected_nodes
        loader_node, bsdf_node, mapping_node, output_node = None, None, None, None

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)

        # 1. Identify nodes
        for node in selected:
            if node.type == 'GROUP' and node.node_tree:
                if assets.MAP_LOADER_GROUP_NAME in node.node_tree.name: loader_node = node
                elif assets.BSDF_GROUP_NAME in node.node_tree.name: bsdf_node = node
                elif assets.MAPPING_GROUP_NAME in node.node_tree.name: mapping_node = node
            elif node.type == 'OUTPUT_MATERIAL' and node.is_active_output: output_node = node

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

        # --- Block 1: Mapping -> Loader ---
        if can_connect_map_load:
            count_before = links_created
            for map_out_name, load_in_name in MAPPING_LOADER_SOCKET_MAP.items():
                out_sock = mapping_node.outputs.get(map_out_name)
                in_sock = loader_node.inputs.get(load_in_name)
                if not out_sock or not in_sock or in_sock.is_linked: continue
                links.new(out_sock, in_sock)
                links_created += 1
            if links_created > count_before: report_messages.append("Map->Load")

        # --- Block 2: Loader -> BSDF (Logic Refined for Packed Mode) ---
        if can_connect_load_bsdf:
            count_before = links_created
            links_in_block = 0
            
            # Check the "Use Packed Texture" state in the node UI
            is_packed_active = False
            packed_socket = loader_node.inputs.get("Use Packed Texture")
            if packed_socket:
                is_packed_active = packed_socket.default_value
                
            # Sockets that are bundled into the Packed texture
            packed_keys = {"Roughness", "Metalness", "Ambient Occlusion", "AmbientOcclusion", "Metallic"}

            for loader_out_name, (bsdf_in_name, internal_img_node_name) in SOCKET_MAP_CONNECT.items():
                out_sock = loader_node.outputs.get(loader_out_name)
                in_sock = bsdf_node.inputs.get(bsdf_in_name)
                if not out_sock or not in_sock or in_sock.is_linked: continue
                
                # Connection Decision
                should_connect = False
                
                if is_packed_active and internal_img_node_name in packed_keys:
                    # FORCED CONNECTION: If Packed is ON, we connect these 3 anyway
                    should_connect = True 
                else:
                    # VETTING: For other maps or Single mode, check if internal image node is populated
                    should_connect = utils.has_internal_image(loader_node.node_tree, internal_img_node_name, kw_map)
                    
                if not should_connect:
                    skipped_load_bsdf_due_to_no_image = True
                    continue
                    
                links.new(out_sock, in_sock)
                links_created += 1
                links_in_block += 1
                
            if links_in_block > 0: report_messages.append("Load->BSDF")

        # --- Block 3: BSDF -> Material Output ---
        if can_connect_bsdf_out:
            count_before = links_created

            # Map each BSDF output to its Material Output socket,
            # paired with the preference flag that gates it (None = always connect)
            BSDF_OUTPUT_SOCKET_MAP = {
                "BSDF":           ("Surface",       None),
                "Displacement":   ("Displacement",  "auto_connect_displacement"),
                "Volume":         ("Volume",        "auto_connect_volume"),
                "Thickness":      ("Thickness",     "auto_connect_thickness"),
            }

            for bsdf_out_name, (output_in_name, pref_flag) in BSDF_OUTPUT_SOCKET_MAP.items():

                # If there's a preference flag, check it — otherwise always connect
                if pref_flag and not getattr(prefs, pref_flag, True):
                    continue

                bsdf_out_sock  = bsdf_node.outputs.get(bsdf_out_name)
                output_in_sock = output_node.inputs.get(output_in_name)

                if bsdf_out_sock and output_in_sock and not output_in_sock.is_linked:
                    links.new(bsdf_out_sock, output_in_sock)
                    links_created += 1

            if links_created > count_before:
                report_messages.append("BSDF->Out")

        # --- Final Report ---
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
        # This operator requires a selected group node
        if not (context.material and context.material.use_nodes and
                context.space_data.type == 'NODE_EDITOR'):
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
        
        # Get the internal socket definitions from the interface
        reset_count = 0
        
        # Iterate through the node group's interface inputs
        for iface_item in node_tree.interface.items_tree:
            # Skip if not an input socket
            if iface_item.item_type != 'SOCKET' or iface_item.in_out != 'INPUT':
                continue
            
            # Find the corresponding instance socket by identifier
            inst_sock = None
            for sock in instance_sockets:
                if sock.identifier == iface_item.identifier:
                    inst_sock = sock
                    break
            
            if not inst_sock:
                continue

            # Skip sockets that are connected
            if inst_sock.is_linked:
                continue

            # Check if the socket type supports default_value
            if not hasattr(iface_item, 'default_value') or not hasattr(inst_sock, 'default_value'):
                continue

            # Get the default value from the interface
            default_val = iface_item.default_value

            # Check if current value is already at default
            current_val = inst_sock.default_value
            is_same = False
            
            # Handle different value types
            if hasattr(current_val, '__len__') and not isinstance(current_val, str):
                # Vector/Color types - compare each component
                try:
                    is_same = all(abs(a - b) < 0.0001 for a, b in zip(current_val, default_val))
                except (TypeError, ValueError):
                    is_same = False
            else:
                # Scalar types (float, int, bool)
                try:
                    is_same = (abs(current_val - default_val) < 0.0001 if isinstance(current_val, float) 
                                else current_val == default_val)
                except (TypeError, ValueError):
                    is_same = False

            if is_same:
                continue

            # Reset the value
            try:
                inst_sock.default_value = default_val
                reset_count += 1
            except Exception as e:
                print(f"TML Reset Error: Failed to reset '{inst_sock.name}': {e}")

        # Report results
        if reset_count > 0:
            self.report({'INFO'}, f"Reset {reset_count} input(s) on '{node.name}' to default values")
        else:
            self.report({'INFO'}, "All unconnected inputs are already at default values")

        return {'FINISHED'}

class TML_OT_UpdateNodeGroup(bpy.types.Operator):
    """Updates the selected Mapping, BSDF, or Map Loader group to the latest version"""
    bl_idname = "tml.update_node_group"
    bl_label = "Update Node Group"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = context.active_node
        return node and node.type == 'GROUP' and node.node_tree and node.node_tree.name.startswith("K-Tools:")

    def execute(self, context):
        node = context.active_node
        old_tree = node.node_tree
        old_tree_name = old_tree.name
        
        # Get base name without suffixes (e.g., "K-Tools: BSDF" from "K-Tools: BSDF.001")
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

        # Rename the old tree to isolate it
        old_tree.name = old_tree_name + "_OLD"

        asset_name = "K-Tools: Map Loader" 
        
        # Move any orphaned base groups out of the way to force a fresh append from disk
        conflict_tree = bpy.data.node_groups.get(asset_name)
        if conflict_tree:
            conflict_tree.name = asset_name + "_CONFLICT_BAK"

        new_tree_source = assets.ensure_node_group(asset_name, link=False)
        
        if not new_tree_source:
            # Revert names on failure
            old_tree.name = old_tree_name
            if conflict_tree:
                conflict_tree.name = asset_name
            self.report({'ERROR'}, f"Failed to load '{asset_name}' from assets.")
            return {'CANCELLED'}

        new_tree = new_tree_source.copy()
        
        # Restore the exact name (including .001 if present) to the new active node
        new_tree.name = old_tree_name 

        for inner_node in new_tree.nodes:
            if inner_node.type == 'TEX_IMAGE' and inner_node.name in texture_data:
                data = texture_data[inner_node.name]
                inner_node.image = data['image']
                try:
                    inner_node.image.colorspace_settings.name = data['colorspace']
                except TypeError:
                    pass

        node.node_tree = new_tree

        # Memory cleanup
        if old_tree.users == 0:
            bpy.data.node_groups.remove(old_tree)
        if conflict_tree and conflict_tree.users == 0:
            bpy.data.node_groups.remove(conflict_tree)

        self.report({'INFO'}, "Map Loader updated successfully.")
        return {'FINISHED'}

    def _update_generic_group(self, context, node, old_tree, base_name, old_tree_name):
        old_tree.name = old_tree_name + "_OLD"
        actual_old_name = old_tree.name 

        conflict_tree = bpy.data.node_groups.get(base_name)
        if conflict_tree:
            conflict_tree.name = base_name + "_CONFLICT_BAK"

        new_tree = assets.ensure_node_group(base_name, link=False)

        if not new_tree:
            try: 
                old_tree.name = old_tree_name 
            except ReferenceError: 
                pass
                
            try:
                if conflict_tree: 
                    conflict_tree.name = base_name
            except ReferenceError:
                pass
                
            self.report({'ERROR'}, "Failed to load the new node group from assets.")
            return {'CANCELLED'}

        swap_count = utils.hot_swap_node_group(actual_old_name, new_tree)
        new_tree.name = base_name

        # Safe memory cleanup using EAFP (Easier to ask for forgiveness than permission)
        try:
            if conflict_tree and conflict_tree.users == 0:
                bpy.data.node_groups.remove(conflict_tree)
        except ReferenceError:
            pass

        try:
            if old_tree.users == 0:
                bpy.data.node_groups.remove(old_tree)
        except ReferenceError:
            pass

        self.report({'INFO'}, f"Updated '{base_name}' in {swap_count} nodes across all materials.")
        return {'FINISHED'}


class TML_OT_ConvertPrincipledToKTools(bpy.types.Operator):
    bl_idname = "tml.convert_principled"
    bl_label = "Convert to K-Tools BSDF"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = context.active_node
        return node and node.type == 'BSDF_PRINCIPLED' and context.space_data.tree_type == 'ShaderNodeTree'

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

        # Blender 4.0+ socket name fallbacks
        socket_map = {
            #"Transmission Weight": "Transmission",
            #"Specular IOR Level": "Specular",
            #"Emission Color": "Emission Color"
            "Metallic": "Metalness"
        }

        # Transfer inputs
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

        # Transfer outputs
        old_out = old_node.outputs.get("BSDF")
        new_out = new_node.outputs.get("BSDF")
        
        if old_out and new_out:
            for link in old_out.links:
                tree.links.new(new_out, link.to_socket)

        tree.nodes.remove(old_node)
        
        tree.nodes.active = new_node
        new_node.select = True

        self.report({'INFO'}, "Successfully converted Principled BSDF to K-Tools BSDF.")
        return {'FINISHED'}

class TML_OT_ConvertPrincipledToKTools(bpy.types.Operator):
    """Converts selected Principled BSDF to K-Tools BSDF keeping links and values"""
    bl_idname = "tml.convert_principled"
    bl_label = "Convert to K-Tools BSDF"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        node = context.active_node
        return node and node.type == 'BSDF_PRINCIPLED' and context.space_data.tree_type == 'ShaderNodeTree'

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
            "Emission Color": "Emission"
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

class TML_OT_ConvertImagesToLoader(bpy.types.Operator):
    bl_idname = "tml.convert_images"
    bl_label = "Convert Images to Loader"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.space_data.tree_type == 'ShaderNodeTree' and context.material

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
        
        # 1. Mapeia os nós internos exatamente como o load_texture_files faz
        node_map = {}
        for node in n_load.node_tree.nodes:
            if node.type == 'TEX_IMAGE':
                map_info = utils.get_node_map_info(node, kw_map)
                map_type = map_info[0]
                if map_type != "Unknown" and map_type not in node_map:
                    node_map[map_type] = node

        # 2. Injeta as imagens aplicando as Tool Properties e Color Space
        for map_key, img in extracted_images.items():
            target_node = node_map.get(map_key)
            
            if target_node:
                map_info = utils.get_node_map_info(target_node, kw_map)
                data_type = map_info[1]
                
                target_node.image = img
                
                # Aplica as configurações do painel
                target_node.interpolation = tool_props.interpolation
                target_node.projection = tool_props.projection
                if target_node.projection == 'BOX': 
                    target_node.projection_blend = tool_props.projection_blend
                target_node.extension = tool_props.extension
                
                # Configura Color Space baseado no tipo (COLOR vs UTILITY)
                target_cs = prefs.color_space_color if data_type == 'COLOR' else prefs.color_space_utility
                try:
                    cs_exists = any(cs.identifier == target_cs for cs in img.colorspace_settings.bl_rna.properties["name"].enum_items)
                    if cs_exists: 
                        img.colorspace_settings.name = target_cs
                except Exception: 
                    pass

        # Limpeza e organização visual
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

        # Força o contexto para reconectar os cabos automaticamente
        with context.temp_override(active_node=n_load, selected_nodes=selected_list):
            try:
                bpy.ops.tml.connect_groups('EXEC_DEFAULT')
            except RuntimeError:
                self.report({'WARNING'}, "Nodes converted, but auto-connect failed.")

        self.report({'INFO'}, f"Converted {len(extracted_images)} images into Map Loader.")
        return {'FINISHED'}
    
class TML_OT_ToggleAssetLibrary(bpy.types.Operator):
    """Registers or unregisters the K-Tools asset library in Blender. Not mandatory"""
    bl_idname = "tml.toggle_asset_library"
    bl_label = "Toggle Asset Library"
    bl_options = {'REGISTER'}

    def execute(self, context):
        lib_name = "K-Tools Assets"
        asset_path = get_addon_asset_path()
        prefs = context.preferences.filepaths

        if is_asset_library_registered(lib_name):
            # Encontra o índice da biblioteca para remover
            idx = prefs.asset_libraries.find(lib_name)
            if idx != -1:
                bpy.ops.preferences.asset_library_remove(index=idx)
                self.report({'INFO'}, f"Removed '{lib_name}' from Asset Browser.")
        else:
            # Adiciona o caminho
            bpy.ops.preferences.asset_library_add(directory=asset_path)
            # O Blender nomeia a biblioteca com o nome da pasta por padrão.
            # Vamos forçar o nome da última biblioteca adicionada para o nosso padrão:
            if prefs.asset_libraries:
                prefs.asset_libraries[-1].name = lib_name
                
            self.report({'INFO'}, f"Registered '{lib_name}' to Asset Browser.")

        # Salva as preferências do usuário para manter a alteração ao reiniciar o Blender
        bpy.ops.wm.save_userpref()
        
        return {'FINISHED'}

class TML_OT_RegisterShortcut(bpy.types.Operator):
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
        
        # Encontra o atalho atual
        kmi = None
        for item in km.keymap_items:
            if item.idname == "tml.one_click_setup":
                kmi = item
                break
        
        # O SEGREDO: Se o atalho existir, nós o DELETAMOS para evitar herança de modificadores
        if kmi:
            km.keymap_items.remove(kmi)
            self.report({'INFO'}, "Shortcut restored to default (Alt + T).")
        else:
            self.report({'INFO'}, "Shortcut 'Alt + T' registered.")
            
        # Criamos um atalho fresco e impecável com o Alt forçado
        km.keymap_items.new("tml.one_click_setup", 'T', 'PRESS', alt=True)
            
        # Força a interface a se atualizar
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'PREFERENCES':
                    area.tag_redraw()
                    
        return {'FINISHED'}

class TML_OT_PackTextures(bpy.types.Operator):
    """Fuses internal AO, Roughness, and Metallic images into a single ORM map"""
    bl_idname = "tml.pack_textures"
    bl_label = "Pack Textures to ORM"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # 1. Portão 1: Verifica se estamos realmente no Shader Editor
        if getattr(context.space_data, "tree_type", "") != 'ShaderNodeTree':
            return False

        # 2. Portão 2: Verifica se existe um nó ativo
        node = getattr(context, "active_node", None)
        if not node:
            return False
            
        # 3. Portão 3: Verifica se o nó é um Grupo de Nós válido
        if node.type != 'GROUP' or not getattr(node, "node_tree", None):
            return False
            
        # 4. Portão Final: Verifica se o nome contém 'Loader'
        return "Loader" in node.node_tree.name or "Loader" in node.name


    def execute(self, context):
        node = context.active_node
        
        # Validação: o usuário selecionou o Map Loader?
        if not node or node.type != 'GROUP' or "Map Loader" not in node.node_tree.name:
            self.report({'WARNING'}, "Please select a K-Tools Map Loader node.")
            return {'CANCELLED'}

        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        inner_tree = node.node_tree

        # 1. Caçar as imagens originais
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

        # 2. Definir o nome de saída dinâmico
        mat_name = context.material.name if context.material else "Material"
        out_name = f"{mat_name}_ORM"

        # 3. Chamar o Motor NumPy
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

        # 4. Injetar a imagem gerada no nó correto
        if packed_node:
            packed_node.image = packed_img

        # 5. Ligar o interruptor automaticamente!
        pack_socket = node.inputs.get("Use Packed Texture")
        if pack_socket:
            pack_socket.default_value = True

        self.report({'INFO'}, f"Successfully created and assigned '{out_name}'.")
        return {'FINISHED'}

class TML_OT_ApplyMaterialSettings(bpy.types.Operator):
    """Applies default material settings defined in Add-on Preferences"""
    bl_idname = "tml.apply_material_settings"
    bl_label = "Apply Material Settings"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.material is not None

    def execute(self, context):
        mat = context.material
        prefs = utils.get_addon_preferences(context)
        
        if not mat or not prefs:
            return {'CANCELLED'}

        # ==========================================
        # 1. EEVEE & GLOBAL SETTINGS
        # ==========================================
        
        # Displacement (No EEVEE Next fica no material base)
        if hasattr(mat, "displacement_method"):
            mat.displacement_method = prefs.default_disp_method
        if hasattr(mat, "max_vertex_displacement"):
            mat.max_vertex_displacement = prefs.displacement_max_distance

        # Backface Culling (Geral e EEVEE Next)
        if hasattr(mat, "use_backface_culling"): 
            mat.use_backface_culling = prefs.use_backface_culling
        if hasattr(mat, "use_backface_culling_shadow"): 
            mat.use_backface_culling_shadow = prefs.use_backface_culling_shadow
        if hasattr(mat, "use_backface_culling_lightprobe_volume"): 
            mat.use_backface_culling_lightprobe_volume = prefs.use_backface_culling_light_probe

        # Transparência e Render Method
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

        # EEVEE Next: Volume & Thickness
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

class TML_OT_ImageListInfo(bpy.types.Operator):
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

classes = (
    TML_OT_LoadTextureSet,
    TML_OT_OneClickSetup,
    TML_OT_GetBatchSettings,
    TML_OT_ApplyBatchSettings,
    TML_OT_AddAssetGroupBase,
    TML_OT_AddMappingNode,
    TML_OT_AddMapLoaderNode,
    TML_OT_AddBsdfNode, 
    TML_OT_AddAdvTrans,
    TML_OT_AddAdvNoise,
    TML_OT_ConnectGroups,   
    TML_OT_CleanImageNodes,
    TML_OT_ResetGroupInputs,
    TML_OT_UpdateNodeGroup,
    TML_OT_ConvertPrincipledToKTools,
    TML_OT_ConvertImagesToLoader,
    TML_OT_ToggleAssetLibrary,
    TML_OT_RegisterShortcut,
    TML_OT_PackTextures,
    TML_OT_ApplyMaterialSettings,
    TML_OT_ImageListInfo,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)