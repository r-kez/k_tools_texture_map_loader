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

        # Primary One-Click Setup
        col = layout.column(align=True)
        col.scale_y = 1.4
        col.operator(
            operators.TML_OT_OneClickSetup.bl_idname,
            text="One-Click Setup",
            icon='FILE_FOLDER',
        )

        # Mode selector
        row_mode = col.row(align=True)
        row_mode.scale_y = 0.85
        row_mode.prop(
            tool_props, "selected_group_only",
            text="Only Show Images from Selected Group",
        )


class TML_PT_Settings(Panel):
    bl_label = "Settings"
    bl_idname = "TML_PT_Settings"
    bl_parent_id = "TML_PT_MainPanel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'K-Tools'
    bl_context = "shader"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        tool_props = context.scene.tml_tool_props

        col = layout.column(align=True)
        row_setup = col.row(align=True)
        row_setup.prop(tool_props, "add_pom", text="Setup POM")
        row_setup.prop(tool_props, "use_principled_bsdf", text="Use Principled")

        col.separator()
        row_rec = col.row(align=True)
        row_rec.prop(
            tool_props, "recursive_search",
            text="Recursive Search",
            icon='FOLDER_REDIRECT' if tool_props.recursive_search else 'FILE_FOLDER',
            toggle=True,
        )
        if tool_props.recursive_search:
            row_rec.prop(tool_props, "recursion_depth", text="Depth")


class TML_PT_Textures(Panel):
    bl_label = "Textures"
    bl_idname = "TML_PT_Textures"
    bl_parent_id = "TML_PT_MainPanel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'K-Tools'
    bl_context = "shader"

    @classmethod
    def poll(cls, context):
        return True

    def draw(self, context):
        layout = self.layout
        tool_props = context.scene.tml_tool_props
        mat = utils.get_material_from_context(context)

        if not (mat and mat.use_nodes):
            box = layout.box()
            col = box.column(align=True)
            col.alert = True
            col.label(text="No active material with nodes found.", icon='ERROR')
            return

        active_group = utils.get_active_group_node(context)

        # Detect Map Loader: first check active group, then search entire material tree
        loader_node = None
        if active_group and utils.is_map_loader_node(active_group):
            loader_node = active_group
        else:
            loader_node = utils.find_map_loader_node(mat)

        if tool_props.selected_group_only:
            # If no loader exists at all in the active group or material:
            if not loader_node:
                header_row = layout.row(align=True)
                if active_group:
                    header_row.label(text=f"Group: {active_group.name} (Not a Loader)", icon='NODETREE')
                else:
                    header_row.label(text="Textures (No Loader Found)", icon='NODETREE')

                box = layout.box()
                col = box.column(align=True)
                col.label(text="No Map Loader node found in active material.", icon='INFO')
                col.separator()
                row = col.row(align=True)
                row.scale_y = 1.25
                row.operator(operators.TML_OT_AddMapLoaderNode.bl_idname, text="Add Map Loader", icon='IMAGE_DATA')
                return

            target_tree = loader_node.node_tree
            display_name = loader_node.label or loader_node.name
            target_label = f"Group: {display_name}"
            target_icon = 'NODETREE'
            is_map_loader = True
        else:
            target_tree = mat.node_tree
            target_label = f"Material: {target_tree.name}"
            target_icon = 'MATERIAL'
            is_map_loader = bool(loader_node)

        header_row = layout.row(align=True)
        header_row.label(text=target_label, icon=target_icon)
        if tool_props.selected_group_only and loader_node and active_group != loader_node:
            header_row.operator(operators.TML_OT_SelectMapLoader.bl_idname, text="", icon='RESTRICT_SELECT_OFF', emboss=False)
        header_row.operator("tml.image_list_info", text="", icon='INFO', emboss=False)

        image_nodes = utils.get_sorted_image_nodes(target_tree, context)

        # Action buttons
        row = layout.row(align=True)
        row.scale_y = 1.3
        show_load_button = (not tool_props.selected_group_only) or is_map_loader
        if show_load_button:
            row.operator(operators.TML_OT_LoadTextureSet.bl_idname, text="Load Texture Set", icon='FILEBROWSER')
            row.operator(operators.TML_OT_ReloadMaterialTextures.bl_idname, text="", icon='FILE_REFRESH')
            row.operator(operators.TML_OT_CleanImageNodes.bl_idname, text="", icon='TRASH')
        else:
            row.operator(operators.TML_OT_ReloadMaterialTextures.bl_idname, text="Reload Textures", icon='FILE_REFRESH')
            row.operator(operators.TML_OT_CleanImageNodes.bl_idname, text="", icon='TRASH')

        if not image_nodes:
            col = layout.column(align=True)
            col.label(text="No image nodes found in target.", icon='INFO')
            if show_load_button:
                col.label(text="Use Load Texture Set to import textures.", icon='HELP')
            else:
                col.label(text="Use One-Click Setup or add a Loader node.", icon='HELP')
            return

        # Image Node List
        _draw_image_node_list(layout, tool_props, target_tree, context)

        # Texture Node Options (collapsible box)
        icon = 'DOWNARROW_HLT' if tool_props.global_config_exp else 'RIGHTARROW'
        adv_box = layout.box()
        row = adv_box.row(align=True)
        row.alignment = 'LEFT'
        row.prop(tool_props, 'global_config_exp', 
                toggle=False, icon=icon, 
                emboss=False, 
                text="Texture Node Options")

        if tool_props.global_config_exp:
            can_operate = target_tree is not None
            is_group_mode = tool_props.selected_group_only or tool_props.search_mode == 'ACTIVE_GROUP'

            # Get / Apply
            row = adv_box.row(align=True)
            sub = row.row(align=True)
            sub.enabled = can_operate and is_group_mode
            sub.operator(operators.TML_OT_GetBatchSettings.bl_idname, text="Get Settings", icon='EYEDROPPER')

            sub2 = row.row(align=True)
            sub2.enabled = can_operate
            sub2.operator(operators.TML_OT_ApplyBatchSettings.bl_idname, text="Apply", icon='CHECKMARK')

            # Sampling properties
            col = adv_box.column(align=True)
            col.prop(tool_props, "interpolation", text="Interpolation")
            col.prop(tool_props, "projection",    text="Projection")
            if tool_props.projection == 'BOX':
                col.prop(tool_props, "projection_blend", text="Blend")
            col.prop(tool_props, "extension", text="Extension")
            col.prop(tool_props, "image_source", text="Source")


