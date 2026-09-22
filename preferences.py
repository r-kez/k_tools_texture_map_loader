import bpy
import os
from bpy.types import (
    AddonPreferences,
    PropertyGroup,
    UIList,
    Operator
)
from bpy.props import (
    StringProperty,
    CollectionProperty,
    IntProperty,
    FloatProperty,
    BoolProperty,
    EnumProperty
)

DEFAULT_KEYWORDS = {
    "Diffuse":          (["diff", "albedo", "basecolor", "base_color", "color", "_alb", "diffuse"], 'COLOR'),
    "Metalness":        (["metalness", "metallic", "_met"],                                         'UTILITY'),
    "Roughness":        (["rough", "roughness", "gloss", "glossiness", "_rgh"],                     'UTILITY'),
    "Alpha":            (["alpha", "opacity", "mask", "alphamask", "opacitymask"],                  'UTILITY'),
    "Normal":           (["normal", "nrm", "normalgl", "normaldx", "_nor", "nor"],                  'UTILITY'),
    "Displacement":     (["disp", "height", "displacement"],                                        'UTILITY'),
    "Transmission":     (["transmission", "transmissive", "refraction"],                            'UTILITY'),
    "AmbientOcclusion": (["ambientocclusion", "ambient_occlusion", "ao", "_ao"],                    'UTILITY'),
    "Emission":         (["emission", "emissive", "emit"],                                          'COLOR'),
    "Subsurface":       (["scatter", "sss", "subsurface"],                                          'COLOR'),
    "Packed":           (["orm", "arm"],                                                            'UTILITY'),
}

def populate_default_keywords(prefs, force=False):
    """
    Populates the keyword_list with defaults.
    """
    if force:
        prefs.keyword_list.clear()

    if len(prefs.keyword_list) == 0:
        for map_type, (keywords, data_type) in DEFAULT_KEYWORDS.items():
            item = prefs.keyword_list.add()
            item.map_type = map_type
            item.keywords = ", ".join(keywords)
            # This assignment will now work
            item.data_type = data_type 

## node Groups as Assets
# 
def get_addon_asset_path():
    """Returns the absolute path to the addon's directory"""
    addon_dir = os.path.dirname(os.path.realpath(__file__))

    return os.path.join(addon_dir, "blend_assets")
    
    return addon_dir

def is_asset_library_registered(lib_name="K-Tools Assets"):
    """Checks if the library is registered in Blender's preferences"""
    prefs = bpy.context.preferences
    return lib_name in prefs.filepaths.asset_libraries 


def get_displacement_items(self, context):
    """Captura as opções nativas de Displacement do Blender"""
    items = []
    enum_items = bpy.types.Material.bl_rna.properties['displacement_method'].enum_items
    for item in enum_items:
        items.append((item.identifier, item.name, item.description))
    return items

def get_render_method_items(self, context):
    """Captura as opções de Transparência, adaptando-se à versão do Blender"""
    items = []
    # Checa se é Blender 4.2+ (EEVEE Next)
    if 'surface_render_method' in bpy.types.Material.bl_rna.properties:
        enum_items = bpy.types.Material.bl_rna.properties['surface_render_method'].enum_items
    # Fallback para Blender 4.1 ou inferior
    elif 'blend_method' in bpy.types.Material.bl_rna.properties:
        enum_items = bpy.types.Material.bl_rna.properties['blend_method'].enum_items
    else:
        return [('NONE', "None", "")]

    for item in enum_items:
        items.append((item.identifier, item.name, item.description))
    return items

class TML_MapTypeKeywords(PropertyGroup):
    """A group of keywords associated with a specific map type."""
    
    map_type: StringProperty( # type: ignore
        name="Map Type",
        description="The type of texture map (e.g., Diffuse, Normal)",
        default="Diffuse"
    )
    
    keywords: StringProperty( # type: ignore
        name="Keywords",
        description="Comma-separated list of keywords to identify this map type",
        default="diff, albedo"
    )

    data_type: EnumProperty( # type: ignore
        name="Data Type",
        description="The type of data this map contains (affects color space)",
        items=[
            ('COLOR', "Color", "Use sRGB color space (e.g., Albedo, Emission)"),
            ('UTILITY', "Utility", "Use Non-Color data space (e.g., Normal, Roughness)"),
        ],
        default='UTILITY',
    )


