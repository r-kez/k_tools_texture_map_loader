import bpy
from .op_texture_loading import (
    TML_OT_LoadTextureSet,
    TML_OT_OneClickSetup,
    TML_OT_CleanImageNodes,
    TML_OT_ImageListInfo,
    TML_OT_ReloadMaterialTextures,
)
from .op_node_insertion import (
    TML_OT_AddAssetGroupBase,
    TML_OT_AddMappingNode,
    TML_OT_AddMapLoaderNode,
    TML_OT_AddBsdfNode,
    TML_OT_AddAdvTrans,
    TML_OT_AddAdvNoise,
    TML_OT_AddParallaxNode,
    TML_OT_SelectMapLoader,
)
from .op_node_connections import (
    TML_OT_ConnectGroups,
    TML_OT_ResetGroupInputs,
    TML_OT_UpdateNodeGroup,
)
from .op_material_conversions import (
    TML_OT_ConvertPrincipledToKTools,
    TML_OT_ConvertKToolsToPrincipled,
    TML_OT_ConvertImagesToLoader,
)
from .op_batch_settings import (
    TML_OT_GetBatchSettings,
    TML_OT_ApplyBatchSettings,
    TML_OT_ApplyMaterialSettings,
)
from .op_system_integration import (
    TML_OT_ToggleAssetLibrary,
    TML_OT_RegisterShortcut,
    TML_OT_RegisterReloadShortcut,
    TML_OT_PackTextures,
)
from .op_orm_packing import (
    TML_OT_AutoFindORMFiles,
    TML_OT_ConvertORMDisk,
    TML_OT_ClearORMPaths,
)

classes = (
    TML_OT_LoadTextureSet,
    TML_OT_OneClickSetup,
    TML_OT_CleanImageNodes,
    TML_OT_ImageListInfo,
    TML_OT_ReloadMaterialTextures,
    TML_OT_AddAssetGroupBase,
    TML_OT_AddMappingNode,
    TML_OT_AddMapLoaderNode,
    TML_OT_AddBsdfNode,
    TML_OT_AddAdvTrans,
    TML_OT_AddAdvNoise,
    TML_OT_AddParallaxNode,
    TML_OT_SelectMapLoader,
    TML_OT_ConnectGroups,
    TML_OT_ResetGroupInputs,
    TML_OT_UpdateNodeGroup,
    TML_OT_ConvertPrincipledToKTools,
    TML_OT_ConvertKToolsToPrincipled,
    TML_OT_ConvertImagesToLoader,
    TML_OT_GetBatchSettings,
    TML_OT_ApplyBatchSettings,
    TML_OT_ApplyMaterialSettings,
    TML_OT_ToggleAssetLibrary,
    TML_OT_RegisterShortcut,
    TML_OT_RegisterReloadShortcut,
    TML_OT_PackTextures,
    TML_OT_AutoFindORMFiles,
    TML_OT_ConvertORMDisk,
    TML_OT_ClearORMPaths,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
