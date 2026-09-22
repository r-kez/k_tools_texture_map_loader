import bpy
from bpy.props import EnumProperty, PointerProperty, FloatProperty, BoolProperty, IntProperty
from bpy.types import PropertyGroup, Scene
from . import utils

def update_batch_property(self, context, prop_name):
    """
    Generic function to update a property across all nodes
    in the target tree (group or material).
    """
    # Context might not be available in all updates, but attempt to retrieve it
    if not context:
        return

    # 1. Get target tree based on search_mode
    target_tree = utils.get_target_node_tree(context)
    if not target_tree:
        # No target found (material or group), do nothing
        return

    # 2. Find image nodes in the target tree (respecting recursive_search)
    if getattr(self, "recursive_search", False):
        image_nodes = utils.find_image_nodes_recursive(target_tree, getattr(self, "recursion_depth", 2))
    else:
        image_nodes = utils.find_image_nodes_in_tree(target_tree)
    if not image_nodes:
        return

    # 3. Get new value of the tool property
    new_value = getattr(self, prop_name)

    # 4. Apply in batch
    for node in image_nodes:
        if hasattr(node, prop_name):
            try:
                setattr(node, prop_name, new_value)

                # Special case: if projection is 'BOX', also apply blend
                if prop_name == 'projection' and new_value == 'BOX':
                    if hasattr(node, 'projection_blend'):
                        blend_value = getattr(self, 'projection_blend', 0.5)
                        setattr(node, 'projection_blend', blend_value)

            except Exception as e:
                print(f"TML Error setting {prop_name} on {node.name}: {e}")


# Individual callbacks
def update_interpolation(self, context):
    update_batch_property(self, context, "interpolation")

def update_projection(self, context):
    update_batch_property(self, context, "projection")

def update_extension(self, context):
    update_batch_property(self, context, "extension")

def update_projection_blend(self, context):
    # Only apply if projection is already 'BOX'
    if self.projection == 'BOX':
        update_batch_property(self, context, "projection_blend")

def update_image_source(self, context):
    if not context:
        return
    target_tree = utils.get_target_node_tree(context)
    if not target_tree:
        return
    if getattr(self, "recursive_search", False):
        image_nodes = utils.find_image_nodes_recursive(target_tree, getattr(self, "recursion_depth", 2))
    else:
        image_nodes = utils.find_image_nodes_in_tree(target_tree)
    if not image_nodes:
        return
    new_value = getattr(self, "image_source", 'FILE')
    for node in image_nodes:
        if node.image and hasattr(node.image, "source"):
            try:
                node.image.source = new_value
            except Exception as e:
                print(f"TML Error setting image.source on {node.name}: {e}")

# Callbacks for bidirectional synchronization between selected_group_only (Bool) and search_mode (Enum)
def update_selected_group_only(self, context):
    new_mode = 'ACTIVE_GROUP' if self.selected_group_only else 'FULL_MATERIAL'
    if self.search_mode != new_mode:
        self.search_mode = new_mode

    if not self.selected_group_only:
        # General mode: activate Textures tab to inspect material image nodes
        self.panel_menu = 'TEXTURES'
    else:
        # Group mode: if currently on TEXTURES and no active group, switch to GROUPS
        if self.panel_menu == 'TEXTURES':
            active_group = utils.get_active_group_node(context) if context else None
            if not active_group:
                self.panel_menu = 'GROUPS'

def update_search_mode(self, context):
    is_group = (self.search_mode == 'ACTIVE_GROUP')
    if self.selected_group_only != is_group:
        self.selected_group_only = is_group
    if is_group and self.panel_menu == 'TEXTURES':
        active_group = utils.get_active_group_node(context) if context else None
        if not active_group:
            self.panel_menu = 'GROUPS'

# --- Property Group ---

