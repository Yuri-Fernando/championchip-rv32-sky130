# STATUS.md

## Atualização de 16/12/2026: plataforma ChipInventor e relatório

- Os 14 módulos foram criados como blocos na plataforma ChipInventor (prints em
  `docs/evidence/chipinventor/blocos/`).
- Firmware oficial na Advanced Simulation da plataforma: **PASS**,
  `PC final = 004003ec`, `x4 = 00000000`. A Advanced Simulation não resolve os
  blocos criados em "adicionar bloco"; por isso o testbench leva o circuito
  junto (testbench autocontido, gerado por `tools/build_chipinventor_single.py`).
- Sistema montado no canvas (núcleo, decodificador, IMEM, DMEM) com os caminhos
  de ida; os de retorno de dados não conectaram no editor de diagramas. A ligação
  completa está no bloco `soc_top`, validada pela simulação do firmware.
- Vistas 3D do GDSII (`tools/render_gds_3d.py`), resumo da síntese
  (`tools/synth_stats.py`) e figura do datapath (`docs/architecture/datapath.svg`).
- Relatório técnico (15 páginas, tópicos 1 a 6) entregue; não é versionado.
- Os arquivos gerados em `chipinventor/` ficam fora do git: trazem o firmware
  oficial (confidencial) embutido na IMEM.

**Pendência:** vídeo de 5 a 7 minutos.

## Atualização de 28/10/2026: firmware oficial da Fase 2

- Firmware oficial publicado e integrado (SG-05 fechado): executa até o laço de
  PASS em RTL, `x4 = 0`, 250 instruções, 967 ciclos (`tb_firmware_official`).
- Xicrc fechado com a semântica do firmware (SG-01, ADR-020): **47/47 em RTL**.
- Regressão em Questa (`scripts/core/regression_questa.sh`): 8 unitários, 4 de
  ISA, firmware autoral, firmware oficial e 20/20 programas aleatórios com CRC.
- ChipInventor: 14 blocos (circuito + testbench) com o firmware oficial,
  gerados em `chipinventor/blocks/` (fora do git), incluindo o sistema completo
  com LEDs para FPGA.

- Rodada física `fase2` com o RTL corrigido (ADR-022, KI-13 fechado): DRC 0,
  LVS 0, XOR 0, setup +3,18 ns no `max_ss` (Fmax estimada 37,3 MHz), hold
  +0,12 ns, die 808 × 818 µm, 34.502 células, utilização 36,5 %, 9,1 mW.
  GDS, netlist, SDFs dos 3 corners e imagem do layout em
  `docs/evidence/openlane/run_fase2/`.
- Gate-level na netlist `fase2`: firmware autoral, firmware oficial (967 ciclos,
  igual ao RTL) e 10/10 programas aleatórios PASS. Com SDF (`max_ss`, `min_ff`,
  `nom_tt`): os mesmos três PASS em cada corner; controle negativo a 10 ns
  falha como esperado.
- Regressão no container (Icarus/Verilator): 8 unitários, 4 de ISA, firmware
  autoral, firmware oficial e 20/20 aleatórios PASS; lint com 0 erros e 16
  avisos (3 novos e esperados no CRC simplificado).

### Pendências reais para entregar a Fase 2

1. Confirmar os 14 blocos na plataforma ChipInventor.
2. Relatório PDF (tópicos 1 a 6, até 20 páginas) e vídeo de 5 a 7 minutos.
3. SG-02/SG-03/SG-04 continuam como estavam; KI-10/KI-11 com residual menor
   (105 pinos de slew acima da meta, 6 de cap, 15 de antena).

---

## Estado anterior

Estado ao final da sessão de 26/09/2026 (item 16 do protocolo de execução do
Plano Mestre). Visão completa: [`versioning/REGISTRO_MESTRE.md`](../../versioning/REGISTRO_MESTRE.md).

## Feito

- F0–F4: especificação congelada com 5 lacunas documentadas; 14 módulos RTL;
  RV32I 40/40 com teste dirigido; dois bugs reais de PC corrigidos.
- F5: Zmmul 4/4; Xicrc estrutural e bloqueada (SG-01).
- F6: firmware autoral PASS no RTL e na netlist gate-level; oficial indisponível (SG-05).
- F7: baseline 40 ns — DRC 0, LVS 0, timing fechado.
- F8: 30 ns (33,3 MHz) — DRC 0, LVS 0, timing fechado nos 9 corners com SDC de
  sign-off completo; nenhum pino acima do limite de slew da biblioteca
  (diodos em massa removidos, ADR-016; SDC completo, ADR-017).
- F9: gate-level — firmware + 10 programas aleatórios nas quatro netlists; a final
  também com atrasos reais (SDF) em `max_ss`, `min_ff` e `nom_tt`, com controle negativo.
- Varredura: 28 ns e 45 % de utilização violam setup; 30 ns / 35 % é o ponto ótimo (ADR-019).
- Verificação avançada: modelo de referência independente, 20 programas
  aleatórios idênticos, mutation score 13/13.
- Infraestrutura: scripts portáveis, CI, relatórios, dashboard, notebooks,
  apresentação e roteiro do vídeo.

## Testes (evidência real)

14/14 suítes de regressão · 13/13 mutantes · gate-level PASS (baseline, opt30, sem_diodos e final) · gate-level com SDF PASS em 3 corners.
Logs em `docs/evidence/logs/`, resumos em `reports/`.

## Pendências / blockers

1. **SG-01** — parâmetros do CRC (Xicrc): bloqueia 47/47.
2. **SG-02** — macro física das memórias: bloqueia o top físico completo.
3. **SG-03 / SG-04** — pinagem e polaridade do reset: a confirmar.
4. **SG-05** — firmware oficial: bloqueia o requisito R7 na forma oficial.
5. **KI-10 / KI-11** — na rodada final: 263 pinos acima da meta de slew de 0,75 ns, 74 de cap e 24 de antena (não afetam timing nem DRC/LVS).
6. **Vídeo** — apresentação e roteiro prontos (material local, fora do repositório); falta gravar.

## Próximo comando exato

```bash
# reproduzir tudo que roda em minutos:
make lint test mutation gls dashboard
# quando chegar material oficial: atualizar crc_unit.sv (SG-01) e rodar
make test mutation openlane-final gls dashboard
```
