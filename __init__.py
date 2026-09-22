import bpy
from . import preferences
from .ui import ui_panel
from . import properties_general
from . import tool_properties
from . import operators
from .properties import properties_orm

classes = (
    )

addon_keymaps = []

def register():
    properties_general.register()
    properties_orm.register()
    tool_properties.register()
    preferences.register()
    ui_panel.register()
    operators.register()

    
    """Registers all addon classes."""
    for cls in classes:
        bpy.utils.register_class(cls)

    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name='Node Editor', space_type='NODE_EDITOR')
        # Tenta criar o atalho inicial
        kmi1 = km.keymap_items.new("tml.one_click_setup", 'T', 'PRESS', alt=True)
        addon_keymaps.append((km, kmi1))
        kmi2 = km.keymap_items.new("tml.reload_material_textures", 'R', 'PRESS', alt=True)
        addon_keymaps.append((km, kmi2))
    

def unregister():
    """Unregisters all addon classes."""
    for km, kmi in addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    addon_keymaps.clear()

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

    operators.unregister()
    ui_panel.unregister()
    preferences.unregister()
    properties_general.unregister()
    properties_orm.unregister()
    tool_properties.unregister()


if __name__ == "__main__":
    register()