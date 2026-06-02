import bpy
import os
import re
from .. import utils

def smart_auto_fill(self, context):
    """Preenche mapas dinamicamente lendo as regras do usuário e ignorando sufixos (ex: _2k)."""
    if self.is_auto_filling:
        return
        
    base_path = self.path_rough or self.path_ao or self.path_metal
    if not base_path:
        return
        
    abs_path = bpy.path.abspath(base_path)
    if not os.path.exists(abs_path):
        return
        
    directory = os.path.dirname(abs_path)
    filename = os.path.basename(abs_path)
    
    # 1. Carrega as preferências PRIMEIRO
    prefs = None
    try:
        prefs = utils.get_addon_preferences(context)
    except Exception:
        pass

    kw_map = utils.build_keyword_map(prefs) if prefs else {}
    
    kw_ao, kw_rough, kw_metal = [], [], []
    
    if not kw_map:
        kw_ao = ["ao", "ambientocclusion", "_ao"]
        kw_rough = ["rough", "roughness", "_rgh", "gloss"]
        kw_metal = ["metal", "metallic", "metalness", "_met"]
        all_keywords = kw_ao + kw_rough + kw_metal + ["color", "albedo", "diffuse", "normal"]
    else:
        for kw, (map_type, data_type) in kw_map.items():
            if map_type == "AmbientOcclusion": kw_ao.append(kw)
            elif map_type == "Roughness": kw_rough.append(kw)
            elif map_type in ["Metalness", "Metallic"]: kw_metal.append(kw)
        all_keywords = list(kw_map.keys())

    # 2. Ordena as keywords por tamanho (para que "metalness" seja achado antes de "metal")
    all_keywords.sort(key=len, reverse=True)

    # 3. Descobre o prefixo ignorando tags de resolução (ex: "_2k")
    name_without_ext = os.path.splitext(filename.lower())[0]
    best_index = -1
    
    for kw in all_keywords:
        # Pega a última ocorrência da keyword no nome
        idx = name_without_ext.rfind(kw)
        if idx > best_index:
            best_index = idx

    if best_index == -1:
        print(f"K-Tools Debug: Abortado. Nenhuma keyword conhecida no arquivo '{filename}'")
        return
        
    # O prefixo é tudo o que vem ANTES da keyword encontrada
    base_prefix_raw = filename[:best_index]
    # Limpa traços e underlines pendurados (Ex: "Wood_" vira "Wood")
    base_prefix = base_prefix_raw.rstrip("_.- ")
    
    if not base_prefix:
        return
        
    # 4. Inicia a varredura na pasta
    files = [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
    
    self.is_auto_filling = True # Trava de segurança
    
    try:
        for f in files:
            # Só olha arquivos do mesmo material
            if not f.startswith(base_prefix) or f == filename:
                continue
                
            f_lower = f.lower()
            
            if not self.path_ao and any(kw in f_lower for kw in kw_ao):
                self.path_ao = os.path.join(directory, f)
            elif not self.path_rough and any(kw in f_lower for kw in kw_rough):
                self.path_rough = os.path.join(directory, f)
            elif not self.path_metal and any(kw in f_lower for kw in kw_metal):
                self.path_metal = os.path.join(directory, f)
                
        if self.output_name == "Packed_ORM":
            self.output_name = f"{base_prefix}_ORM"
            
    finally:
        self.is_auto_filling = False

class TML_ORM_ToolProperties(bpy.types.PropertyGroup):
    is_auto_filling: bpy.props.BoolProperty( # type: ignore
        default=False,
        )

    path_ao: bpy.props.StringProperty( # type: ignore
        name="AO Map", 
        subtype='FILE_PATH', 
        description="Select the Ambient Occlusion map",
        update=smart_auto_fill
    )
    path_rough: bpy.props.StringProperty( # type: ignore
        name="Roughness Map", 
        subtype='FILE_PATH', 
        description="Select the Roughness map",
        update=smart_auto_fill
    )
    path_metal: bpy.props.StringProperty( # type: ignore
        name="Metallic Map", 
        subtype='FILE_PATH', 
        description="Select the Metallic map",
        update=smart_auto_fill
    )
    
    use_custom_output: bpy.props.BoolProperty( # type: ignore
        name="Save in Custom Location", 
        default=False
    )
    output_dir: bpy.props.StringProperty( # type: ignore
        name="Output Folder", 
        subtype='DIR_PATH',
        description="Custom folder to save the ORM map"
    )
    output_name: bpy.props.StringProperty( # type: ignore
        name="Output Name", 
        default="Packed_ORM"
    )

# Lembre-se de registrar essa classe no seu __init__.py junto com as outras:
# bpy.utils.register_class(TML_ORM_ToolProperties)
# bpy.types.WindowManager.tml_orm_props = bpy.props.PointerProperty(type=TML_ORM_ToolProperties)

classes = (
    TML_ORM_ToolProperties,
)

def register():
    # 1. Register classes
    for cls in classes:
        bpy.utils.register_class(cls)
        
    # 2. Create the property pointer in the WindowManager
    bpy.types.WindowManager.tml_orm_props = bpy.props.PointerProperty(type=TML_ORM_ToolProperties)

def unregister():
    # 1. Remove the property pointer safely
    if hasattr(bpy.types.WindowManager, "tml_orm_props"):
        del bpy.types.WindowManager.tml_orm_props
        
    # 2. Unregister classes in reverse order
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)