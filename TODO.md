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

### 2. 🧱 Reconhecimento Automático de UDIM & Recarregar Texturas (Alt + R) (Concluído)

**Objetivo:** Permitir reconhecimento nativo de texturas com tiles UDIM (ex: `1001`, `1002`), operador para recarregar imagens do material ativo com atalho `Alt + R` e controle de `image.source` no painel *Advanced Settings*.

#### 🎯 Benefícios & O que foi feito
1. **Auto Reconhecimento UDIM (`image.source = 'TILED'`):**
   - Detecção automática de nomes com padrão numérico UDIM (`1001` - `1999`) em [utils.py](file:///f:/BKP/Addons/Blender%20Addons/Personal%20Addons/Free/Texture%20Map%20Loader/k_tools_texture_map_loader/utils.py).
   - O filtro `filter_redundant_maps` seleciona automaticamente o tile base (`1001`) para cada tipo de mapa, evitando nós duplicados.
   - O carregador atribui a imagem e ativa `img.source = 'TILED'`, fazendo o Blender carregar todos os tiles UDIM automaticamente.
   - Opção configurável nas Preferências do Addon (*Loading Behavior*): `Auto Detect UDIM`.
   - Indicador visual `UDIM (N)` na lista de nós de imagem quando a textura for tiled.
2. **Sistema de Reload de Texturas (`tml.reload_material_textures`):**
   - Operador [TML_OT_ReloadMaterialTextures](file:///f:/BKP/Addons/Blender%20Addons/Personal%20Addons/Free/Texture%20Map%20Loader/k_tools_texture_map_loader/operators/op_texture_loading.py) que recarrega todas as texturas do material ativo ou grupo alvo (`img.reload()`).
   - Atalho nativo registrado no Node Editor: `Alt + R`.
   - Botão de reload rápido adicionado na barra principal do painel (ao lado de *Load Texture Set* e *Clean*).
   - Configuração de atalho acessível na aba *Shortcuts* das preferências com botão de restauração.
3. **Input `image.source` no Painel (Advanced Settings):**
   - Propriedade `image_source` adicionada em [TML_ToolProperties](file:///f:/BKP/Addons/Blender%20Addons/Personal%20Addons/Free/Texture%20Map%20Loader/k_tools_texture_map_loader/tool_properties.py) com opções `Single Image (FILE)`, `UDIM Tiles (TILED)`, `Sequence (SEQUENCE)` e `Movie (MOVIE)`.
   - Exibida no painel N sob a seção recolhível *Advanced Settings*.
   - Integrada com `Get Settings` e `Apply Settings` em lote.

---

### 3. 🎨 Reorganização, Aba Unificada & Modo Foco no Painel N (Concluído)

**Objetivo:** Deixar o painel N limpo, intuitivo e com foco contextual quando um nó Map Loader estiver ativo.

#### 🎯 O que foi feito
1. **Aba Unificada de Texturas (`Textures & Loader`):**
   - Em vez de dividir carregamento e visualização em abas separadas, a aba **Textures & Loader** reúne todo o ciclo de trabalho com texturas em um só lugar: ações rápidas (`Load Texture Set`, `Reload / Alt+R`, `Clean`), a lista detalhada de mapas/nós de imagem (`Diffuse`, `Normal`, `Roughness`, etc. com UDIM, status e color space) e gaveta recolhível de `Advanced Settings` (Sampling, Projection, Blend, Extension, Source, Get/Apply).
2. **Modo Foco Contextual (Inspector do Loader):**
   - Quando um nó de **Map Loader** estiver selecionado no Shader Editor:
     - O painel entra automaticamente em **Modo Foco** (`🎯 Focus: [Loader Name]`).
     - Elementos secundários como o botão `One-Click Setup` e a gaveta de `Settings` são temporariamente ocultados, liberando espaço vertical e permitindo foco 100% no loader selecionado.
   - Quando nenhum loader estiver selecionado:
     - O botão `One-Click Setup` e a gaveta `Settings` reaparecem em destaque para setup rápido de materiais novos.
3. **Menu em 2 Linhas com Proporção Equilibrada:**
   - Linha 1: `[ 🖼️ Textures & Loader ]` (aba principal em largura total).
   - Linha 2: `[ 🧩 Node Groups ]` `[ ⚙️ Utility Tools ]` (ferramentas secundárias lado a lado com 50% de largura cada).
   - Elimina truncamento de texto e permite ícones legíveis em qualquer largura de sidebar.

---

### 4. 🗃️ Outras Ideias & Melhorias Futuras
- [ ] **Modo de Conexão Rápida sem Grupos (Direct Image Nodes Setup):** Opção de carregar texturas gerando nós de `ShaderNodeTexImage` individuais diretamente conectados ao Principled BSDF (estilo Node Wrangler `Ctrl + Shift + T`).
- [ ] **Auto Normal Map Strength & Invert Y:** Opção rápida no painel para inverter o canal Green (DirectX vs OpenGL) quando usando Principled BSDF direto.
- [ ] **Presets de Mapeamento UV:** Suporte a triplanar/box mapping automático com blend factor.

