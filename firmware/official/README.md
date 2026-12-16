# firmware/official — firmware oficial de validação da Fase 2

Fonte: [`CCX_Brasil_Edition_Firmware_Stage_2`](https://github.com/championchip-experience-community/CCX_Brasil_Edition_Firmware_Stage_2),
commit `edc7d59` (26/10/2026). O `firmware.s` é marcado como
*confidencial* pelo dono, então **nada desta pasta além deste README é
versionado** (ver `.gitignore`). Para obter os arquivos:

```bash
py -3.10 tools/fetch_official_firmware.py
```

O script baixa `firmware.s`, `firmware.txt` e o README oficial
(`README_oficial.md`) do commit fixo, confere que a imagem é contínua a partir
de `0x00400000` e que há `j .` nos endereços de término, e grava
`firmware.hex` (uma palavra por linha) e `SOURCE.json` (hashes e commit).

## O que o firmware faz

259 palavras: `.text` de `0x00400000` a `0x004003F4` e `.rodata` em
`0x004003F8` (dentro da IMEM; o firmware lê essas constantes com `lw`).
`.bss` em `0x10010000` (DMEM). Testa ALU, shifts, comparações, loads/stores
de 8/16/32 bits, desvios, JAL/JALR, x0, Zmmul, Xicrc (vetor `0x1E82`), CRC de
dados lidos da IMEM, aritmética integrada e cópia de memória.

**Término:** grava o resultado em `x4` e fica em `j .`:

| Resultado | `x4` | PC do laço |
|---|---|---|
| PASS | `0x00000000` | `0x004003EC` |
| FAIL | `0xFFFFFFFF` | `0x004003F4` |

## Onde é usado

- `tb/firmware/tb_firmware_official.sv` — regressão (`scripts/core/regression.sh`
  e `scripts/core/regression_questa.sh`): exige o laço de PASS e `x4 = 0`.
- `tools/iss/rv32_iss.py` — o modelo de referência executa o mesmo firmware
  até `0x004003EC` com `x4 = 0` em 250 instruções.
- `tools/build_chipinventor_blocks.py` — embute o firmware nos blocos
  `08_imem`, `13_soc_top` e `14_top_fpga` da ChipInventor.