class TML_ToolProperties(PropertyGroup):
    """
    Tool properties for batch operations.
    """
    
    add_pom: BoolProperty( # type: ignore
        name="Add POM",
        description="Enable adding the Parallax Occlusion Mapping node during One-Click Setup",
        default=False
    )

    use_principled_bsdf: BoolProperty( # type: ignore
        name="Principled BSDF",
        description="Use standard Blender Principled BSDF instead of K-Tools BSDF group during One-Click Setup",
        default=False
    )

    selected_group_only: BoolProperty( # type: ignore
        name="Selected Group Only",
        description="When enabled, operates only on the selected Node Group. When disabled (General mode), operates on all image nodes in the material",
        default=True,
        update=update_selected_group_only
    )
    
    search_mode: EnumProperty( # type: ignore
            name="Search Mode",
            description="Define where the addon looks for image nodes",
            items=[
                ('ACTIVE_GROUP', "Selected Group", "Operate on the selected/active Node Group"),
                ('FULL_MATERIAL', "General", "Operate on all nodes in the material"),
            ],
            default='ACTIVE_GROUP',
            update=update_search_mode
        )
    
    interpolation: EnumProperty( # type: ignore
        name="Interpolation",
        items=[
            ('Linear', 'Linear', 'Linear interpolation'),
            ('Closest', 'Closest', 'Closest interpolation'),
            ('Cubic', 'Cubic', 'Cubic interpolation'),
            ('Smart', 'Smart', 'Smart interpolation'),
        ],
        default='Cubic',
        update=update_interpolation
    )
    
    projection: EnumProperty( # type: ignore
        name="Projection",
        items=[
            ('FLAT', 'Flat', 'Flat projection'),
            ('BOX', 'Box', 'Box projection'),
            ('SPHERE', 'Sphere', 'Sphere projection'),
            ('TUBE', 'Tube', 'Tube projection'),
        ],
        default='FLAT',
        update=update_projection
    )

    extension: EnumProperty( # type: ignore
        name="Extension",
        items=[
            ('REPEAT', 'Repeat', 'Repeat the image'),
            ('EXTEND', 'Extend', 'Extend the image'),
            ('CLIP', 'Clip', 'Clip the image'),
            ('MIRROR', 'Mirror', 'Mirror the image'),
        ],
        default='REPEAT',
        update=update_extension
    )
    image_source: EnumProperty( # type: ignore
        name="Source",
        description="Source of the image texture (Single File, UDIM Tiles, Sequence, Movie)",
        items=[
            ('FILE', 'Single Image', 'Single image file'),
            ('TILED', 'UDIM Tiles', 'Tiled UDIM image texture'),
            ('SEQUENCE', 'Sequence', 'Multiple image files, as a sequence'),
            ('MOVIE', 'Movie', 'Movie file'),
        ],
        default='FILE',
        update=update_image_source
    )
    projection_blend: FloatProperty( # type: ignore
        name="Blend",
        description="Blend factor for Box projection",
        min=0.0, max=1.0,
        default=0.5,
        subtype='FACTOR',
        update=update_projection_blend
    )

    
    global_config_exp: BoolProperty( # type: ignore
        name="Global Settings",
        description="Expand Global Settings",
        default=False
    )

    recursive_search: BoolProperty( # type: ignore
            name="Recursive Search",
            description="Search for Image Texture nodes inside nested Node Groups",
            default=True
        )

    recursion_depth: IntProperty( # type: ignore
        name="Depth",
        description="How many levels of nested groups to search into (1 = no recursion)",
        default=2,
        min=1,
        soft_max=5,
        max=10
    )

    expand_settings: BoolProperty( # type: ignore
        name="Expand Settings",
        description="Expand settings section (Setup POM, Use Principled, Search Mode)",
        default=False
    )

    expand_search_mode: BoolProperty( # type: ignore
        name="Expand Search Mode",
        description="",
        default=True
    )

    expand_node_groups: BoolProperty( # type: ignore
        name="Expand Node Groups",
        description="",
        default=True
    )

    expand_image_node_list: BoolProperty( # type: ignore
        name="Expand Image Node List",
        description="",
        default=True
    )

    expand_utility_panel: BoolProperty( # type: ignore
        name="Expand Utility Panel",
        description="",
        default=True
    )

    panel_menu: bpy.props.EnumProperty( # type: ignore
        name="Panel Menu",
        description="Active panel tab",
        items=[
            ('TEXTURES', "Textures & Loader", "Texture loading, inspection and batch settings"),
            ('GROUPS', "Add Node Groups", "Node group creation tools"),
            ('UTILITY', "Utility Tools", "Texture utility and conversion tools")
        ],
        default='TEXTURES'
    )

# --- Registration ---

classes = (
    TML_ToolProperties,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    
    # Attach PropertyGroup to Scene
    Scene.tml_tool_props = PointerProperty(
        type=TML_ToolProperties,
        name="TML Tool Properties"
    )

def unregister():
    try:
        del Scene.tml_tool_props
    except (AttributeError, TypeError):
        pass
        
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)