# Adaptação FPGA do ChampionCHIP

O RTL original continua em `rtl/`. O pacote para a estrutura da
ChipInventor é gerado em `chipinventor/fpga_project/` (fora do git: traz o firmware oficial, que é confidencial).

```powershell
py -3.10 tools/build_fpga_project.py
py -3.10 tools/validate_fpga_project.py --tool-bin CAMINHO_DAS_FERRAMENTAS --gowin
```

O exportador converte o subconjunto SystemVerilog utilizado para Verilog-2005,
incorpora o firmware original e fornece um top com clock, reset ativo alto e
quatro LEDs. A entrada principal `design/hdl.v` é um arquivo completo, sem includes nem
dependência de arquivos de firmware; o teste automatico fica embutido sob
`ifndef SYNTHESIS`. As fontes locais separadas servem apenas a manutencao.

A implementação de multiplicação específica para FPGA está em
[`rtl/mult_unit.v`](rtl/mult_unit.v). Um produto signed de 33×33 bits serve às
quatro instruções Zmmul. Cada operando de 32 bits recebe um bit extra:

- MULHU: ambos recebem zero, representando os operandos unsigned;
- MULHSU: A recebe seu bit de sinal; B recebe zero;
- MULH: ambos recebem seus bits de sinal;
- MUL: ambos recebem zero, pois os bits baixos são iguais nas interpretações
  signed/unsigned. As outras três instruções retornam os bits 63:32.

O bloco mantém a interface e a latência combinacional do original. Sua
verificação compara casos extremos e 40.000 combinações aleatórias de
operandos/operação com o módulo original, além dos testes de ISA e do ISS.

O banco de registradores está em [`rtl/regfile.v`](rtl/regfile.v). A RAM de
dados não tem reset; 32 bits de validade fazem as leituras retornarem zero
após o reset e até a próxima escrita de cada registrador. Isso preserva o
reset síncrono, x0 fixo em zero e a leitura assíncrona do contrato original,
permitindo inferência de RAM distribuída. Os dados internos brutos podem
persistir durante reset; o contrato verificado são as portas de leitura.

A síntese de família Gowin GW1N é uma estimativa tecnológica. Não identifica
o dispositivo usado na conta ChipInventor. Bitstream, pinagem e fechamento de
timing dependem de `config.json`, `fpga_exec.sh`, CST e modelo/clock da placa.
