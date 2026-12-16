# 🔲 ChampionCHIP RV32 — Processador RISC-V do RTL ao Silício

### SystemVerilog · RISC-V (RV32I + Zmmul + Xicrc) · Icarus Verilog · Verilator · Yosys · OpenLane 2 · SkyWater SKY130 · Python · Docker · GitHub Actions

[![verificacao-rtl](https://github.com/Yuri-Fernando/championchip-rv32-sky130/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuri-Fernando/championchip-rv32-sky130/actions/workflows/ci.yml)
![ISA](https://img.shields.io/badge/ISA-47%2F47%20(RTL)-2a78d6)
![mutation score](https://img.shields.io/badge/mutation%20score-13%2F13-0a8a0a)
![DRC LVS](https://img.shields.io/badge/DRC%20%C2%B7%20LVS-0%20%C2%B7%200-0a8a0a)
![clock](https://img.shields.io/badge/clock-33,3%20MHz-c8742a)
![gate-level SDF](https://img.shields.io/badge/gate--level%20SDF-3%20corners%20PASS-0a8a0a)
![ChipInventor](https://img.shields.io/badge/ChipInventor-firmware%20PASS-0a8a0a)
![versão](https://img.shields.io/badge/vers%C3%A3o-v1.3-4a5563)
![PDK](https://img.shields.io/badge/PDK-SKY130%20130nm-4a5563)
![license](https://img.shields.io/badge/license-MIT-4a5563)

## Status

🟡 **Entrega técnica da Fase 2 concluída — v1.3** — o **firmware oficial
de validação** (publicado em 28/10/2026) executa até o laço de PASS (`x4 = 0`)
em RTL, na **plataforma ChipInventor** (Advanced Simulation), na netlist
gate-level e na netlist com os atrasos reais do layout (SDF) nos corners lento,
rápido e típico. O Xicrc usa CRC-16/CCITT-FALSE, a única variante que reproduz
o vetor oficial: **47/47 instruções**. GDSII com DRC 0, LVS 0, timing fechado
com restrições de sign-off e folga de +3,18 ns a 30 ns
([ADR-022](docs/governance/DECISIONS.md)), agora também com vistas 3D. O
relatório técnico foi entregue à organização; falta o vídeo.

📊 **[Dashboard interativo com todos os resultados](https://yuri-fernando.github.io/championchip-rv32-sky130/)**

**ChipInventor:** os 14 módulos foram criados como blocos na plataforma e o
firmware oficial passou na Advanced Simulation (prints em
[`docs/evidence/chipinventor/`](docs/evidence/chipinventor/)). Os arquivos dos
blocos são gerados do `rtl/` por `tools/build_chipinventor_blocks.py` e
`tools/build_chipinventor_single.py` (um módulo por bloco). Eles trazem o
firmware oficial embutido na IMEM e, como o firmware é marcado como
confidencial, ficam fora do git: `tools/fetch_official_firmware.py` o baixa de
um commit fixo e os scripts regeneram os blocos.

## Descrição / Contexto

**Competição de projeto de circuitos integrados — ChampionCHIP eXperience, Fase 2.**

Microcontrolador RISC-V de 32 bits com núcleo **multicycle**, projetado em
SystemVerilog e levado de ponta a ponta: arquitetura → RTL → verificação em
camadas → firmware → síntese → posicionamento e roteamento → verificação de
sign-off → **GDSII** no processo **SkyWater SKY130 (130 nm)**, com o OpenLane 2.

O guia da competição pede 47 instruções (RV32I + multiplicação Zmmul + CRC
customizado Xicrc), testbench por módulo, firmware executando, fluxo físico
completo, relatório e vídeo. Ele também deixa **lacunas de especificação**
(parâmetros do CRC, macro física das memórias, pinagem, polaridade do reset,
firmware oficial). A regra do projeto foi nunca preencher uma lacuna por
suposição: cada uma está isolada no código, marcada e documentada em
[`SPEC_GAPS.md`](docs/governance/SPEC_GAPS.md).

> **Sobre o nome:** `championchip-rv32-sky130` junta a competição, o núcleo
> (RISC-V de 32 bits) e o processo de fabricação (SkyWater 130 nm) — os três
> fatos que definem o projeto.

---

## 🧭 Origem do Projeto

O projeto nasceu do **guia oficial da Fase 2 da ChampionCHIP eXperience**. Antes
de escrever qualquer linha de RTL, o guia foi lido por inteiro e cruzado com a
especificação RISC-V, a documentação do OpenLane e o PDK SKY130. Dessa leitura
saíram quatro conclusões que definiram o projeto:

1. **O alvo são 47 instruções**: 40 do RV32I, 4 de multiplicação (Zmmul, com os
   mesmos encodings da extensão M) e 3 de CRC customizado (Xicrc);
2. **Multicycle, não pipeline**: o próprio guia propõe um núcleo que reaproveita
   hardware entre ciclos para economizar área. Pipeline, cache e forwarding
   ficaram de fora de propósito;
3. **A DMEM é síncrona**: o dado de um load só chega um clock depois. O ciclo
   clássico FETCH → DECODE → EXECUTE → WRITE-BACK não comporta isso, então a FSM
   ganhou o caminho `MEM_READ → MEM_WAIT → WB_MEM` desde o desenho, em vez de ser
   remendada depois na depuração;
4. **O guia tem lacunas perigosas**: define os encodings do CRC, mas não o
   polinômio, o valor inicial, a reflexão nem o XOR final; e fala em IMEM de até
   4 MB, que não pode ser sintetizada em flip-flops. A regra foi **não inventar**:
   o CRC ficou estrutural e parametrizado, e o top de simulação foi separado do
   top físico.

Essas conclusões viraram um **Plano Mestre de Engenharia** de 19 páginas:
arquitetura, datapath, FSM, divisão dos módulos, matriz das 47 instruções,
estratégia de verificação, fluxo físico (baseline → sweep → melhor rodada),
riscos e *Definition of Done*. A execução seguiu 11 fases (F0–F10), cada uma
fechada por um **gate de evidência** (teste verde, log ou métrica) antes de a
próxima começar. O desenvolvimento foi conduzido com agentes de IA (Claude
Code) sob essas regras: nenhuma fase avança sem prova, e nenhuma lacuna é
preenchida por suposição.

---

## 🎯 Objetivo

- Projetar um núcleo RISC-V multicycle **simples, modular e verificável**,
  priorizando área e risco baixos em vez de desempenho (sem pipeline, cache ou
  forwarding);
- Fechar **47/47 instruções** (RV32I 40 · Zmmul 4 · Xicrc 3) com evidência reproduzível;
- Identificar a variante do CRC do Xicrc **pelo vetor oficial**, sem suposição (CRC-16/CCITT-FALSE, `0x1E82`);
- Provar a cadeia completa de firmware: **GCC RISC-V → ELF → hex → execução no processador**, e
  rodar o **firmware oficial da Fase 2** até o laço de PASS (`x4 = 0`);
- Levar o núcleo ao **GDSII** com sign-off limpo (DRC, LVS, timing em todos os corners);
- Demonstrar que a **netlist pós-layout** se comporta igual ao modelo de referência;
- Medir a **força da própria verificação** (teste de mutação), não apenas contar testes verdes;
- Reproduzir o projeto na **plataforma ChipInventor** (um bloco por módulo) e validar lá o firmware oficial.

---

## 🔬 Linha de Pesquisa / Desenvolvimento

- Arquitetura de computadores (RISC-V, microarquitetura multicycle, FSM de controle);
- Projeto digital em SystemVerilog sintetizável;
- Verificação funcional: testes dirigidos, **teste diferencial randomizado contra
  modelo de referência independente**, **teste de mutação**;
- Fluxo RTL-to-GDSII open source (Yosys, OpenROAD, Magic, KLayout, Netgen);
- Análise estática de timing multi-corner (processo, temperatura, tensão);
- Simulação gate-level com modelos de células padrão;
- Infraestrutura reproduzível para EDA (Docker, CI, scripts portáveis).

---

## 🏗️ Arquitetura

### Sistema

```mermaid
flowchart TB
    top["Top-level<br/>clk_i · rst_i"] --> core["Núcleo RV32I · Zmmul · Xicrc<br/>multicycle, FSM de 16 estados"]
    core <-->|"addr · oe · we · bw · wdata / rdata"| dec["Address Decoder<br/>roteamento MMIO"]
    subgraph mem["Memórias"]
        imem["IMEM · ROM<br/>até 4 MB"]
        dmem["DMEM · SRAM síncrona<br/>8 kB"]
    end
    dec --> imem
    dec --> dmem
```

| Bloco | Faixa de endereços | Detalhe |
|---|---|---|
| Address Decoder | — | roteamento MMIO, bloqueio de escrita na IMEM |
| IMEM | `0x0040_0000` – `0x007F_FFFF` | ROM, leitura combinacional (até 4 MB) |
| DMEM | `0x1001_0000` – `0x1001_1FFF` | SRAM síncrona, byte-enable `bw[3:0]` (8 kB) |

### Microarquitetura (FSM)

```mermaid
flowchart LR
    fetch["FETCH"] --> decode["DECODE"]
    decode --> exalu["EX_ALU"] --> wbalu["WB_ALU"]
    decode --> exbr["EX_BRANCH"]
    decode --> exj["EX_JUMP"] --> wbalu
    decode --> madr["MEM_ADDR"]
    madr --> mrd["MEM_READ"] --> mwait["MEM_WAIT"] --> wbmem["WB_MEM"]
    madr --> mwr["MEM_WRITE"]
    decode --> exmul["EX_MUL"] --> wbmul["WB_MUL"]
    decode --> excrc["EX_CRC"] --> wbcrc["WB_CRC"]
    decode --> sys["SYSTEM<br/>FENCE · ECALL · EBREAK"]
    wbalu -.-> fetch
    exbr -.-> fetch
    wbmem -.-> fetch
    mwr -.-> fetch
    wbmul -.-> fetch
    wbcrc -.-> fetch
    sys -.-> fetch
```

As setas tracejadas indicam o retorno ao **FETCH** ao fim de cada instrução.

O estado **MEM_WAIT** existe porque o guia define a DMEM como síncrona (o dado
de um load só chega um ciclo depois). Uma instrução de ALU leva 4 ciclos, um
load 6 e um branch 3. A ALU é compartilhada entre operações, cálculo de
endereço, alvo de desvio e AUIPC.

### Módulos RTL

| Módulo | Função | Testbench |
|---|---|---|
| `regfile.sv` | 32 × 32 bits, x0 fixo em zero, 2 leituras e 1 escrita | `tb_regfile` |
| `alu.sv` | 11 operações (ADD … SRA, PASSB) | `tb_alu` |
| `imm_gen.sv` | imediatos I/S/B/U/J com sign-extend | `tb_imm_gen` |
| `branch_cmp.sv` | 6 condições de desvio (signed e unsigned) | `tb_branch_cmp` |
| `mult_unit.sv` | MUL / MULH / MULHSU / MULHU (produto de 64 bits) | `tb_mult_unit` |
| `crc_unit.sv` | CRCB / CRCH / CRCW — CRC-16/CCITT-FALSE (poly `0x1021`, MSB primeiro): 3 blocos (8/16/32 bits) e mux | `tb_crc_unit` |
| `lsu.sv` | load/store byte/half/word, sign/zero-extend, byte-write | `tb_lsu` |
| `control_unit.sv` | decode + FSM de 16 estados | `tb_isa_*` |
| `rv32_core.sv` | integração do datapath e registradores de estágio | `tb_isa_*`, `tb_random` |
| `address_decoder.sv` · `imem.sv` · `dmem.sv` | memórias e roteamento | `tb_address_decoder` |
| `soc_top.sv` · `chip_top.sv` | top funcional de simulação e top físico | firmware, gate-level |

Detalhes: [`docs/architecture/overview.md`](docs/architecture/overview.md) e a
figura do [datapath](docs/architecture/datapath.svg).

### ISA implementada

| Grupo | Instruções | Qtd. | Caminho na FSM | Ciclos |
|---|---|---|---|---|
| Aritméticas/lógicas (R e I) | ADD SUB SLL SLT SLTU XOR SRL SRA OR AND · ADDI SLTI SLTIU XORI ORI ANDI SLLI SRLI SRAI | 19 | EX_ALU → WB_ALU | 4 |
| Upper immediate | LUI · AUIPC | 2 | EX_ALU → WB_ALU | 4 |
| Desvios | BEQ BNE BLT BGE BLTU BGEU | 6 | EX_BRANCH | 3 |
| Saltos | JAL · JALR | 2 | EX_JUMP → WB_ALU | 4 |
| Loads | LB LH LW LBU LHU | 5 | MEM_ADDR → MEM_READ → MEM_WAIT → WB_MEM | 6 |
| Stores | SB SH SW | 3 | MEM_ADDR → MEM_WRITE | 4 |
| Sistema | FENCE · ECALL · EBREAK | 3 | SYSTEM | 3 |
| **Zmmul** | MUL MULH MULHSU MULHU | 4 | EX_MUL → WB_MUL | 4 |
| **Xicrc** | CRCB CRCH CRCW | 3 | EX_CRC → WB_CRC | 4 |

**Xicrc:** `rd = CRC(rs1 = dado, rs2[15:0] = estado)`, processando 1, 2 ou 4
bytes do mais significativo para o menos. A variante foi decidida pelo vetor
do firmware oficial, comparando as candidatas sobre a mesma entrada:

| Variante | Resultado | Bate com o oficial? |
|---|---|---|
| **CRC-16/CCITT-FALSE** (poly `0x1021`, init `FFFF`, sem reflexão, xorout 0) | **`0x1E82`** | ✅ |
| XMODEM · KERMIT · X-25 · GENIBUS | `2FBC` · `53F6` · `D085` · `E17D` | ❌ |
| AUG-CCITT · ARC · MODBUS · CRC-32 truncado | `CE85` · `D610` · `DD50` · `2D55` | ❌ |

Decisão registrada em [ADR-020](docs/governance/DECISIONS.md).

### Blocos na plataforma ChipInventor

Cada módulo do `rtl/` virou um bloco independente na plataforma, com o próprio
testbench. Os arquivos são gerados por `tools/build_chipinventor_single.py`
(fora do git, porque a IMEM traz o firmware oficial embutido).

<p align="center">
  <a href="docs/evidence/chipinventor/blocos/01_alu.png"><img src="docs/evidence/chipinventor/blocos/01_alu.png" width="24%" alt="Bloco alu"></a>
  <a href="docs/evidence/chipinventor/blocos/04_mult_unit.png"><img src="docs/evidence/chipinventor/blocos/04_mult_unit.png" width="24%" alt="Bloco mult_unit"></a>
  <a href="docs/evidence/chipinventor/blocos/05_crc_unit.png"><img src="docs/evidence/chipinventor/blocos/05_crc_unit.png" width="24%" alt="Bloco crc_unit"></a>
  <a href="docs/evidence/chipinventor/blocos/07_regfile.png"><img src="docs/evidence/chipinventor/blocos/07_regfile.png" width="24%" alt="Bloco regfile"></a>
  <a href="docs/evidence/chipinventor/blocos/11_control_unit.png"><img src="docs/evidence/chipinventor/blocos/11_control_unit.png" width="24%" alt="Bloco control_unit"></a>
  <a href="docs/evidence/chipinventor/blocos/12_rv32_core.png"><img src="docs/evidence/chipinventor/blocos/12_rv32_core.png" width="24%" alt="Bloco rv32_core"></a>
  <a href="docs/evidence/chipinventor/blocos/13_soc_top.png"><img src="docs/evidence/chipinventor/blocos/13_soc_top.png" width="24%" alt="Bloco soc_top"></a>
  <a href="docs/evidence/chipinventor/blocos/14_top_fpga.png"><img src="docs/evidence/chipinventor/blocos/14_top_fpga.png" width="24%" alt="Bloco top_fpga"></a>
  <br><sub>8 dos 14 blocos: alu, mult_unit, crc_unit, regfile, control_unit, rv32_core, soc_top e top_fpga. Os outros (imm_gen, branch_cmp, lsu, imem, dmem, address_decoder) estão em <a href="docs/evidence/chipinventor/blocos/"><code>blocos/</code></a>.</sub>
</p>

---

## ⚙️ Funcionamento

**Execução de uma instrução**

1. **FETCH** — o PC endereça a IMEM e a instrução é capturada no IR;
2. **DECODE** — lê os registradores-fonte, gera o imediato e escolhe o caminho;
3. **EXECUTE** — ALU, comparador de desvio, multiplicador, CRC ou cálculo de endereço;
4. **MEMÓRIA** (loads/stores) — acesso à DMEM, com espera de um ciclo nos loads;
5. **WRITE-BACK** — o resultado é gravado em `rd`; o PC é atualizado uma única vez por instrução.

**Do RTL ao silício**

```mermaid
flowchart TB
    rtl["RTL (SystemVerilog)"] -->|"lint · regressão · mutação"| syn["Síntese (Yosys)"]
    subgraph pnr["Implementação física"]
        syn --> fp["Floorplan"] --> pl["Posicionamento"] --> cts["Árvore de clock"]
        cts --> rt["Roteamento global e detalhado"] --> fix["Reparo de slew/cap/antena"]
    end
    subgraph signoff["Sign-off"]
        sta["STA em 9 corners"]
        drc["DRC (KLayout + Magic)"]
        lvs["LVS (Netgen)"]
    end
    fix --> sta
    fix --> drc
    fix --> lvs
    sta --> gds["GDSII + netlist gate-level"]
    drc --> gds
    lvs --> gds
    gds --> gls["Simulação gate-level<br/>funcional e com SDF por corner"]
```

| Etapa | Ferramenta |
|---|---|
| Lint · regressão · mutação | Verilator · Icarus · mutação de RTL |
| Síntese | Yosys |
| Floorplan, posicionamento, CTS, roteamento | OpenROAD (OpenLane 2) |
| STA · DRC · LVS | 9 corners · KLayout + Magic · Netgen |

---

## 🧠 Verificação / Modelagem

A verificação foi construída em camadas, cada uma cobrindo um tipo diferente de risco:

| Camada | O que prova | Resultado |
|---|---|---|
| Testes unitários | cada bloco isolado | 8/8 |
| Testes por instrução | as 47 instruções no SoC, com scoreboard no banco de registradores | 4/4 suítes |
| Firmware real | `riscv64-unknown-elf-gcc -march=rv32im` → grava `0x600DC0DE` e executa EBREAK | PASS |
| **Firmware oficial da Fase 2** | 250 instruções, CRC incluso, confere a DMEM e escreve `x4 = 0` | PASS em `0x004003EC` (967 ciclos) · com o CRC antigo cai em `_error` |
| **ChipInventor** | o mesmo firmware na Advanced Simulation da plataforma (iverilog) | PASS, `x4 = 0` |
| **Diferencial randomizado** | programas aleatórios no RTL e num **modelo de referência** em Python | 20 × 200 instruções idênticos |
| **Teste de mutação** | 13 bugs realistas injetados no RTL, um por vez | **13/13 detectados** |
| **Gate-level** | a netlist pós-layout roda firmware autoral, firmware oficial + 10 programas aleatórios | equivalente ao modelo |
| **Gate-level com SDF** | a netlist final com os atrasos reais do layout, nos corners lento, rápido e típico, a 30 ns | 3/3 corners PASS (incluindo o firmware oficial) · controle negativo falha como esperado |

- **Modelo de referência independente** ([`tools/iss/rv32_iss.py`](tools/iss/rv32_iss.py)):
  simulador de instruções RV32I + Zmmul escrito **a partir da especificação RISC-V,
  sem consultar o RTL**. Um oráculo derivado do próprio RTL repetiria os mesmos erros.
- **Comparação pela memória**: cada programa aleatório termina gravando x1..x30 na
  DMEM ("assinatura"). Como a comparação não depende da hierarquia interna do núcleo,
  o **mesmo teste roda no RTL e na netlist gate-level**.
- **Programas sempre terminam**: saltos para frente caem no início de um bloco e laços
  têm contador regressivo — nenhum programa aleatório entra em loop infinito.

---

## 🧪 Desenvolvimento Experimental

```mermaid
flowchart TB
    e1["Especificação"] --> e2["RTL (14 módulos)<br/>+ testes unitários"]
    e2 --> e3["Integração FSM + datapath<br/>+ testes por instrução"]
    e3 --> e4["Firmware real<br/>(GCC RISC-V)"]
    e4 --> e5["Fluxo físico<br/>OpenLane 2 · SKY130 · 40 ns"]
    e5 --> e6["Verificação avançada"]
    e6 --> e7["Otimização física (30 ns)"]
    e7 --> e8["Firmware oficial · Xicrc CCITT-FALSE<br/>rodada fase2"]
    e8 --> e9["Plataforma ChipInventor<br/>14 blocos · Advanced Simulation"]
```

| Etapa | Detalhe |
|---|---|
| Especificação | guia oficial + Plano Mestre, 5 lacunas documentadas |
| Fluxo físico | baseline de 40 ns |
| Verificação avançada | modelo de referência · randomizado · mutação · gate-level |
| Otimização física | 30 ns · correção de slew/cap · SDC de sign-off completo |
| Fase 2 | CRC fechado pelo vetor oficial, operandos do multiplicador registrados, GDSII refeito |
| ChipInventor | um bloco por módulo, testbench autocontido, firmware oficial PASS |

**Achados reais durante o desenvolvimento (não plantados):**

1. **PC atualizado duas vezes em JAL/JALR** — risco R-07 previsto no Plano Mestre e
   que de fato aconteceu: os estados EXEC_JUMP e WB_ALU gravavam o PC, e o
   processador pulava uma instrução. Pego pelo teste dirigido de desvios.
2. **Endereço de retorno calculado do PC já saltado** — corrigido com o registrador
   `link_reg`, que captura PC+4 na mesma borda do salto
   ([ADR-003](docs/governance/DECISIONS.md)).
3. **O teste de mutação encontrou falhas no gerador de testes** — a primeira
   medição deu 12/13. O mutante sobrevivente mostrou que o bit 11 do imediato de
   branch nunca era exercitado (só havia saltos curtos para frente); depois, que
   os loads quase sempre liam zero, então o sign-extend de LB/LH passava sem
   teste. Com laços (branch para trás) e memória pré-preenchida: **13/13**
   ([ADR-014](docs/governance/DECISIONS.md)).
4. **Violações de slew/capacitância no corner lento** — duas hipóteses testadas
   não mudaram nada: ligar o reparo pós-roteamento e estender o reparo
   (`RSZ_CORNERS`) aos 9 corners (o log mostra 729 violações corrigidas, mas a
   análise final continuava com ~7.600). A causa real estava em outro passo: a
   **inserção heurística de diodos de antena**, ligada na configuração inicial,
   roda depois do reparo e colocava **16.570 diodos (~35 % das células)**; a
   capacitância somada degradava o slew no corner `ss` (100 °C, 1,60 V).
   Desligada, com reparo de antena direcionado no lugar: slew −59 %, células
   −34 % e área −15 % ([ADR-016](docs/governance/DECISIONS.md)).
5. **O SDC estava incompleto** — mesmo sem os diodos, 3.139 pinos passavam do
   limite de slew da biblioteca. O `base.sdc` do projeto só criava o clock e os
   atrasos de I/O: sem `set_max_transition` o reparo mirava o limite frouxo da
   biblioteca (1,5 ns) com parasitas estimados, e sem `set_propagated_clock` a
   análise pós-CTS usava clock ideal. Com o SDC de sign-off completo (o padrão
   do OpenLane: meta de 0,75 ns, fanout 10, derating de 5 %, incerteza de
   0,25 ns), mais margem de reparo e diodos só em redes acima de 400 µm:
   **nenhum pino acima do limite da biblioteca** e timing fechado nos 9 corners
   com restrições realistas. Foram 4 variantes, uma descartada por violar setup
   ([ADR-017](docs/governance/DECISIONS.md)). O que sobrou (cap, fanout e 24
   violações de antena) vem da ordem do fluxo e está em
   [KNOWN_ISSUES](docs/governance/KNOWN_ISSUES.md).
6. **A simulação com SDF enganou na primeira vez** — o primeiro resultado com
   atrasos reais passou, mas terminou em 10.530 *segundos* de tempo simulado: o
   `timescale` de 1 ns entrava depois do testbench, e o clock de "30" virou
   30 s — os atrasos do SDF sumiam na escala. Corrigida a ordem, o firmware
   termina em 10,53 µs (351 ciclos). Desde então o teste tem um **controle
   negativo**: o mesmo firmware com clock de 10 ns tem de falhar, e falha
   ([ADR-018](docs/governance/DECISIONS.md)).
7. **O limite é da microarquitetura, não do fluxo** — a varredura mostrou que
   28 ns (35,7 MHz) viola setup em 13 caminhos e que compactar o núcleo (45 %
   de utilização) também viola. O caminho crítico termina no registrador do
   multiplicador: leitura de operando + multiplicação 32×32 no mesmo ciclo.
   Passar de 33,3 MHz exige mudar o RTL ([ADR-019](docs/governance/DECISIONS.md)).
   Na v1.2 os operandos passaram a ser registrados no fim do DECODE (FSM e CPI
   iguais): a folga a 30 ns subiu de +0,09 ns para +3,18 ns (Fmax estimada
   37,3 MHz) na rodada `fase2`.
8. **Ambiente** — o Docker não monta pastas sincronizadas (Google Drive), o OpenLane
   não roda no Python do Windows (`signal.SIGKILL`) e o modo `--dockerized`
   exige que os caminhos valham para o daemon em containers aninhados. Cada
   solução está registrada como ADR (007, 009–012).
9. **A Advanced Simulation do ChipInventor não enxerga os outros blocos** — o
   iverilog da plataforma compila só o bloco aberto, então um testbench que
   instancia `rv32_core` ou `soc_top` falha por módulo inexistente. A saída foi
   um **testbench autocontido**: o gerador copia para dentro do testbench todos
   os módulos de que ele depende, renomeados com prefixo `tb_` para não colidir
   com o bloco. Assim o firmware oficial rodou na plataforma. No canvas, os
   caminhos de retorno de dados (memórias → núcleo) não se ligaram entre blocos;
   o sistema completo com retorno fica no bloco `soc_top`.

---

## 🛠️ Tecnologias

**Linguagens:** SystemVerilog · Python · Bash · Assembly RISC-V

**Simulação e verificação:** Icarus Verilog 12 · Verilator 5 · Questa · modelo de referência próprio (ISS) · GTKWave

**Plataforma:** ChipInventor (blocos, canvas e Advanced Simulation)

**Síntese e implementação física:** OpenLane 2.3 · Yosys · OpenROAD · Magic · KLayout · Netgen

**PDK:** SkyWater SKY130 (`sky130A`) · biblioteca `sky130_fd_sc_hd`

**Firmware:** GCC RISC-V (`riscv64-unknown-elf`, `-march=rv32im -mabi=ilp32`)

**Infraestrutura:** Docker · GitHub Actions (CI) · Make

**Análise e visualização:** Jupyter · pandas · matplotlib · gdstk (vistas 3D do GDSII) · yowasp-yosys · dashboard HTML próprio

---

## 📊 Resultados

**Verificação**

- **47/47 instruções** em RTL: RV32I 40/40 · Zmmul 4/4 · Xicrc 3/3 (vetor oficial `0x1E82`; até a v1.1 eram 44/47);
- **Firmware oficial da Fase 2** em RTL: laço de PASS, `x4 = 0`, 250 instruções, 967 ciclos; com o CRC antigo ele cai em `_error` (controle negativo). Na netlist `fase2`, funcional e com SDF nos 3 corners, termina no mesmo laço de PASS (`0x004003EC`) após os mesmos 967 ciclos;
- **15/15 suítes** de regressão (8 unitárias, 4 de ISA, firmware autoral, firmware oficial, diferencial randomizado) — PASS no container (Icarus/Verilator) e em Questa (`scripts/core/regression_questa.sh`); lint com 0 erros;
- **20 programas aleatórios × 200 instruções** idênticos ao modelo de referência, cobrindo 43 instruções distintas (agora com CRCB/CRCH/CRCW);
- **Mutation score 13/13** — todos os bugs injetados foram detectados;
- **Gate-level**: firmware + 10 programas aleatórios equivalentes ao modelo nas netlists de todas as rodadas; na `fase2`, também o firmware oficial;
- **Gate-level com atrasos reais (SDF)**: na `fase2`, firmware autoral, firmware oficial e 10 programas aleatórios PASS nos corners `max_ss` (lento), `min_ff` (rápido) e `nom_tt`, a 30 ns; o controle negativo a 10 ns falha, provando que os atrasos estão aplicados;
- **2 bugs reais** encontrados e corrigidos no RTL; **2 lacunas** encontradas e corrigidas na própria verificação.

**Implementação física (OpenLane 2 · sky130_fd_sc_hd · 9 corners)**

| Rodada | SDC | Clock | Folga de setup (pior corner) | Fmax estimada | DRC · LVS | Antena | Slew acima do limite | Cap | Células (diodos) | Área std-cell | Potência |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | base | 40 ns · 25 MHz | 11,57 ns | 35,2 MHz | 0 · 0 | 2 | 7.486 (1,5 ns) | 143 | 46.827 (16.568) | 259.760 µm² | 31,9 mW |
| opt30 | base | 30 ns · 33,3 MHz | 1,14 ns | 34,7 MHz | 0 · 0 | 2 | 7.620 (1,5 ns) | 140 | 46.826 (16.570) | 259.752 µm² | 42,6 mW |
| sem_diodos | base | 30 ns · 33,3 MHz | 2,64 ns | 36,6 MHz | 0 · 0 | 19 | 3.139 (1,5 ns) | 111 | 30.947 (691) | 220.016 µm² | 42,0 mW |
| final (v1.1) | sign-off | 30 ns · 33,3 MHz | 0,09 ns | 33,4 MHz | 0 · 0 | 24 | 0 (1,5 ns) · 263 (0,75 ns) | 74 | 36.784 (3.686) | 245.867 µm² | 44,5 mW |
| v12 (CRC antigo) | sign-off | 30 ns · 33,3 MHz | 3,76 ns | 38,1 MHz | 0 · 0 | 19 | 0 (1,5 ns) · 305 (0,75 ns) | 11 | 34.841 (1.797) | 233.614 µm² | 14,6 mW |
| **fase2** | **sign-off** | **30 ns · 33,3 MHz** | **3,18 ns** | **37,3 MHz** | **0 · 0** | 15 | **0** (1,5 ns) · 105 (0,75 ns) | 6 | 34.502 (1.497) | 231.112 µm² | 9,1 mW |

- **SDC "base"** = só clock e atrasos de I/O: clock ideal, sem derating nem incerteza, e o limite de slew da biblioteca (1,5 ns). Por isso a folga das três primeiras é otimista. **SDC "sign-off"** = restrições completas do OpenLane (`openlane/constraints/signoff.sdc`): clock propagado, derating de 5 %, incerteza de 0,25 ns, meta de slew de 0,75 ns;
- Die de 820 × 831 µm até a v1.1 e de 808 × 818 µm (0,661 mm²) na `fase2`; hold fechado em todos os corners;
- **v12** = primeira rodada com os operandos do multiplicador registrados, ainda com o Xicrc anterior ao firmware oficial; fica na tabela só como passo intermediário. A `fase2` é a rodada da entrega;
- **fase2** = RTL da Fase 2 (CRC oficial, ADR-020) com os operandos do multiplicador registrados no fim do DECODE: o caminho crítico deixou de somar leitura do banco e multiplicação no mesmo ciclo. Retomada do roteamento global com `GRT_ADJUSTMENT` 0,25 para eliminar uma violação de área mínima de Metal3 da primeira tentativa (ADR-022);
- **Fmax estimada** = 1000 / (período − folga no pior corner); é uma estimativa, não uma rodada fechada nessa frequência;
- O que resta na `fase2` fica nos corners lentos (`ss`, 100 °C, 1,60 V): 105 pinos acima da meta de 0,75 ns (pior 1,03 ns), 6 de capacitância (excesso máximo 0,045 pF) e 15 de antena (pior razão 3,06 em met3). Na v1.1 eram 263, 74 e 24. Ver KI-10 e KI-11.

**Síntese por módulo** (Yosys, células genéricas antes do mapeamento — [`yosys_stat.txt`](docs/evidence/synthesis/yosys_stat.txt))

| Módulo | Células | Fatia |
|---|---|---|
| `mult_unit` | 14.537 | 65,6 % |
| `regfile` | 4.584 | 20,7 % |
| `alu` | 1.307 | 5,9 % |
| `rv32_core` (registradores de estágio e muxes do datapath) | 963 | 4,3 % |
| `lsu` · `branch_cmp` · `control_unit` | 231 · 185 · 174 | 2,7 % |
| `crc_unit` (com `crc16_byte`) · `imm_gen` | 86 · 80 | 0,7 % |
| **Total** | **22.147** | |

O multiplicador combinacional 32×32 domina a área; o CRC inteiro custa 0,4 %. Depois do fluxo físico, a netlist `fase2` tem 25.535 células lógicas
SKY130 e 1.278 flip-flops (mais 8.967 tap cells e 1.497 diodos).

**Desempenho do firmware oficial** (RTL, contagem do testbench)

| Métrica | Valor |
|---|---|
| Instruções executadas | 250 |
| Ciclos até o laço de PASS | 967 |
| CPI médio | 3,87 |
| Tempo a 33,3 MHz | ≈ 29 µs |

O CPI fica abaixo de 4 porque os desvios levam 3 ciclos; os loads (6 ciclos)
puxam para cima.

**Varredura — onde está o limite** (mesma configuração da final, um parâmetro por vez)

| Rodada | Clock | Utilização | Folga de setup | Caminhos violando | Área do die | Timing |
|---|---|---|---|---|---|---|
| **final** | 30 ns · 33,3 MHz | 35 % | **+0,09 ns** | 0 | 0,682 mm² | ✅ fechado |
| sweep_28ns | 28 ns · 35,7 MHz | 35 % | −1,35 ns | 13 | 0,682 mm² | ❌ viola setup |
| sweep_u45 | 30 ns · 33,3 MHz | 45 % | −0,82 ns | 3 | 0,533 mm² | ❌ viola setup |

As duas direções falham só no corner lento: **30 ns com 35 % de utilização é o
ponto ótimo** desta microarquitetura ([ADR-019](docs/governance/DECISIONS.md)).

---

## 🖼️ Evidências

> Todas as imagens são clicáveis e abrem em tamanho real.

### 📊 Dashboard — todos os resultados em uma página

<p align="center">
  <a href="https://yuri-fernando.github.io/championchip-rv32-sky130/">
    <img src="docs/img/dashboard.png" width="100%" alt="Dashboard do projeto: fases, verificação, ISA, firmware e implementação física">
  </a>
  <br>
  <sub><b><a href="https://yuri-fernando.github.io/championchip-rv32-sky130/">▶ Abrir o dashboard interativo</a></b> (GitHub Pages, gerado a cada push)
  · <a href="docs/img/dashboard_completo.png">captura da página inteira</a></sub>
</p>

Fases F0–F10, suítes de regressão, teste de mutação, cobertura do teste
aleatório, matriz das 47 instruções, waveforms do firmware, folga de setup por
corner, layout e a comparação completa entre as rodadas físicas. Gerado por
`make dashboard` a partir de [`reports/summary.json`](reports/summary.json).

### 🔲 Layout final (GDSII)

<p align="center">
  <a href="docs/evidence/openlane/run_fase2/rv32_core_layout.png">
    <img src="docs/evidence/openlane/run_fase2/rv32_core_layout.png" width="100%" alt="Layout GDSII do rv32_core">
  </a>
  <br><sub>GDSII da rodada <code>fase2</code> do <code>rv32_core</code> renderizado com o KLayout (808 × 818 µm, ~34,5 mil células sky130). Métricas, <code>config.json</code> e imagem em <a href="docs/evidence/openlane/run_fase2/"><code>run_fase2/</code></a>; GDSII (61 MB), netlist gate-level e SDFs ficam fora do git e são regenerados por <code>make openlane-fase2</code>.</sub>
</p>

### 🧊 Layout em 3D

<p align="center">
  <a href="docs/evidence/openlane/run_fase2/rv32_core_layout_3d.png"><img src="docs/evidence/openlane/run_fase2/rv32_core_layout_3d.png" width="49%" alt="Vista 3D explodida das camadas do GDSII"></a>
  <a href="docs/evidence/openlane/run_fase2/rv32_core_layout_3d_zoom.png"><img src="docs/evidence/openlane/run_fase2/rv32_core_layout_3d_zoom.png" width="49%" alt="Região de 22 x 22 um do layout em 3D"></a>
  <br><sub>Esquerda: as camadas do chip inteiro empilhadas (difusão, poly, li1, met1–met5), dos 4,7 milhões de polígonos do GDSII. Direita: 22 × 22 µm no centro do die com os polígonos extrudados. Gerado por <code>tools/render_gds_3d.py</code>; as alturas são ilustrativas.</sub>
</p>

### 🧮 Síntese

<p align="center">
  <a href="docs/evidence/synthesis/sintese_resumo.png"><img src="docs/evidence/synthesis/sintese_resumo.png" width="100%" alt="Células por módulo na síntese e células SKY130 da netlist final"></a>
  <br><sub>Yosys: 22.147 células genéricas, o multiplicador responde por 14.537. Netlist final: 25.535 células lógicas SKY130 e 1.278 flip-flops. Gerado por <code>tools/synth_stats.py</code> (<a href="docs/evidence/synthesis/yosys_stat.txt">saída do Yosys</a>).</sub>
</p>

### 🧩 Plataforma ChipInventor

<p align="center">
  <a href="docs/evidence/chipinventor/firmware_oficial_advanced_simulation.png"><img src="docs/evidence/chipinventor/firmware_oficial_advanced_simulation.png" width="49%" alt="Advanced Simulation no ChipInventor: firmware oficial PASS com x4 = 0"></a>
  <a href="docs/evidence/chipinventor/diagrama_sistema.png"><img src="docs/evidence/chipinventor/diagrama_sistema.png" width="49%" alt="Sistema montado no canvas do ChipInventor"></a>
  <br><sub>Esquerda: firmware oficial na Advanced Simulation da plataforma, <code>PC final = 004003ec</code>, <code>x4 = 00000000</code>, PASS. Direita: núcleo, decodificador, IMEM e DMEM no canvas (caminhos de ida; o retorno de dados está no bloco <code>soc_top</code>). Os 14 blocos estão em <a href="docs/evidence/chipinventor/blocos/"><code>blocos/</code></a>.</sub>
</p>

### 🗺️ Datapath

<p align="center">
  <a href="docs/architecture/datapath.svg"><img src="docs/architecture/datapath.svg" width="100%" alt="Datapath do núcleo multicycle"></a>
</p>

### 〰️ Firmware executando

Cada instrução passa por FETCH → DECODE → EXECUTE → WRITE-BACK:

<a href="docs/evidence/waveforms/firmware_inicio.svg"><img src="docs/evidence/waveforms/firmware_inicio.svg" alt="Waveform: início do firmware"></a>

No fim, a assinatura `0x600DC0DE` é gravada na DMEM e o EBREAK levanta `halt_o`:

<a href="docs/evidence/waveforms/firmware_fim.svg"><img src="docs/evidence/waveforms/firmware_fim.svg" alt="Waveform: fim do firmware"></a>

**Firmware oficial da Fase 2** — começa em `0x00400000` logo depois do reset:

<a href="docs/evidence/waveforms/firmware_oficial_inicio.svg"><img src="docs/evidence/waveforms/firmware_oficial_inicio.svg" alt="Waveform: início do firmware oficial"></a>

No fim, confere os valores gravados na DMEM, escreve `x4 = 0` (`addi x4, x0, 0`) e entra no laço de PASS em `0x004003EC` (`j .`):

<a href="docs/evidence/waveforms/firmware_oficial_fim.svg"><img src="docs/evidence/waveforms/firmware_oficial_fim.svg" alt="Waveform: fim do firmware oficial"></a>

---

## 🚀 Aplicações

- Núcleo de referência para ensino de arquitetura de computadores e projeto digital;
- Base para microcontroladores embarcados em processos open source (SKY130, GF180);
- Plataforma para estudo de fluxos RTL-to-GDSII e de metodologia de verificação;
- Exemplo de verificação com oráculo independente e teste de mutação aplicados a hardware;
- Ponto de partida para fabricação via programas de shuttle (ChipInventor, Tiny Tapeout, chipIgnite).

---

## 🔭 Visão de Longo Prazo

```mermaid
flowchart TB
    v1["Núcleo multicycle verificado<br/>(Fase 2)"] --> v2["47/47 com os parâmetros<br/>oficiais do CRC"]
    v2 --> v3["Integração: macro de memória,<br/>pinagem e firmware oficiais"]
    v3 --> v4["Tapeout do SoC completo<br/>em SKY130"]
    v4 --> v5["Evolução do núcleo"]
```

**Evolução prevista:** pipeline de 5 estágios, interrupções/CSRs e periféricos (UART, GPIO, timer).

---

## 🗺️ Roadmap

**F0 — Freeze de especificação** ✅ Concluída
Inventário do guia oficial e 5 lacunas documentadas (SG-01 a SG-05).

**F1 — Skeleton e automação** ✅ Concluída
14 módulos RTL, imagem Docker com toda a toolchain, scripts portáveis, CI.

**F2 — Módulos unitários** ✅ Concluída
8 testbenches unitários, todos passando.

**F3 — FSM + core integrado** ✅ Concluída
FSM de 16 estados, datapath multicycle, SoC de simulação.

**F4 — Fechamento RV32I** ✅ Concluída
40/40 instruções com teste dirigido; dois bugs de PC corrigidos.

**F5 — Zmmul + Xicrc** ✅ Concluída em RTL
Zmmul 4/4. Xicrc 3/3 com a semântica do firmware oficial (SG-01, ADR-020).

**F6 — Firmware** ✅ Concluída
Firmware oficial e autoral PASS no RTL, na netlist `fase2` e na netlist com SDF nos 3 corners.

**F7 — OpenLane baseline** ✅ Concluída
40 ns (25 MHz), DRC 0, LVS 0, timing fechado em todos os corners.

**F8 — Otimização física** ✅ Concluída
30 ns (33,3 MHz) com timing fechado sob SDC de sign-off completo; duas causas das violações de slew encontradas (diodos em massa e SDC incompleto): nenhum pino acima do limite da biblioteca. A varredura de frequência e densidade confirma 30 ns / 35 % como ponto ótimo.

**F9 — Gate-level regression** ✅ Concluída
Netlists pós-layout equivalentes ao modelo de referência; a final também com atrasos reais (SDF) nos corners lento, rápido e típico.

**F10 — Relatório, vídeo e submissão** 🟡 Em andamento
14 blocos na plataforma ChipInventor e firmware oficial PASS na Advanced Simulation; relatório técnico entregue (15 páginas, ordem do guia); vistas 3D do GDSII e resumo da síntese; apresentação atualizada; vídeo em gravação.

---

## 🕓 Histórico e Mudanças

| Versão | Data | O que mudou |
|---|---|---|
| **v0.4** · `isa47` | 14/09/2026 | RTL completo (14 módulos), 44/47 instruções com teste dirigido; os dois bugs de PC em JAL/JALR encontrados e corrigidos |
| **v0.5** · `firmware-smoke` | 14/09/2026 | Firmware autoral compilado com GCC RISC-V executa no processador (9/9 blocos) |
| **v0.7** · `openlane-baseline` | 16/09/2026 | Primeiro GDSII: 40 ns (25 MHz), DRC 0, LVS 0, timing fechado |
| **v0.8** · `verificacao-avancada` | 25/09/2026 | Modelo de referência independente, teste diferencial randomizado, mutação 13/13, gate-level; rodada a 30 ns (33,3 MHz); dashboard e notebooks |
| **v0.9** · `final-fisico` | 25/09/2026 | Primeira causa do slew encontrada: 16.570 diodos inseridos depois do reparo; repositório limpo para publicação |
| **v1.0** · `signoff` | 26/09/2026 | Segunda causa: SDC incompleto. Com o SDC de sign-off, nenhum pino acima do limite de slew da biblioteca e timing fechado com derating |
| **v1.1** · `final` | 26/09/2026 | **Etapa final.** Gate-level com atrasos reais (SDF) em 3 corners + controle negativo; varredura de frequência e densidade (30 ns / 35 % é o ótimo); dashboard no GitHub Pages; origem e histórico no README |
| **v1.2** · `fase2` | 28/10/2026 | Firmware oficial publicado: Xicrc fechado como CRC-16/CCITT-FALSE (47/47), operandos do multiplicador registrados, GDSII refeito (DRC 0, LVS 0, +3,18 ns a 30 ns), firmware oficial PASS em RTL, netlist e SDF |
| **v1.3** · `chipinventor` | 16/12/2026 | 14 blocos na plataforma ChipInventor e firmware oficial PASS na Advanced Simulation; vistas 3D do GDSII, resumo da síntese, figura do datapath; relatório da Fase 2 entregue |

Detalhe completo por versão em [`CHANGELOG.md`](versioning/CHANGELOG.md) e, por
sessão de trabalho (o que foi tentado, o que falhou e por quê), em
[`HISTORICO.md`](versioning/HISTORICO.md).

---

## 🔮 Próximos Passos

**Concluídos na etapa final (v1.1)**

- ✅ Simulação gate-level com atrasos reais (SDF) nos corners extremos — PASS em `max_ss`, `min_ff` e `nom_tt`, com controle negativo ([ADR-018](docs/governance/DECISIONS.md));
- ✅ Varredura de `CLOCK_PERIOD` e `FP_CORE_UTIL` — 30 ns / 35 % é o ponto ótimo; 28 ns e 45 % violam setup ([ADR-019](docs/governance/DECISIONS.md)).

**Dependem de material da organização** (não podem ser feitos sem inventar especificação)

- Macro física de memória e pinagem → integrar no `chip_top` e fechar o SoC completo (SG-02, SG-03).

**Para a entrega da Fase 2**

- ✅ OpenLane, GLS e GLS com SDF refeitos com o CRC corrigido, com o firmware oficial na netlist (KI-13, ADR-022);
- ✅ 14 blocos na plataforma ChipInventor, firmware oficial PASS na Advanced Simulation;
- ✅ Relatório técnico (PDF) entregue à organização;
- Vídeo de 5 a 7 minutos.

**Próximos passos técnicos depois desta versão** (o que eu faria em uma v2)

- **Rodada a 27 ns (37 MHz)**: com os operandos do multiplicador registrados (v1.2), a folga a 30 ns é de +3,18 ns, o que estima 26,8 ns como período mínimo; depois disso, multiplicador em dois ciclos;
- **Reparo de projeto depois do reparo de antena** (fluxo customizado do OpenLane): resolveria o conflito entre antena e capacitância que sobra nos corners lentos ([KI-10, KI-11](docs/governance/KNOWN_ISSUES.md));
- **Timing checks na simulação** (setup/hold dinâmicos) com um simulador que os implemente — o Icarus 12 anota os atrasos, mas não verifica setup/hold; hoje isso fica com a STA;
- **Tapeout** do SoC completo por um programa de shuttle (ChipInventor, Tiny Tapeout, chipIgnite).

---

## ▶️ Como rodar localmente

Pré-requisito: **Docker**. A imagem de desenvolvimento traz Icarus Verilog,
Verilator, Yosys, GCC RISC-V e OpenLane 2.

```bash
git clone https://github.com/Yuri-Fernando/championchip-rv32-sky130.git
cd championchip-rv32-sky130

make build-image      # imagem Docker com toda a toolchain (uma vez)
make lint             # lint sintetizável (Verilator -Wall)
make test             # unit + ISA + firmware + 20 programas aleatórios vs modelo de referência
make mutation         # injeta 13 bugs e mede se a verificação detecta cada um
make firmware         # compila e simula o firmware (log + waveform)
make openlane-final   # RTL -> GDSII final (~50 min; baixa o PDK SKY130 na 1a vez)
make gls              # simulação gate-level da netlist pós-layout (modelo funcional)
make gls-sdf          # gate-level com atrasos reais (SDF) em 3 corners + controle negativo
make dashboard        # gera dashboard/index.html a partir dos resultados
```

Ferramentas auxiliares em Python (fora do container, com `gdstk`, `numpy`,
`matplotlib` e `yowasp-yosys` instalados):

```bash
python tools/fetch_official_firmware.py      # baixa o firmware oficial (commit fixo) para firmware/official/
python tools/render_gds_3d.py                # vistas 3D do GDSII da rodada fase2
python tools/synth_stats.py                  # síntese por módulo (Yosys) + gráfico; --sem-yosys reaproveita a saída
python tools/build_chipinventor_single.py    # um arquivo por bloco para a plataforma ChipInventor (fora do git)
```

| Ambiente | Como funciona |
|---|---|
| **Linux / macOS** | o projeto é montado direto no container |
| **Windows (Git Bash)** | os scripts espelham as fontes em `C:/tmp/championchip-build`, porque o Docker Desktop não monta pastas sincronizadas (Google Drive / OneDrive) |
| **Sem Docker / CI** | com as ferramentas instaladas, `CHAMPIONCHIP_NATIVE=1` roda tudo nativamente — é assim que o [GitHub Actions](.github/workflows/ci.yml) executa lint, regressão e mutação a cada push |

Sem `make`, chame os scripts diretamente: `bash scripts/run_regression.sh`,
`bash scripts/run_openlane.sh openlane/config/config_final.json final` etc.

**Notebooks** ([`notebooks/`](notebooks/)): `00_pipeline_completo` roda tudo e
mostra o resumo; `01_verificacao_rtl`, `02_firmware` e `03_fisico_openlane`
detalham cada etapa. Já estão executados, com as saídas reais salvas.

---

## 📁 Estrutura do repositório

```text
rtl/
  core/          regfile, alu, imm_gen, branch_cmp, mult_unit, crc_unit, lsu,
                 control_unit (decode + FSM), rv32_core (datapath), rv32_defs.vh
  memory/        address_decoder, imem, dmem
  top/           soc_top (simulação), chip_top / chip_top_min (físico)
tb/
  unit/          8 testbenches unitários
  isa/           4 testbenches dirigidos por instrução + encoder de instruções
  firmware/      testbench do firmware (VCD opcional)
  random/        testbench do teste diferencial (RTL e gate-level)
  common/        macros de checagem
firmware/
  smoke/         firmware de smoke-test (assembly, estilo riscv-tests)
  linker/        linker script com o mapa de memória do SoC
  official/      firmware oficial da Fase 2 (baixado por tools/fetch_official_firmware.py; fora do git)
openlane/
  config/        config.json (40 ns) · config_opt30.json (30 ns) · config_sem_diodos.json · config_final.json (30 ns · SDC de sign-off)
                 config_sweep_28ns.json · config_sweep_u45.json (varredura)
  constraints/   base.sdc (clock e I/O) · signoff.sdc (restrições completas de sign-off)
tools/
  iss/           modelo de referência (rv32_iss.py) e gerador de programas aleatórios
  mutation/      teste de mutação
  docker/        Dockerfile da imagem de desenvolvimento
  build_reports.py · build_dashboard.py · make_notebooks.py · vcd2svg.py · clean_log.py
  render_gds_3d.py · synth_stats.py   vistas 3D do GDSII e resumo da síntese
  build_chipinventor_*.py · build_fpga_project.py   blocos ChipInventor / FPGA (gerados fora do git)
  fetch_official_firmware.py   baixa o firmware oficial de um commit fixo
  sky130_timing_models.awk   ajuste dos modelos temporais da SKY130 para o Icarus (GLS com SDF)
scripts/
  _env.sh        detecção de ambiente (Windows / Linux / nativo)
  core/          etapas que rodam dentro do ambiente (regression, firmware, gls, gls_sdf, lint, mutation)
  run_*.sh       um script por etapa
fpga/            adaptação para FPGA (multiplicador 33×33, pinagem da placa)
notebooks/       00–03 + _common.py
reports/         summary.json · RESUMO.md · regressão · mutação · gate-level · sweep físico
docs/
  architecture/  visão da arquitetura (diagramas Mermaid) · datapath.svg
  governance/    DECISIONS (ADR-001–022) · SPEC_GAPS · KNOWN_ISSUES · STATUS · TEST_MATRIX
  evidence/      logs · waveforms · cobertura da ISA · métricas e layouts (2D e 3D) do OpenLane
                 synthesis/ (Yosys + células da netlist) · chipinventor/ (prints da plataforma)
  img/           imagens do README
versioning/      CHANGELOG · HISTORICO · REGISTRO_MESTRE
.github/workflows/  ci.yml (verificação a cada push) · pages.yml (dashboard no GitHub Pages)
```

Arquivos pesados do layout (GDSII e netlists, dezenas de MB) não são
versionados: são reproduzidos por `make openlane-final` e distribuídos no
pacote de entrega da competição.

---

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [Datapath](docs/architecture/datapath.svg) | núcleo multicycle e unidade de controle em uma figura |
| [Registro mestre](versioning/REGISTRO_MESTRE.md) | cada requisito do guia ligado à evidência que o comprova |
| [Decisões (ADRs)](docs/governance/DECISIONS.md) | 22 decisões de arquitetura e engenharia, incluindo os bugs corrigidos |
| [Lacunas do guia](docs/governance/SPEC_GAPS.md) | o que o guia não especifica e como cada ponto foi tratado |
| [Problemas conhecidos](docs/governance/KNOWN_ISSUES.md) | limitações registradas, abertas e resolvidas |
| [Matriz de testes](docs/governance/TEST_MATRIX.csv) | 47 instruções × testbench × status |
| [Changelog](versioning/CHANGELOG.md) · [Histórico](versioning/HISTORICO.md) | evolução por versão e por sessão |
| [Dashboard](https://yuri-fernando.github.io/championchip-rv32-sky130/) | todos os resultados em uma página interativa |
| [Arquitetura](docs/architecture/overview.md) | sistema e FSM em diagramas |

---

## ⚠️ Limitações

**Não verificado nesta revisão / fora do escopo**

- O SoC completo (núcleo + macro de memória + pinagem) não foi fechado fisicamente: o GDSII é do `rv32_core`, porque a macro e a pinagem não foram fornecidas (SG-02, SG-03);
- Nos corners lentos (`ss`, 100 °C, 1,60 V) restam 105 pinos acima da meta de slew de 0,75 ns, 6 de capacitância e 15 de antena — todos abaixo do limite da biblioteca, mas registrados em [KNOWN_ISSUES](docs/governance/KNOWN_ISSUES.md) (KI-10, KI-11);
- A simulação com SDF anota atrasos, mas o Icarus 12 não verifica setup/hold dinâmicos; essa parte fica com a STA;
- Potência e Fmax são estimativas do OpenROAD, não medições de silício;
- No canvas do ChipInventor os caminhos de retorno entre blocos não se ligaram; a validação do sistema na plataforma foi feita pelo bloco `soc_top` e pelo testbench autocontido;
- O firmware oficial é confidencial e não está no repositório: os testes que o usam precisam de `tools/fetch_official_firmware.py`.

**Lacunas do guia oficial**

| | Lacuna | Tratamento |
|---|---|---|
| SG-01 | Parâmetros do CRC (Xicrc) | ✅ fechada pelo firmware oficial (ADR-020) |
| SG-02 | Macro física das memórias (IMEM de até 4 MB) | modelos de simulação; o núcleo foi fechado fisicamente sozinho |
| SG-03 | Pinagem GPIO/serial | pinos reservados com tie-off seguro; marcada `BLOCKED-PINOUT` |
| SG-04 | Polaridade do reset | ativo-alto (padrão SKY130), a confirmar |
| SG-05 | Firmware oficial | ✅ publicado em 28/10/2026; PASS em RTL, na netlist e com SDF |

---

## Status

🟡 **Entrega técnica da Fase 2 concluída (v1.3)** — 47/47 instruções;
firmware oficial PASS em RTL, na plataforma ChipInventor, na netlist e com SDF
nos 3 corners; GDSII com DRC 0, LVS 0 e folga de +3,18 ns a 30 ns; relatório
entregue. Falta o vídeo. Memória física e pinagem continuam dependendo de
material da organização (SG-02, SG-03).

---

## Contexto / Observações

- Projeto desenvolvido para a **ChampionCHIP eXperience** como peça de
  portfólio; não é afiliado nem endossado pela organização da competição;
- O guia oficial da competição **não está incluído** neste repositório — consulte
  [championchipexperience.org](https://championchipexperience.org/);
- As métricas físicas vêm do OpenLane 2.3.10 com o PDK SKY130 obtido pelo `volare`;
  valores de potência são estimativas de ferramenta, não medições de silício.

---

## 🔗 Projetos Relacionados

| Projeto | Relação |
|---|---|
| [**TCC**](https://github.com/Yuri-Fernando/TCC) | sistema embarcado em ARM TM4C1294 — o outro lado do hardware (uso de um microcontrolador comercial) |
| [**Analisador-de-DHT**](https://github.com/Yuri-Fernando/Analisador-de-DHT) | smart meter em ESP32 com processamento de sinais embarcado |
| [**Iot_esp32cam**](https://github.com/Yuri-Fernando/Iot_esp32cam) | sistema IoT embarcado com webserver no ESP32-CAM |
| [**Engenharia_Eletrica**](https://github.com/Yuri-Fernando/Engenharia_Eletrica) | hub de projetos de sistemas embarcados, instrumentação e automação |

---

## 🤖 Autores

**Yuri Fernando Dubbern** (UFSCar) · **João Henrique Menezes Oliveira** (UFMG) — equipe na ChampionCHIP eXperience.

**Yuri Fernando Dubbern**

Engenharia Elétrica · Ciência da Computação · Inteligência Artificial ·
Sistemas Embarcados · Projeto de Hardware · Pesquisa e Desenvolvimento

[LinkedIn](https://www.linkedin.com/in/yuridubbern) · [GitHub](https://github.com/Yuri-Fernando) · [Lattes](http://lattes.cnpq.br/7151392692642166) · [Linktree](https://linktr.ee/yuri.f.dubbern)

---

## Licença

MIT — ver [LICENSE](LICENSE).