class TML_PT_AddNodes(Panel):
    bl_label = "Add Node Groups"
    bl_idname = "TML_PT_AddNodes"
    bl_parent_id = "TML_PT_MainPanel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'K-Tools'
    bl_context = "shader"

    def draw(self, context):
        layout = self.layout
        mat = utils.get_material_from_context(context)
        add_enabled = bool(mat and mat.use_nodes)

        row = layout.row(align=True)
        row.enabled = add_enabled
        row.scale_y = 1.5
        row.operator(operators.TML_OT_AddMappingNode.bl_idname,   text="Mapping", icon='DRIVER_TRANSFORM')
        row.operator(operators.TML_OT_AddMapLoaderNode.bl_idname, text="Loader",  icon='IMAGE_DATA')
        row.operator(operators.TML_OT_AddBsdfNode.bl_idname,      text="BSDF",    icon='MATERIAL')

        row2 = layout.row(align=True)
        row2.enabled = add_enabled
        row2.operator(operators.TML_OT_AddAdvTrans.bl_idname, text="Adv. Transparency", icon='IMAGE_ALPHA')
        row2.operator(operators.TML_OT_AddAdvNoise.bl_idname, text="Adv. Noise", icon='MOD_NOISE')


class TML_PT_Utility(Panel):
    bl_label = "Utility Tools"
    bl_idname = "TML_PT_Utility"
    bl_parent_id = "TML_PT_MainPanel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'K-Tools'
    bl_context = "shader"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        target_tree = utils.get_target_node_tree(context)
        tool_props = context.scene.tml_tool_props
        can_operate = target_tree is not None
        is_group_mode = tool_props.selected_group_only or tool_props.search_mode == 'ACTIVE_GROUP'
        has_active_node = getattr(context, "active_node", None) is not None

        col = layout.column(align=True)
        col.operator(operators.TML_OT_ConnectGroups.bl_idname, text="Connect Selected Nodes", icon='LINKED')
        col.enabled = can_operate and is_group_mode and has_active_node
        col.operator(operators.TML_OT_ResetGroupInputs.bl_idname, text="Reset Group Inputs", icon='RECOVER_LAST')
        col.operator(operators.TML_OT_UpdateNodeGroup.bl_idname, text="Update Node Group", icon='FILE_REFRESH')

        col = layout.column(align=True)
        col.label(text="Texture Optimization:", icon='TEXTURE')
        col.operator("tml.pack_textures", text="Pack Selected to ORM", icon='IMAGE_RGB_ALPHA')

        # Disk Converter
        col.operator("tml.convert_orm_disk", text="Disk ORM Converter", icon='SETTINGS')

        layout.separator()
        col = layout.column(align=True)
        col.operator(operators.TML_OT_ConvertPrincipledToKTools.bl_idname, text="Convert BSDF To Node Group", icon='NODETREE')
        col.operator(operators.TML_OT_ConvertKToolsToPrincipled.bl_idname, text="Convert Node Group To Principled", icon='SHADING_RENDERED')
        col.operator(operators.TML_OT_ConvertImagesToLoader.bl_idname, text="Convert Images to Image Loader", icon='NODETREE')


