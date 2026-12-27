# Créditos

O código deste repositório é MIT. O instalador baixa programas e modelos de outras pessoas, cada um com a própria licença. Nenhum deles está incluído aqui.

| O quê | De quem | Licença | Para quê |
| --- | --- | --- | --- |
| [ComfyUI](https://github.com/comfyanonymous/ComfyUI) | comfyanonymous e colaboradores | GPL-3.0 | Motor de imagem, executado como programa separado |
| [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | Black Forest Labs | Apache 2.0 | Modelo que desenha |
| [VAE do FLUX.2](https://huggingface.co/Comfy-Org/flux2-dev) | Black Forest Labs | Apache 2.0 | Transforma o resultado do modelo em imagem |
| [Wan 2.2 I2V A14B](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B), nos [arquivos da Comfy-Org](https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged) | Alibaba (Wan) | Apache 2.0 | Modelo que faz os personagens se moverem |
| [LightX2V](https://huggingface.co/lightx2v/Wan2.2-Lightning), 4 passos | LightX2V | Apache 2.0 | Deixa o Wan 2.2 mais rápido |

As fotos do boneco cinza em `gerador/ajustes/guias/` foram feitas com um modelo que está incluído só como imagem:

| O quê | De quem | Licença | Para quê |
| --- | --- | --- | --- |
| [Universal Animation Library](https://github.com/J-Ponzo/gltf-universal-animation-library) | Quaternius | CC0 | Corpo do boneco 3D que mostra a pose ao modelo |

Antes de escrever este gerador, estudamos três projetos que valem a visita. Nenhum código deles foi copiado.

- [SpriteGenIA](https://github.com/JhonZacipa/SpriteGenIA), de Jhon Zacipa (Apache 2.0): a primeira versão deste gerador rodava sobre ele, e a forma de falar com o FLUX.2 Klein no ComfyUI foi aprendida ali.
- [comfy-sprite-lab](https://github.com/themessie/comfy-sprite-lab), de themessie (MIT): folhas de personagem andando.
- [SpriteKiln](https://github.com/brunocpf/spritekiln), de brunocpf (GPL-3.0): personagens, rotações e cenários.
