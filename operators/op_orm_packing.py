import bpy
import os
import re
from bpy_extras.io_utils import ImportHelper
from .. import utils

class TML_OT_AutoFindORMFiles(bpy.types.Operator, ImportHelper):
    """Select one map (e.g., Roughness) and let K-Tools find the AO and Metallic in the same folder"""
    bl_idname = "tml.auto_find_orm_files"
    bl_label = "Select Base Map to Auto-Fill"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(
        default="*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.tga",
        options={'HIDDEN'},
    ) # type: ignore

    def execute(self, context):
        filepath = self.filepath
        directory = os.path.dirname(filepath)
        filename = os.path.basename(filepath)
        
        prefs = utils.get_addon_preferences(context)
        kw_map = utils.build_keyword_map(prefs)
        props = context.window_manager.tml_orm_props
        
        # Reseta os caminhos
        props.path_ao = ""
        props.path_rough = ""
        props.path_metal = ""
        
        # Regex Inteligente: Descobre o prefixo do arquivo (ex: "Wood_01_roughness.png" -> "Wood_01")
        base_match = re.match(r"^(.*?)[_.-]?(ao|roughness|metallic|rough|metal|color|albedo)", filename, re.IGNORECASE)
        base_prefix = base_match.group(1) if base_match else ""
        
        files = [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
        
        # Procura pelos mapas irmãos na mesma pasta usando o Keyword Map
        for f in files:
            # Se achamos um prefixo, filtra apenas os arquivos que pertencem ao mesmo material
            if base_prefix and not f.startswith(base_prefix):
                continue
                
            f_lower = f.lower()
            if any(kw in f_lower for kw in kw_map.get("AmbientOcclusion", [])):
                props.path_ao = os.path.join(directory, f)
            elif any(kw in f_lower for kw in kw_map.get("Roughness", [])):
                props.path_rough = os.path.join(directory, f)
            elif any(kw in f_lower for kw in kw_map.get("Metalness", []) + kw_map.get("Metallic", [])):
                props.path_metal = os.path.join(directory, f)
                
        # Sugere um nome de saída limpo
        props.output_name = f"{base_prefix}_ORM" if base_prefix else "Packed_ORM"

        # Reabre a janela principal com os dados preenchidos
        bpy.ops.tml.convert_orm_disk('INVOKE_DEFAULT')
        return {'FINISHED'}


class TML_OT_ConvertORMDisk(bpy.types.Operator):
    """Standalone tool to convert loose textures into an ORM map and save it to disk"""
    bl_idname = "tml.convert_orm_disk"
    bl_label = "Disk ORM Converter"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        # Abre o Pop-up flutuante
        return context.window_manager.invoke_props_dialog(self, width=450)

    def draw(self, context):
        layout = self.layout
        props = context.window_manager.tml_orm_props

        # Header com Botão de Limpar
        row = layout.row(align=True)
        row.label(text="Input Maps:", icon='IMPORT')
        row.operator("tml.clear_orm_paths", text="Clear All", icon='X')

        box = layout.box()
        # Dica: usar layout.row(align=True) com o operador de limpar individual 
        # seria o ideal, mas o botão "Clear All" acima já resolve o fluxo.
        box.prop(props, "path_ao")
        box.prop(props, "path_rough")
        box.prop(props, "path_metal")
        
        layout.separator()

        # Configurações de Saída
        layout.label(text="Output Settings:", icon='EXPORT')
        box = layout.box()
        box.prop(props, "output_name")
        box.prop(props, "use_custom_output")
        if props.use_custom_output:
            box.prop(props, "output_dir")

    def execute(self, context):
        props = context.window_manager.tml_orm_props
        
        ao_img, rough_img, metal_img = None, None, None
        
        try:
            # 1. Carrega as imagens silenciosamente na memória
            if props.path_ao and os.path.exists(bpy.path.abspath(props.path_ao)):
                ao_img = bpy.data.images.load(bpy.path.abspath(props.path_ao))
            if props.path_rough and os.path.exists(bpy.path.abspath(props.path_rough)):
                rough_img = bpy.data.images.load(bpy.path.abspath(props.path_rough))
            if props.path_metal and os.path.exists(bpy.path.abspath(props.path_metal)):
                metal_img = bpy.data.images.load(bpy.path.abspath(props.path_metal))
            
            if not (ao_img or rough_img or metal_img):
                self.report({'ERROR'}, "No valid images found to convert.")
                return {'CANCELLED'}
                
            # 2. Define onde salvar
            if props.use_custom_output and props.output_dir:
                save_dir = bpy.path.abspath(props.output_dir)
            else:
                # Fallback: Salva na mesma pasta da primeira imagem que ele achar
                first_valid = props.path_ao or props.path_rough or props.path_metal
                save_dir = os.path.dirname(bpy.path.abspath(first_valid))
                
            # 3. Manda para o Motor NumPy!
            packed_img = utils.generate_packed_map(
                ao_img, rough_img, metal_img, 
                output_name=props.output_name, 
                save_to_disk=False, # Trataremos o salvamento manualmente aqui para ter controle total do diretório
                pack_to_blend=False
            )
            
            # 4. Salva no Disco e Limpa
            if packed_img:
                out_path = os.path.join(save_dir, f"{props.output_name}.png")
                packed_img.filepath_raw = out_path
                packed_img.file_format = 'PNG'
                packed_img.save()
                self.report({'INFO'}, f"Saved ORM to: {out_path}")
                
                # Deleta a imagem gerada da memória do Blender
                bpy.data.images.remove(packed_img)

        finally:
            # LIMPEZA DE VRAM: Sempre deleta as imagens importadas ao final da operação
            for img in [ao_img, rough_img, metal_img]:
                if img: 
                    bpy.data.images.remove(img)

        return {'FINISHED'}
    
class TML_OT_ClearORMPaths(bpy.types.Operator):
    """Reseta os caminhos de imagem do conversor ORM"""
    bl_idname = "tml.clear_orm_paths"
    bl_label = "Clear Paths"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        props = context.window_manager.tml_orm_props
        
        # Ativamos a trava para que o 'smart_auto_fill' ignore as mudanças agora
        props.is_auto_filling = True
        
        try:
            props.path_ao = ""
            props.path_rough = ""
            props.path_metal = ""
            # Agora limpamos o nome também para garantir um reset total
            props.output_name = "Packed_ORM"
        finally:
            # Desativamos a trava para que o auto-fill volte a funcionar no próximo clique manual
            props.is_auto_filling = False
            
        return {'FINISHED'}

classes = (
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