class TML_UL_KeywordList(UIList):
    """Draws the list of keywords in the preferences."""
    
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)

        split = row.split(factor=0.3)
        split.prop(item, "map_type", text="", emboss=False)
        
        split = split.split(factor=0.6)
        split.prop(item, "keywords", text="", emboss=False)

        split.prop(item, "data_type", text="", emboss=False)


class TML_OT_KeywordListAdd(Operator):
    """Add a new keyword entry to the list."""
    bl_idname = "tml.keyword_list_add"
    bl_label = "Add Keyword Entry"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        item = prefs.keyword_list.add()
        item.map_type = "NewMap"
        item.keywords = "keyword1"
        item.data_type = 'UTILITY'
        
        prefs.active_keyword_index = len(prefs.keyword_list) - 1
        return {'FINISHED'}


class TML_OT_KeywordListRemove(Operator):
    bl_idname = "tml.keyword_list_remove"
    bl_label = "Remove Keyword Entry"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        prefs = context.preferences.addons[__package__].preferences
        return len(prefs.keyword_list) > 0 and prefs.active_keyword_index >= 0

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        index = prefs.active_keyword_index
        prefs.keyword_list.remove(index)
        
        if index > 0:
            prefs.active_keyword_index = index - 1
        elif len(prefs.keyword_list) > 0:
            prefs.active_keyword_index = 0
        else:
            prefs.active_keyword_index = -1
            
        return {'FINISHED'}


class TML_OT_KeywordListRestore(Operator):
    """Restore the default keyword list."""
    bl_idname = "tml.keyword_list_restore"
    bl_label = "Restore Default Keywords"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        populate_default_keywords(prefs, force=True)
        return {'FINISHED'}


class TML_Preferences(AddonPreferences):
    """Defines the preferences for the Texture Map Loader addon."""
    
    bl_idname = __package__

    keyword_list: CollectionProperty( # type: ignore
        name="Naming Conventions",
        description="List of map types and their associated keywords",
        type=TML_MapTypeKeywords,
    )
    
    active_keyword_index: IntProperty( # type: ignore
        name="Active Keyword Index",
        default=-1,
        options={'HIDDEN'}
    )

    color_space_color: StringProperty( # type: ignore
            name="Color Data Default",
            description="The default color space to set for 'Color' data types (e.g., Diffuse, Emission)",
            default="sRGB",
        )
        
    color_space_utility: StringProperty( # type: ignore
            name="Utility Data Default",
            description="The default color space to set for 'Utility' data types (e.g., Normal, Roughness)",
            default="Non-Color",
        )

    ## RENAMING
    auto_rename: bpy.props.BoolProperty( # type: ignore
        name="Auto Rename Materials",
        description="Automatically rename materials and Loader groups based on loaded texture files",
        default=True
    )
    sanitize_name: bpy.props.BoolProperty( # type: ignore
        name="Format Name (CamelCase / Clean)",
        description="Remove underscores/hyphens and capitalize words",
        default=False
    )
    name_prefix: bpy.props.StringProperty( # type: ignore
        name="Prefix",
        description="Text to add before the material name",
        default=""
    )
    name_suffix: bpy.props.StringProperty( # type: ignore
        name="Suffix",
        description="Text to add after the material name",
        default=""
    )

    use_folder_name: bpy.props.BoolProperty( # type: ignore
        name="Use Folder Name",
        description="Ignore file names and use the texture set's parent folder name",
        default=False
    )

