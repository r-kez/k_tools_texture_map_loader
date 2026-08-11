# 📋 K-Tools: Texture Map Loader - Backlog & TODO

## ✅ Features Concluídas

---

### 1. 🔀 Suporte a Principled BSDF Nativo do Blender (Concluído)

**Objetivo:** Permitir que o usuário escolha entre usar o shader proprietário (**K-Tools: BSDF**) ou o **Principled BSDF nativo** do Blender ao carregar texturas e executar o *One-Click Setup*.

#### 🎯 Motivações & Benefícios
- **Compatibilidade de Exportação:** Facilita pipelines de exportação (glTF, FBX, USD, Unreal Engine, Unity) que exigem o `ShaderNodeBsdfPrincipled` padrão na raiz do material.
- **Workflow Flexível:** Usuários que preferem nós padrão do Blender sem grupos customizados adicionais.
- **Leveza:** Criação direta de nós padrão sem necessidade de carregar grupos de assets externos para o shader.

---

#### 📐 Especificação Técnica

##### A. Configuração & Preferências (UI / Tool Props)
1. **Propriedade de Escolha de Shader:**
   - Adicionar `target_shader_type` (ou `bsdf_mode`) em:
     - `TML_Preferences` (em aba *Loading* ou *Material*).
     - `TML_ToolProperties` (para alternar rápido no painel N / Sidebar).
     - Parâmetro no operador `tml.one_click_setup`.
   - Opções da Enum:
     - `'K_TOOLS'`: "K-Tools BSDF (Asset Node Group)"
     - `'PRINCIPLED'`: "Blender Principled BSDF (Native)"

##### B. Mapeamento de Sockets (Loader ➔ Principled BSDF)
Suporte adaptativo para Blender 4.0+ e 5.0+:

| Saída do Texture Loader | Entrada no Principled BSDF (Blender 4.0+) | Observações / Nós Intermediários |
|---|---|---|
| **Base Color** | `Base Color` | Se houver AO carregado, pode inserir um nó `Mix (Color - Multiply)` |
| **Metalness** | `Metallic` | Direto |
| **Roughness** | `Roughness` | Direto |
| **Alpha** | `Alpha` | Direto |
| **Normal** | `Normal` | Conectado via nó intermediário `Normal Map` |
| **Transmission** | `Transmission Weight` | No Blender 4.0+ é `Transmission Weight` |
| **Emission Color** | `Emission Color` | Direto |
| **Subsurface Weight** | `Subsurface Weight` | Direto |
| **Displacement** | `Displacement` *(no Material Output)* | Conectado ao `Displacement` node do Material Output |
| **Ambient Occlusion** | Mix / Multiply com Base Color | Opcional: multiplicar AO com Base Color |

##### C. Atualização nos Operadores
1. **`tml.one_click_setup`**:
   - Verificar `prefs.target_shader_type` ou `tool_props.target_shader_type`.
   - Se `'PRINCIPLED'`:
     - Cria nó nativo `ShaderNodeBsdfPrincipled`.
     - Cria nó intermediário `ShaderNodeNormalMap` se houver mapa Normal.
     - Conecta `TML Loader` ➔ `Principled BSDF` ➔ `Material Output`.
2. **`tml.connect_groups`**:
   - Expandir o `poll` para permitir seleção mista: `TML Loader` + `ShaderNodeBsdfPrincipled` + `Material Output`.
   - Implementar lógica de conexão automática para sockets do `BSDF_PRINCIPLED`.
3. **Conversor Bidirecional (`op_material_conversions.py`)**:
   - `tml.convert_principled` (*Principled ➔ K-Tools BSDF*) - já existente.
   - `tml.convert_ktools_to_principled` (*K-Tools BSDF ➔ Principled BSDF*) - nova função para retrocompatibilidade.

---

### 2. 🗃️ Outras Ideias & Melhorias Futuras
- [ ] **Modo de Conexão Rápida sem Grupos (Direct Image Nodes Setup):** Opção de carregar texturas gerando nós de `ShaderNodeTexImage` individuais diretamente conectados ao Principled BSDF (estilo Node Wrangler `Ctrl + Shift + T`).
- [ ] **Auto Normal Map Strength & Invert Y:** Opção rápida no painel para inverter o canal Green (DirectX vs OpenGL) quando usando Principled BSDF direto.
- [ ] **Presets de Mapeamento UV:** Suporte a triplanar/box mapping automático com blend factor.
