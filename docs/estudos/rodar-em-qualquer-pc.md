# Estudo: até onde a Pixelamia roda em "qualquer PC"

Pesquisa de 23/12/2026. É uma recomendação: nada aqui foi ligado no programa ainda.

De onde vem cada número:

- **Medido:** rodamos na RTX 5070 de 12 GB (Ryzen 9 7900, 32 GB de RAM).
- **Publicado:** outra pessoa mediu. O link está ao lado.
- **Estimativa:** conta nossa a partir dos outros dois. Precisa de teste.

## Resposta curta

- **Desenhar** pode chegar a quase todo PC com placa de vídeo dos últimos anos, inclusive AMD. O modelo continua o mesmo, só que em arquivos menores.
- **Animar com vídeo** (andar, atacar) continua pedindo placa NVIDIA de 8 GB ou mais e bastante RAM.
- **Sem placa de vídeo** o desenho sai, mas leva minutos por imagem. Serve para um objeto de vez em quando, não para criar um personagem inteiro.
- **3D por IA** é a parte mais pesada. Para a Pixelamia, um boneco 3D pronto, com esqueleto, resolve as poses sem placa de vídeo.

## O que dá para esperar em cada PC

| PC | Desenhar | Animar com vídeo | O que se perde |
| --- | --- | --- | --- |
| NVIDIA de 12 GB ou mais | 4 a 18 s por imagem, até 30 s com retoque (medido) | cerca de 75 s por direção (medido na 5070); 5 min por vídeo em uma RTX 3060 de 12 GB ([publicado](https://insiderllm.com/guides/local-ai-video-generation/), outro tamanho de vídeo) | Nada |
| NVIDIA de 8 GB | 15 a 30 s, só com texto, em uma RTX 3060 Ti ([publicado](https://localaimaster.com/blog/run-flux-on-low-vram-gpu)) | cerca de 3 min por vídeo de 480 x 480, 81 quadros e 6 passos ([publicado](https://www.runflow.io/blog/comfyui-wan-2-2-image-to-video)). O nosso (640 x 640, 49 quadros, 4 passos) deve ficar perto disso (estimativa) | Tempo. Os modelos comprimidos podem perder um pouco de detalhe |
| NVIDIA de 4 a 6 GB | Deve funcionar, trazendo o modelo da RAM aos poucos. Não achei tempo confiável | Não prometer | Tempo, e talvez detalhe |
| AMD RX 6000 ou mais nova | 10 a 16 s em uma RX 7800 XT e cerca de 29 s em uma RX 7600 XT, só com texto ([publicado](https://github.com/leejet/stable-diffusion.cpp/issues/1215)) | Pode funcionar, sem teste nosso | Instalação mais difícil no Windows |
| Vídeo integrado novo (Intel Arc) | cerca de 23 s em 512 x 512; em 1024 x 1024 falhou ([publicado](https://github.com/leejet/stable-diffusion.cpp/issues/1215)) | Não | Detalhe, por causa do tamanho menor |
| Sem placa de vídeo | 5 min e meio em 512 x 512 e 11 min em 1024 x 576, em um notebook Ryzen 5 PRO 4650U ([publicado](https://ai-suka.pages.dev/2026/04/12-flux2-klein-stable-diffusion-cpp-vulkan-cpu)) | Não | Tempo, e detalhe se o desenho for menor |

Os tempos publicados são quase todos de **uma imagem feita só com texto, em 4 passos**. Um personagem pesa bem mais: usa 8 passos, uma ou duas imagens de referência, retoque e até quatro tentativas quando há capa. Em um PC sem placa, uma direção pode passar de meia hora (estimativa).

Quem isso alcança: na pesquisa da Steam de novembro de 2026, [72% das placas são NVIDIA, 19% AMD e 8% Intel](https://windowsforum.com/news/steam-hardware-survey-november-2026-rtx-5070-overtakes-rtx-3060-by-a-narrow-margin.455207/). Entre os tamanhos de memória de vídeo, 35% têm 8 GB, 21% têm 12 GB e 17% têm 16 GB. A Valve parece ter mudado a forma de contar memória nesse mês, então use como ordem de grandeza. Na RAM, 41% têm 16 GB e 37% têm 32 GB. **O PC comum tem 8 GB de vídeo e 16 GB de RAM: é esse o alvo que vale perseguir.**

## Onde a Pixelamia pesa hoje

1. **O leitor de texto é maior que o modelo que desenha.** `qwen_3_4b` ocupa cerca de 8 GB dos 12 GB do download básico, sem compressão.
2. **O vídeo carrega dois modelos de cerca de 14 GB**, um depois do outro. O Windows chegou a 59,7 de 60,1 GB de memória, contando o arquivo de paginação (medido).
3. **Cada personagem são muitas imagens:** desenho, dobras, retoque e novas tentativas. Uma tentativa a menos economiza mais que qualquer ajuste no motor.
4. **O instalador só aceita NVIDIA.**

## O que fazer, em ordem

### 1. Trocar os arquivos por versões comprimidas do mesmo modelo

É o melhor ganho pelo menor trabalho: mudam dois nomes em `config.json` e dois endereços em `instalar.py`.

| Conjunto | Desenho | Leitor de texto | Total com o VAE | Para quem |
| --- | --- | --- | --- | --- |
| Hoje | fp8, 4 GB | sem compressão, 8 GB | 12,5 GB | |
| INT8 ConvRot | [4,1 GB](https://huggingface.co/rockerBOO/flux2-klein-4b-nvfp4-convrot) | [4,8 GB](https://huggingface.co/rockerBOO/qwen3-4b-nvfp4-convrot) | 9,2 GB | NVIDIA em geral |
| NVFP4 com INT8 | 2,9 GB | 3,8 GB | 7,0 GB | Só RTX 50 |
| INT4 com INT8 | 2,7 GB | 3,6 GB | 6,7 GB | Experimental |

- São Apache 2.0, como o original, mas foram feitos por uma pessoa da comunidade, que **não comparou a qualidade** com o original. É preciso comparar os nossos sprites antes.
- Outra versão INT8, medida em 48 imagens, ficou [tão perto do original quanto o fp8](https://huggingface.co/vistralis/FLUX.2-klein-4b-INT8-transformer) que já usamos. É um bom sinal, não uma prova.
- O ComfyUI lê ConvRot sem extensão [desde a v0.27](https://github.com/koshihikari77/paperspace-comfyui/issues/12). Usamos a v0.33.
- **Evitar GGUF no ComfyUI.** O [próprio projeto](https://github.com/Comfy-Org/ComfyUI#troubleshooting) manda remover e usar os formatos nativos, que diz serem mais de 2 vezes mais rápidos.

### 2. Rever como abrimos o motor

- O ComfyUI tem a **memória dinâmica** ([explicação](https://blog.comfy.org/p/dynamic-vram-in-comfyui-saving-local)), ligada sozinha em placas NVIDIA. Ela traz do disco só a parte do modelo em uso.
- Nós abrimos com `--reserve-vram 1.5`. Há [relato de falta de memória](https://github.com/Comfy-Org/ComfyUI/discussions/12699) com essa opção junto da memória dinâmica. A opção própria para isso é `--vram-headroom`, que já existe na v0.33.
- Usamos a reserva por causa das quedas do driver (evento 153). Por isso a troca precisa de teste, não pode ir direto.
- Vale atualizar o ComfyUI: a [v0.37](https://docs.comfy.org/changelog) baixou o pico de memória do Wan.

### 3. Perfis por tipo de PC

O instalador lê a memória da placa e escolhe o conjunto. A pessoa pode trocar depois. Os valores ficam em `ajustes/`, como o resto.

| Perfil | PC | Conjunto |
| --- | --- | --- |
| Completo | NVIDIA de 12 GB ou mais, 32 GB de RAM | O de hoje, comprimido se a qualidade empatar |
| Leve | NVIDIA de 6 a 8 GB, 16 GB de RAM | Comprimido, menos tentativas, movimentos por código |
| Compatível | AMD, Intel ou sem placa | Segundo motor (item 4), movimentos por código |

### 4. Um segundo motor para AMD, Intel e PC sem placa

O [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) (MIT) é um programa pequeno, sem PyTorch. Roda em NVIDIA, AMD, Intel e só no processador, aceita FLUX.2 Klein com imagens de referência e tem servidor com API.

- Download: cerca de 5,4 GB (desenho em Q4 com 2,6 GB, leitor com 2,5 GB e VAE), contra 12,5 GB mais o PyTorch.
- Em placa NVIDIA ele é mais lento: em janeiro, uma RTX 4090 fazia [6,7 passos por segundo contra 10,5 no ComfyUI](https://github.com/leejet/stable-diffusion.cpp/issues/1215). Por isso entra **ao lado** do ComfyUI, não no lugar.
- `servicos/motor.py` já isola o motor. Falta criar outro com `enviar` e `gerar`.
- A outra opção para AMD é o próprio ComfyUI com [ROCm](https://github.com/Comfy-Org/ComfyUI/blob/master/docs/installation.md), que no Windows pede Windows 11 e RX 6000 ou mais nova. O caminho antigo, DirectML, [foi removido na v0.46](https://freakyjolly.com/comfyui-directml-removed-fix/).

### 5. Movimentos sem modelo de vídeo

Respirar, flutuar, pular, tremer ao levar dano, piscar e brilhar podem ser feitos por código sobre o desenho parado. Roda em qualquer PC, na hora e sem download. Andar e atacar bem ainda precisam do vídeo.

## Modelos que olhamos

| Modelo | Licença | Decisão |
| --- | --- | --- |
| FLUX.2 Klein 4B | Apache 2.0 | **Fica.** Bom, rápido (4 passos) e livre |
| [FLUX 3 Image Klein](https://localaimaster.com/blog/flux-3-klein-local-setup) (outubro de 2026) | Própria: uso comercial das imagens só para quem fatura menos de US$ 5 milhões por ano, com condições | **Não é mais leve:** 16 passos e 5,8 GB em INT8. Mas é novo, e o fabricante publica 7,7 s em uma RTX 5070. Só como opção de qualidade, se a licença for aceita |
| Wan 2.2 I2V 14B | Apache 2.0 | **Fica** para os movimentos. Há versões INT8 com relatos de 5 a 10% de ganho sobre o fp8, pouco para trocar por velocidade |
| [Wan 2.2 5B Turbo](https://huggingface.co/hum-ma/Wan2.2-TI2V-5B-Turbo-GGUF) | Apache 2.0 | **Testar para 8 GB.** São 3 a 5 GB em vez de 28. Risco: ele [resume a imagem em blocos de 32 pixels](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B), o dobro do 14B em cada direção, e pode perder olhos e mãos |
| FramePack, HunyuanVideo e Hunyuan3D | Tencent, exclui União Europeia, Reino Unido e Coreia do Sul | Fora |

O VAE leve [LightTAE](https://huggingface.co/lightx2v/Autoencoders/blob/main/README.md) transforma o vídeo em quadros com 0,4 GB em vez de 10 GB, com qualidade um pouco menor. Como reduzimos tudo a 64 pixels, talvez não faça diferença. Entra no teste.

Ideia sem prova: o boneco cinza da pose não precisa de 1024 pixels. Enviar em 512 cortaria cerca de um quarto da conta quando há duas referências. Já o desenho em si deve ficar em 1024: nesse tamanho, cada pixel de um sprite de 64 ocupa um bloco inteiro do modelo.

## 3D

| Ferramenta | Faz | Memória de vídeo | Licença |
| --- | --- | --- | --- |
| [TripoSR](https://github.com/VAST-AI-Research/TripoSR) | Imagem vira 3D simples | 6 GB; também roda sem placa | MIT |
| [TripoSG](https://github.com/VAST-AI-Research/TripoSG) | Forma, sem pintura | 8 GB | MIT |
| [Pixal3D](https://github.com/dreamrec/ComfyUI-Pixal3D) | Imagem vira 3D pintado | 10 GB no mínimo (até 2 min), 14 a 17 GB no normal | MIT, com partes de terceiros |
| [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) | Imagem vira 3D pintado | 24 GB no oficial; [cerca de 6 GB comprimido, em 8 min](https://dailytopai.com/article/how-to-run-trellis-2-3d-ai-locally-on-just-6gb-vram-with-gguf-44.html) (uma fonte só) | MIT, mas o oficial usa o nvdiffrast, que [proíbe uso comercial](https://github.com/NVlabs/nvdiffrast/blob/main/LICENSE.txt) |
| [UniRig](https://github.com/VAST-AI-Research/UniRig) | Põe esqueleto | 8 GB | MIT |
| [SkinTokens](https://github.com/VAST-AI-Research/SkinTokens) | Põe esqueleto, mais novo | 14 GB: não cabe na RTX 5070 de 12 GB | MIT |

O 3D ajuda em pixel art porque o mesmo modelo, visto de vários lados, nunca muda de roupa nem de tamanho. Mas gerar um 3D por personagem soma três etapas pesadas (forma, pintura, esqueleto), e o rosto ainda precisaria ser redesenhado em pixel art.

**Recomendação:** não gerar 3D por IA agora. Usar um boneco pronto de domínio público (CC0), já com esqueleto e movimentos, para montar poses de ataque, rolamento e magia. Isso roda no processador e serve de guia para o Klein, como o boneco cinza de hoje. Nos testes de 22/12 o Klein rápido copiou bem o personagem, mas quase não mexeu as pernas; o guia mais forte acertou a pose e perdeu a cara. Para andar, o vídeo segue melhor.

## Fora do plano

- **Google Colab grátis:** [não permite](https://freakyjolly.com/google-colab-free-gpu-limits/) telas como a do ComfyUI.
- **Placa alugada ou servidor nosso:** custa dinheiro e quebra o combinado de não enviar nada para fora do computador.

## Teste proposto

Na RTX 5070, uns 30 minutos de placa e cerca de 16 GB de download. **Só com o dono do PC avisado e de acordo.**

1. Mesmos 6 pedidos e mesmas sementes, com os arquivos de hoje, INT8 e NVFP4. Comparar os sprites lado a lado, sem dizer qual é qual.
2. Repetir o melhor com `--vram-headroom` no lugar de `--reserve-vram`, anotando memória e quedas.
3. Repetir reservando 4 GB da placa, para imitar uma de 8 GB. É uma aproximação: não mede uma placa mais lenta.

Se o INT8 ou o NVFP4 empatar no olho, ele vira o padrão. O Wan 5B e o segundo motor ficam para rodadas próprias.

## O que não conseguimos confirmar

- Nenhum tempo com imagens de referência em placas de 8 GB, que é o nosso caso de personagens.
- Os tempos publicados vêm de blogs e relatos, cada um com uma versão e uma máquina.
- A queda de RAM com arquivos menores: esperada, não medida.