### Loading Behavior
    prefer_packed_map: bpy.props.BoolProperty( # type: ignore
            name="Prefer Packed Map (ORM/ARM)",
            description="If a packed map is selected, automatically ignore individual AO, Roughness, and Metallic files",
            default=False
        )

    auto_detect_udim: bpy.props.BoolProperty( # type: ignore
        name="Auto Detect UDIM",
        description="Automatically detect UDIM tile patterns (e.g. 1001) and set image source to UDIM Tiles",
        default=True
    )

    # Callback
    def update_pack_on_load(self, context):
        if self.pack_on_load:
            # Se o usuário quer gerar o pack, forçamos o add-on a usar o mapa packed!
            self.prefer_packed_map = True

    pack_on_load: bpy.props.BoolProperty( # type: ignore
        name="Convert to Packed Map when Loading",
        description="Automatically fuse AO, Roughness, and Metallic into an ORM map during texture load",
        default=False,
        update=update_pack_on_load
    )
    
    save_packed_to_disk: bpy.props.BoolProperty( # type: ignore
        name="Save Packed to Disk",
        description="Save the generated map to the same folder as the source textures",
        default=True
    )
    
    pack_to_blend: bpy.props.BoolProperty( # type: ignore
        name="Pack to Blend File",
        description="Embed the generated map inside the .blend file (Fake User)",
        default=False
    )

