import bpy
from bpy.types import Panel
from .. import utils
from .. import operators

class TML_PT_MainPanel(Panel):
    bl_label = "Texture Map Loader"
    bl_idname = "TML_PT_MainPanel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'K-Tools'
    bl_context = "shader"

    @classmethod
    def poll(cls, context):
        if not context or not hasattr(context, "space_data"):
            return False
        space = context.space_data
        if space.type == 'NODE_EDITOR' and space.tree_type == 'ShaderNodeTree':
            return space.edit_tree is not None
        return False

    def draw(self, context):
        layout = self.layout
        tool_props = context.scene.tml_tool_props
        mat = context.material
        target_tree = utils.get_target_node_tree(context)

        # ── ONE-CLICK SETUP ──────────────────────────────────────────────────────
        self._draw_one_click_setup(layout, tool_props)

        row = layout.row(align=True)
        row.scale_y = 1.5
        row.prop(tool_props, 'panel_menu', expand=True)

        # ── SEARCH MODE ─────────────────────────────────────────────────────────
        if tool_props.panel_menu == 'SEARCH':
            self._draw_search_mode(layout, tool_props)

        # ── NODE TOOLS ───────────────────────────────────────────────────────────
        if tool_props.panel_menu == 'GROUPS':
            self._draw_node_tools(layout, mat, tool_props)

        # ── NODE UTILITY ───────────────────────────────────────────────────────────
        if tool_props.panel_menu == 'UTILITY':
            self._draw_utility_panel(layout, tool_props, target_tree, context)

        # ── EARLY EXIT: sem árvore alvo ──────────────────────────────────────────
        if not target_tree:
            self._draw_no_target_warning(layout, tool_props, mat)
            return

        # ── CABEÇALHO DO ALVO ────────────────────────────────────────────────────
        self._draw_target_header(layout, tool_props, target_tree, context)

        # ── CARREGAR TEXTURAS + CONFIGURAÇÕES ────────────────────────────────────
        self._draw_texture_loader(layout, tool_props, target_tree, context)

        # ── LISTA DE IMAGENS ─────────────────────────────────────────────────────
        self._draw_image_node_list(layout, tool_props, target_tree, context)

    # ────────────────────────────────────────────────────────────────────────────
    # SEÇÕES PRIVADAS
    # ────────────────────────────────────────────────────────────────────────────

    def _draw_search_mode(self, layout, tool_props):
        """Modo de busca e profundidade de recursão."""
        box = layout.box()
        row = box.row(align=True)
        row.alignment = 'LEFT'
        row.label(text="", icon='VIEWZOOM')
        row.prop(tool_props, "expand_search_mode", 
                text="Search Mode", 
                icon='DOWNARROW_HLT' if tool_props.expand_search_mode else 'RIGHTARROW',
                emboss=False)

        if tool_props.expand_search_mode:
            row = box.row(align=True)
            row.prop(tool_props, 'search_mode', expand=True)

            row = box.row(align=True)
            row.prop(
                tool_props, "recursive_search",
                text="Recursive Search",
                icon='FOLDER_REDIRECT' if tool_props.recursive_search else 'FILE_FOLDER',
                toggle=True,
            )
            if tool_props.recursive_search:
                row.prop(tool_props, "recursion_depth", text="Depth")

    def _draw_one_click_setup(self, layout, tool_props):
        """Botão de configuração rápida em destaque."""

        col = layout.column(align=True)
        col.scale_y = 1.6
        col.operator(
            operators.TML_OT_OneClickSetup.bl_idname,
            text="One-Click Setup",
            icon='FILE_FOLDER',
        )
        row = layout.row(align=True)
        row.prop(tool_props, "add_pom", text="Setup POM")
        row.prop(tool_props, "use_principled_bsdf", text="Use Principled")


    def _draw_utility_panel(self, layout, tool_props, target_tree, context):
        box = layout.box()
        row = box.row(align=True)
        row.alignment = 'LEFT'

        icon = 'DOWNARROW_HLT' if tool_props.expand_utility_panel else 'RIGHTARROW'
        row.label(text='', icon='LOOP_FORWARDS')
        row.prop(tool_props, 'expand_utility_panel', text='Utility', icon=icon, emboss=False)

        if tool_props.expand_utility_panel:
            can_operate = target_tree is not None
            is_group_mode = tool_props.search_mode == 'ACTIVE_GROUP'
            has_active_node = context.active_node is not None

            col = box.column(align=True)
            col.operator(operators.TML_OT_ConnectGroups.bl_idname, text="Connect Selected Nodes", icon='LINKED')
            col.enabled = can_operate and is_group_mode and has_active_node
            col.operator(operators.TML_OT_ResetGroupInputs.bl_idname, text="Reset Group Inputs", icon='RECOVER_LAST')
            col.operator(operators.TML_OT_UpdateNodeGroup.bl_idname, text="Update Node Group", icon='FILE_REFRESH')

            col = box.column(align=True)
            col.label(text="Texture Optimization:", icon='TEXTURE')
            col.operator("tml.pack_textures", text="Pack Selected to ORM", icon='IMAGE_RGB_ALPHA')

            # DISK CONVERTER
            col.operator("tml.convert_orm_disk", text="Disk ORM Converter", icon='SETTINGS')

            row.separator()
            col = box.column(align=True)
            col.operator(operators.TML_OT_ConvertPrincipledToKTools.bl_idname, text="Convert BSDF To Node Group", icon='NODETREE')
            col.operator(operators.TML_OT_ConvertKToolsToPrincipled.bl_idname, text="Convert Node Group To Principled", icon='SHADING_RENDERED')
            col.operator(operators.TML_OT_ConvertImagesToLoader.bl_idname, text="Convert Images to Image Loader", icon='NODETREE')


    def _draw_node_tools(self, layout, mat, tool_props):
        """Criação e conexão de node groups."""
        box = layout.box()
        row = box.row(align=True)
        row.alignment = 'LEFT'
        row.label(text="", icon='NODETREE')
        row.prop(tool_props, "expand_node_groups", 
                text="Node Groups", 
                icon='DOWNARROW_HLT' if tool_props.expand_node_groups else 'RIGHTARROW',
                emboss=False)

        if tool_props.expand_node_groups:
            add_enabled = bool(mat and mat.use_nodes)
            
            row = box.row(align=True)
            row.enabled = add_enabled
            row.scale_y = 1.5
            row.operator(operators.TML_OT_AddMappingNode.bl_idname,     text="Mapping", icon='DRIVER_TRANSFORM')
            row.operator(operators.TML_OT_AddMapLoaderNode.bl_idname,  text="Loader",  icon='IMAGE_DATA')
            row.operator(operators.TML_OT_AddBsdfNode.bl_idname,        text="BSDF",    icon='MATERIAL')
            
            row = box.row(align=True)
            row.operator(operators.TML_OT_AddAdvTrans.bl_idname,        text="Adv. Transparency", icon='IMAGE_ALPHA')
            row.operator(operators.TML_OT_AddAdvNoise.bl_idname,        text="Adv. Noise", icon='MOD_NOISE')


    def _draw_no_target_warning(self, layout, tool_props, mat):
        """Aviso amigável quando não há alvo válido."""
        box = layout.box()
        col = box.column(align=True)
        col.alert = True
        if tool_props.search_mode == 'ACTIVE_GROUP':
            col.label(text="Select a Shader Node Group.", icon='ERROR')
        elif not (mat and mat.use_nodes):
            col.label(text="No active material with nodes found.", icon='ERROR')


    def _draw_target_header(self, layout, tool_props, target_tree, context):
        """Exibe o alvo atual (material ou grupo)."""
        row = layout.row()
        if tool_props.search_mode == 'ACTIVE_GROUP':
            active_node = context.active_node
            name = active_node.name if active_node else target_tree.name
            row.label(text=f"Group: {name}", icon='NODETREE')
        else:
            row.label(text=f"Material: {target_tree.name}", icon='MATERIAL')

    def _draw_texture_loader(self, layout, tool_props, target_tree, context):
        """Seção de carga de texturas e configurações globais."""
        image_nodes = utils.get_sorted_image_nodes(target_tree, context)
        if not image_nodes:
            return

        box = layout.box()
        box.label(text="Map Loader", icon='TEXTURE')

        # Botões principais
        row = box.row(align=True)
        row.scale_y = 1.2
        row.operator(operators.TML_OT_LoadTextureSet.bl_idname, text="Load Texture Set", icon='FILEBROWSER')
        row.operator(operators.TML_OT_CleanImageNodes.bl_idname, text="", icon='TRASH')

        # Painel de configurações recolhível
        icon = 'DOWNARROW_HLT' if tool_props.global_config_exp else 'RIGHTARROW'
        row = box.row(align=True)
        row.alignment = 'LEFT'
        row.prop(tool_props, 'global_config_exp', 
                toggle=False, icon=icon, 
                emboss=False, 
                text="Advanced Settings")

        if not tool_props.global_config_exp:
            return

        can_operate = target_tree is not None
        is_group_mode = tool_props.search_mode == 'ACTIVE_GROUP'
        has_active_node = context.active_node is not None

        # Get / Apply
        row = box.row(align=True)
        sub = row.row(align=True)
        sub.enabled = can_operate and is_group_mode
        sub.operator(operators.TML_OT_GetBatchSettings.bl_idname, text="Get Settings", icon='EYEDROPPER')

        sub2 = row.row(align=True)
        sub2.enabled = can_operate
        sub2.operator(operators.TML_OT_ApplyBatchSettings.bl_idname, text="Apply", icon='CHECKMARK')

        # Propriedades de amostragem
        col = box.column(align=True)
        col.prop(tool_props, "interpolation", text="Interpolation")
        col.prop(tool_props, "projection",    text="Projection")
        if tool_props.projection == 'BOX':
            col.prop(tool_props, "projection_blend", text="Blend")
        col.prop(tool_props, "extension", text="Extension")

    def _draw_image_node_list(self, layout, tool_props, target_tree, context):
        """Lista de nós de imagem detectados na árvore alvo."""
        image_nodes = utils.get_sorted_image_nodes(target_tree, context)

        if not image_nodes:
            box = layout.box()
            box.label(text="No image nodes found.", icon='INFO')
            return

        prefs  = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)

        row = layout.row(align=True)
        # Remove alignment = 'LEFT' to allow spreading items across the row
        
        # Left side: Expand property
        left_row = row.row(align=True)
        left_row.alignment = 'LEFT'
        left_row.label(text="", icon='IMAGE_DATA')
        left_row.prop(tool_props, "expand_image_node_list", 
                text="Image Nodes", 
                icon='DOWNARROW_HLT' if tool_props.expand_image_node_list else 'RIGHTARROW',
                emboss=False)

        # Right side: Info Button
        right_row = row.row(align=True)
        right_row.alignment = 'RIGHT'
        right_row.scale_x = 1.2
        right_row.operator("tml.image_list_info", text="", icon='INFO', emboss=False)

        main_col = layout.column(align=True)
        
        if tool_props.expand_image_node_list:
            
            # 1. Pre-pass Blindado: Checa pelo map_type oficial E pelo nome do nó
            has_packed_image = False
            for node in image_nodes:
                m_info = utils.get_node_map_info(node, kw_map)
                node_name_lower = (node.label or node.name).lower()
                
                is_packed_node = (m_info[0] == "Packed" or "packed" in node_name_lower or "orm" in node_name_lower)
                
                if is_packed_node and node.image:
                    has_packed_image = True
                    break

            for node in image_nodes:
                map_info  = utils.get_node_map_info(node, kw_map)
                map_type  = map_info[0]
                box_label = map_type if map_type != "Unknown" else (node.label or node.name)

                box_node = main_col.box()
                
                header_row = box_node.row()
                
                # Left side: Expand arrow and Name
                left_row = header_row.row(align=True)
                left_row.alignment = 'LEFT'
                
                node_icon = 'IMAGE_DATA' if node.image else 'SELECT_SET'
                left_row.label(text="", icon=node_icon)
                
                left_row.prop(node.tml_props, "ui_expanded", 
                                text=box_label, 
                                icon='DOWNARROW_HLT' if node.tml_props.ui_expanded else 'RIGHTARROW', 
                                emboss=False)

                # Right side: Status Icon
                right_row = header_row.row(align=True)
                right_row.alignment = 'RIGHT'
                
                if node.image:
                    right_row.label(text="", icon='CHECKMARK') 
                else:
                    # 2. Check Redundancy Blindado: Checa map_type e variações de nome na UI
                    bl_lower = box_label.lower()
                    is_redundant = (
                        map_type in ["AmbientOcclusion", "Roughness", "Metalness", "Metallic"] or
                        any(k in bl_lower for k in ["rough", "metal", "ambient occlusion", "ao"])
                    )
                    
                    if has_packed_image and is_redundant:
                        right_row.label(text="", icon='LINKED')
                    else:
                        right_row.label(text="", icon='X')

                if not node.tml_props.ui_expanded:
                    continue

                sub_col = box_node.column(align=True)
                sub_col.template_ID(node, "image", new="image.new", open="image.open")

                current_image_name = node.image.name if node.image else ""
                stored_image_name  = node.tml_props.previous_image_name

                if current_image_name != stored_image_name:
                    target_cs = ""
                    if prefs:
                        target_cs = (
                            prefs.color_space_color
                            if map_info[1] == 'COLOR'
                            else prefs.color_space_utility
                        )
                    tree_name = target_tree.name
                    bpy.app.timers.register(
                        lambda gn=tree_name, nn=node.name, cs=target_cs, cin=current_image_name:
                            utils.apply_colorspace_and_update_tracker(gn, nn, cs, cin),
                        first_interval=0,
                    )

                if node.image:
                    # Version check for categorized color space menu (Blender 5.2+)
                    if bpy.app.version >= (5, 2, 0):
                        sub_col.prop_with_menu(
                            node.image.colorspace_settings,
                            "name",
                            text="Color Space",
                            menu="UI_MT_color_space_select"
                        )
                    else:
                        sub_col.prop(node.image.colorspace_settings, "name", text="Color Space")
                else:
                    row = sub_col.row()
                    row.enabled = False
                    row.label(text="Color Space: (No Image)")


classes = (TML_PT_MainPanel,)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)