def _draw_image_node_list(layout, tool_props, target_tree, context):
    """List of detected image nodes in the target tree."""
    image_nodes = utils.get_sorted_image_nodes(target_tree, context)

    if not image_nodes:
        box = layout.box()
        box.label(text="No image nodes found.", icon='INFO')
        return

    prefs = utils.get_addon_preferences(context)
    kw_map = utils.build_keyword_map(prefs)

    main_col = layout.column(align=True)

    # Pre-pass: check if packed image exists
    has_packed_image = False
    for node in image_nodes:
        m_info = utils.get_node_map_info(node, kw_map)
        node_name_lower = (node.label or node.name).lower()
        is_packed_node = (m_info[0] == "Packed" or "packed" in node_name_lower or "orm" in node_name_lower)
        if is_packed_node and node.image:
            has_packed_image = True
            break

    for node in image_nodes:
        map_info = utils.get_node_map_info(node, kw_map)
        map_type = map_info[0]
        box_label = map_type if map_type != "Unknown" else (node.label or node.name)

        box_node = main_col.box()
        header_row = box_node.row()

        # Left side: Expand arrow and Name
        left_row = header_row.row(align=True)
        left_row.alignment = 'LEFT'
        node_icon = 'IMAGE_DATA' if node.image else 'SELECT_SET'
        left_row.label(text="", icon=node_icon)
        left_row.prop(
            node.tml_props, "ui_expanded",
            text=box_label,
            icon='DOWNARROW_HLT' if node.tml_props.ui_expanded else 'RIGHTARROW',
            emboss=False
        )

        # Right side: Status Icon
        right_row = header_row.row(align=True)
        right_row.alignment = 'RIGHT'

        if node.image:
            if getattr(node.image, "source", None) == 'TILED':
                tile_count = len(node.image.tiles) if hasattr(node.image, "tiles") else 0
                right_row.label(text=f"UDIM ({tile_count})" if tile_count else "UDIM")
            right_row.label(text="", icon='CHECKMARK')
        else:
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
        stored_image_name = node.tml_props.previous_image_name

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


classes = (
    TML_PT_MainPanel,
    TML_PT_Settings,
    TML_PT_Textures,
    TML_PT_AddNodes,
    TML_PT_Utility,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)