## Default Material Settings
    # Setup Automation Toggle
    auto_apply_settings: BoolProperty( # type: ignore
        name="Auto-Apply Settings on Setup",
        description="Automatically apply these material settings during One-Click Setup",
        default=True
    )

    show_per_engine_settings: EnumProperty( # type: ignore
        name="Displacement",
        description="Default displacement method for Cycles",
        items=[
            ('EEVEE', "EEVEE", "EEVEE Only settings"),
            ('CYCLES', "Cycles", "Cycles Only Settings"),
        ],
        default='EEVEE'
    )
    
    default_disp_method: EnumProperty( # type: ignore
        name="Displacement",
        description="Default displacement method for Cycles",
        items=[
            ('BUMP', "Bump Only", "Use bump mapping only"),
            ('DISPLACEMENT', "Displacement Only", "Use true displacement only"),
            ('BOTH', "Displacement and Bump", "Use true displacement and bump mapping")
        ],
        default='BOTH'
    )
    
    displacement_max_distance: FloatProperty( # type: ignore
        name="Displacement Max Distance",
        description="The max distance a vertex can be displaced. Displacements over this threshold may cause visibility issues.",
        default=0,
        subtype='DISTANCE',

    )

    default_render_method: EnumProperty( # type: ignore
        name="Render Method",
        description="Default transparency method for EEVEE",
        items=get_render_method_items
    )
    
    use_transparent_shadows: BoolProperty( # type: ignore
        name="Transparent Shadows",
        description="Enable transparent shadows in EEVEE",
        default=True
    )

    use_backface_culling: BoolProperty( # type: ignore
        name="Backface Culling Camera",
        description="use back face culling to hide the back side of faces.",
        default=False
    )

    use_backface_culling_shadow: BoolProperty( # type: ignore
        name="Backface Culling Shadow",
        description="Use back face culling when casting shadows.",
        default=False
    )

    use_backface_culling_light_probe: BoolProperty( # type: ignore
        name="Light Probe Volume",
        description="Consider material single sided for light probe volume capture. Additionally helps rejecting probes inside the object to avoid light leaks.",
        default=False
    )

    use_raytraced_transmission: BoolProperty( # type: ignore
        name="Raytraced Transmission",
        description="Use raytracing to determine transmitted color instead of using only light probes. This prevents the surface from contributing to the lighting of surfaces not using this setting.",
        default=True
    )

    thickness_mode: EnumProperty( # type: ignore
        name="Thickness",
        description="Aproximation used to model the light interactions inside the object:",
        items=[
            ('SPHERE', "Sphere", "Aproximate the object as a sphere whose diameter is equal to the thickness defined by the node tree"),
            ('SLAB', "Slab", "Approximate the object as an infinite slab of thickness defined by the node tree."),
        ],
        default='SPHERE'
    )

    volume_intersection_method: EnumProperty( # type: ignore
        name="Volume Intersection",
        description="Aproximation used to model the light interactions inside the object:",
        items=[
            ('FAST', "Fast", "Each face is considered as a medium interface. Gives correct results for manifold geometry that contains no inner parts."),
            ('ACCURATE', "Accurate", "Faces are considered as medium interface only when they have different consecutive facing. Gives correct results as long as the max ray depth is not exceeded. Have significant memory overhead compared to the fast method."),
        ],
        default='FAST'
    )

    bump_map_correction: BoolProperty( # type: ignore
        name="Bump Map Correction",
        description="Apply corrections to solve shadow terminator artifacts caused by bump mapping.",
        default=True
    )

    volume_sampling: EnumProperty( # type: ignore
        name="Volume Sampling",
        description="Aproximation used to model the light interactions inside the object:",
        items=[
            ('DISTANCE', "Distance", "Use distance sampling, best for dense volumes with lights far away."),
            ('EQUIANGULAR', "Equiangular", "Use equiangular sampling, best for volumes with low density with light inside or near the volume."),
            ('MULTIPLE_IMPORTANCE', "Multiple Importance", "Combine distance and equi-angular sampling for volumes where neither method is ideal."),
        ],
        default='MULTIPLE_IMPORTANCE'
    )
    # Cycles
    volume_interpolation: EnumProperty( # type: ignore
        name="Volume Interpolation",
        description="Aproximation used to model the light interactions inside the object:",
        items=[
            ('LINEAR', "Linear", "Good smoothness and speed."),
            ('CUBIC', "Cubic", "Smoothed high quality interpolation, but slower."),
        ],
        default='LINEAR'
    )
    emission_sampling: EnumProperty( # type: ignore
        name="Emission Sampling",
        description="pproximation used to model the light interactions inside the object:",
        items=[
            ('NONE', "None", "Do not use this surface as a light for sampling."),
            ('AUTO', "Auto", "Automatically determine if the surface should be treated as a light for sampling, based on estimated emission intensity."),
            ('FRONT', "Front", "Treat only front side of the surface as a light, usually for closed meshes whose interior is not visible."),
            ('BACK', "Back", "Treat only back side of the surface as a light for sampling."),
            ('FRONT_BACK', "Front and Bac", "Treat surface as a light for sampling, emitting from both the front and back side."),
        ],
        default='AUTO'
    )

    ## Auto Connect
    auto_connect_volume: BoolProperty( # type: ignore
        name="Connect Volume",
        description="Auto connect the Group's Volume output to the Material Output",
        default=True
    )

    auto_connect_displacement: BoolProperty( # type: ignore
        name="Connect Displacement",
        description="Auto connect the Group's Displacement output to the Material Output",
        default=True
    )

    auto_connect_thickness: BoolProperty( # type: ignore
        name="Connect Thickness",
        description="Auto connect the Group's Thickness output to the Material Output",
        default=True
    )

    active_tab: EnumProperty( # type: ignore
        name="Category",
        description="Select preferences category",
        items=[
            ('MAP_TYPES', "Map Types", "Map type keywords and data types", 'IMAGE_RGB', 0),
            ('LOADING', "Loading", "Loading and packing behavior", 'FILE_IMAGE', 1),
            ('CONNECTIONS', "Auto Connect", "Auto connection behavior", 'CENTER_ONLY', 2),
            ('MATERIAL', "Material", "Default material and render engine settings", 'MATERIAL', 3),
            ('COLOR_SPACE', "Color Space", "Auto color space defaults", 'COLOR', 4),
            ('RENAMING', "Naming", "Material renaming conventions", 'OUTLINER_OB_FONT', 5),
            ('SHORTCUTS', "Shortcuts", "Keyboard shortcuts configuration", 'KEYINGSET', 6),
            ('ASSETS', "Assets", "Asset Browser integration", 'ASSET_MANAGER', 7),
            ('SUPPORT', "Support", "Documentation and bug reporting", 'HELP', 8),
        ],
        default='MAP_TYPES',
    )

    def draw_shortcuts(self, layout, context):
        box = layout.box()
        box.label(text="Keyboard Shortcuts", icon='KEYINGSET')

        wm = context.window_manager
        kc = wm.keyconfigs.addon
        kmi = None
        
        if kc:
            km = kc.keymaps.get("Node Editor")
            if km:
                for item in km.keymap_items:
                    if item.idname == "tml.one_click_setup":
                        kmi = item
                        break
        
        row = box.row()
        if kmi:
            row.label(text="One-Click Setup:")
            row.prop(kmi, "type", text="", full_event=True)
            row.operator("tml.register_shortcut", text="", icon='FILE_REFRESH')
        else:
            row.label(text="One-Click Setup shortcut not found!", icon='ERROR')
            row.operator("tml.register_shortcut", text="Restore Default (Alt + T)", icon='ADD')

        kmi_reload = None
        if kc and km:
            for item in km.keymap_items:
                if item.idname == "tml.reload_material_textures":
                    kmi_reload = item
                    break

        row2 = box.row()
        if kmi_reload:
            row2.label(text="Reload Textures:")
            row2.prop(kmi_reload, "type", text="", full_event=True)
            row2.operator("tml.register_reload_shortcut", text="", icon='FILE_REFRESH')
        else:
            row2.label(text="Reload shortcut not found!", icon='ERROR')
            row2.operator("tml.register_reload_shortcut", text="Restore Default (Alt + R)", icon='ADD')

    def draw_assets(self, layout, context):
        box = layout.box()
        box.label(text="Asset Browser Integration", icon='ASSET_MANAGER')

        lib_name = "K-Tools Assets"
        is_registered = is_asset_library_registered(lib_name)

        row = box.row(align=True)
        if is_registered:
            row.label(text="Status: Registered", icon='CHECKMARK')
            row.operator("tml.toggle_asset_library", text="Remove from Asset Browser", icon='X')
        else:
            row.label(text="Status: Not Registered", icon='ERROR')
            row.operator("tml.toggle_asset_library", text="Add to Asset Browser", icon='ADD')

    def draw_map_types(self, layout, context):
        box = layout.box()
        box.label(text="Map List Type & Keywords", icon='IMAGE_RGB')

        row = box.row()
        split = row.split(factor=0.3)
        split.label(text="Map Type:")
        split = split.split(factor=0.6)
        split.label(text="Keywords:")
        split.label(text="Data Type:")

        box.template_list(
            "TML_UL_KeywordList",
            "",
            self,
            "keyword_list",
            self,
            "active_keyword_index",
            rows=11,
        )

        col = box.column(align=True)
        row = col.row(align=True)
        row.operator(TML_OT_KeywordListAdd.bl_idname, icon='ADD', text="Add")
        row.operator(TML_OT_KeywordListRemove.bl_idname, icon='REMOVE', text="Remove")
        row.scale_x = 0.5
        row.operator(TML_OT_KeywordListRestore.bl_idname, icon='RECOVER_LAST', text="Restore Defaults")

    def draw_loading(self, layout, context):
        box = layout.box()
        box.label(text="Loading Behavior", icon='FILE_IMAGE')

        row = box.row(align=False)
        col_left = row.column()
        col_left.prop(self, "prefer_packed_map")
        col_left.prop(self, "auto_detect_udim")
        
        col_right = row.column()
        col_right.label(text="Auto-Pack Generation", icon='MOD_BUILD')
        col_right.prop(self, "pack_on_load")
        
        sub = col_right.column()
        sub.active = self.pack_on_load
        sub.prop(self, "save_packed_to_disk")
        sub.prop(self, "pack_to_blend")

    def draw_connections(self, layout, context):
        box = layout.box()
        box.label(text="Auto Connection Behavior", icon='CENTER_ONLY')

        col = box.column()
        col.prop(self, 'auto_connect_volume')
        col.prop(self, 'auto_connect_displacement')
        col.prop(self, 'auto_connect_thickness')

    def draw_materials(self, layout, context):
        box = layout.box()
        box.label(text="Default Material Settings", icon='MATERIAL')
        box.prop(self, 'auto_apply_settings', emboss=True)

        col = box.column()
        row = col.row(align=True)
        row.prop(self, 'show_per_engine_settings', emboss=True, expand=True)
        col.active = self.auto_apply_settings
        col.separator()

        if self.show_per_engine_settings == 'EEVEE':
            col.prop(self, 'default_disp_method', icon='MOD_DISPLACE', emboss=True)
            row = col.row()
            row.label(text='Displacement Max Distance:')
            row.prop(self, 'displacement_max_distance', text='')
            col.prop(self, 'use_transparent_shadows', emboss=True)
            col.prop(self, 'default_render_method', icon='RENDER_STILL', emboss=True)
            col.prop(self, 'use_backface_culling', emboss=True)
            col.prop(self, 'use_backface_culling_shadow', emboss=True)
            col.prop(self, 'use_backface_culling_light_probe', emboss=True)
            col.prop(self, 'use_raytraced_transmission', emboss=True)
            col.prop(self, 'thickness_mode', emboss=True)
            col.prop(self, 'volume_intersection_method', emboss=True)
        else:
            col.prop(self, 'default_disp_method', icon='MOD_DISPLACE', emboss=True)
            col.prop(self, 'emission_sampling', emboss=True)
            col.prop(self, 'use_transparent_shadows', emboss=True)
            col.prop(self, 'bump_map_correction', emboss=True)
            col.prop(self, 'volume_sampling', emboss=True)
            col.prop(self, 'volume_interpolation', emboss=True)

    def draw_color_space(self, layout, context):
        box = layout.box()
        box.label(text="Auto Color Space Settings", icon='COLOR')

        row = box.row()
        row.prop(self, "color_space_color")
        row = box.row()
        row.prop(self, "color_space_utility")

    def draw_renaming(self, layout, context):
        box = layout.box()
        box.label(text="Naming Conventions", icon='OUTLINER_OB_FONT')

        box.prop(self, "auto_rename")
        if self.auto_rename:
            col = box.column(align=True)
            col.prop(self, "use_folder_name")
            col.prop(self, "sanitize_name")
            col.prop(self, "name_prefix", text="Prefix")
            col.prop(self, "name_suffix", text="Suffix")

    def draw_support(self, layout, context):
        box = layout.box()
        box.label(text="Support and Documentation", icon='HELP')

        row = box.row()
        op = row.operator("wm.url_open", text="Online Documentation", icon='URL')
        op.url = "https://github.com/r-kez/k_tools_texture_map_loader/wiki"

        op = row.operator("wm.url_open", text="Report a Bug", icon='URL')
        op.url = "https://github.com/r-kez/k_tools_texture_map_loader/issues"

    def draw(self, context):
        layout = self.layout

        tabs_row1 = [
            ('MAP_TYPES', "Map Types", 'IMAGE_RGB'),
            ('LOADING', "Loading", 'FILE_IMAGE'),
            ('CONNECTIONS', "Auto Connect", 'CENTER_ONLY'),
            ('MATERIAL', "Material", 'MATERIAL'),
            ('COLOR_SPACE', "Color Space", 'COLOR'),
        ]
        tabs_row2 = [
            ('RENAMING', "Naming", 'OUTLINER_OB_FONT'),
            ('SHORTCUTS', "Shortcuts", 'KEYINGSET'),
            ('ASSETS', "Assets", 'ASSET_MANAGER'),
            ('SUPPORT', "Support", 'HELP'),
        ]

        col = layout.column(align=True)
        row1 = col.row(align=True)
        for tab_id, name, icon in tabs_row1:
            row1.prop_enum(self, "active_tab", tab_id, text=name, icon=icon)

        row2 = col.row(align=True)
        for tab_id, name, icon in tabs_row2:
            row2.prop_enum(self, "active_tab", tab_id, text=name, icon=icon)

        layout.separator()

        if self.active_tab == 'MAP_TYPES':
            self.draw_map_types(layout, context)
        elif self.active_tab == 'LOADING':
            self.draw_loading(layout, context)
        elif self.active_tab == 'CONNECTIONS':
            self.draw_connections(layout, context)
        elif self.active_tab == 'MATERIAL':
            self.draw_materials(layout, context)
        elif self.active_tab == 'COLOR_SPACE':
            self.draw_color_space(layout, context)
        elif self.active_tab == 'RENAMING':
            self.draw_renaming(layout, context)
        elif self.active_tab == 'SHORTCUTS':
            self.draw_shortcuts(layout, context)
        elif self.active_tab == 'ASSETS':
            self.draw_assets(layout, context)
        elif self.active_tab == 'SUPPORT':
            self.draw_support(layout, context)


classes = (
    TML_MapTypeKeywords,
    TML_UL_KeywordList,
    TML_OT_KeywordListAdd,
    TML_OT_KeywordListRemove,
    TML_OT_KeywordListRestore,
    TML_Preferences,
)


def register():
    """Registers all addon classes."""
    for cls in classes:
        bpy.utils.register_class(cls)
    
    prefs_addon = bpy.context.preferences.addons.get(__package__)
    if prefs_addon:
        populate_default_keywords(prefs_addon.preferences)


def unregister():
    """Unregisters all addon classes."""
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)