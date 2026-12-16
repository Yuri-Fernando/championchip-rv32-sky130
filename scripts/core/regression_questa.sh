#!/usr/bin/env bash
# =============================================================================
# core/regression_questa.sh - Mesma regressao de core/regression.sh usando
# Questa (vlog/vsim) no lugar do Icarus, para hosts sem o container.
# cwd = raiz do projeto (ou uma copia dela). Requer licenca Questa no ambiente
# (SALT_LICENSE_SERVER) e firmware/official/firmware.hex
# (tools/fetch_official_firmware.py).
#
#   1. 8 testbenches unitarios                    (tb/unit)
#   2. 4 testbenches dirigidos por instrucao      (tb/isa)
#   3. firmware de smoke-test autoral             (firmware/build/smoke_test.hex)
#   4. firmware OFICIAL da Fase 2                 (firmware/official/firmware.hex)
#   5. diferencial randomizado vs ISS, com Xicrc  (tools/iss)
# =============================================================================
set -uo pipefail
N_SEEDS="${N_SEEDS:-20}"
N_INSTR="${N_INSTR:-200}"
PY="${PY:-python3}"
B=build/questa
mkdir -p "$B" docs/evidence/waveforms
FAIL=0
INC="+incdir+rtl/core+rtl/memory+rtl/top+tb/common+tb/isa"

check() {  # check <suite> <teste> <log>
  if grep -q "=== .*: PASS" "$3"; then echo "PASS  $1/$2"
  else echo "FAIL  $1/$2"; tail -20 "$3"; FAIL=1; fi
}
run() {  # run <top> <log> [plusargs...]
  local top="$1" log="$2"; shift 2
  # 7061: a Questa recusa `mem` zerada em initial e escrita em always_ff
  # (dmem.sv); Icarus/Verilator/Yosys aceitam. Regra suprimivel, nao e bug.
  vsim -c -suppress 7061 -lib "$B/work" "$top" "$@" -do "run -all; quit -f" > "$log" 2>&1
}

vlib "$B/work" > /dev/null 2>&1
vlog -quiet -sv -work "$B/work" $INC rtl/core/*.sv rtl/memory/*.sv rtl/top/*.sv \
  tb/unit/*.sv tb/isa/tb_isa_*.sv tb/firmware/*.sv tb/random/*.sv > "$B/compile.log" 2>&1 \
  || { cat "$B/compile.log"; exit 1; }

echo "==== 1. TESTES UNITARIOS ===="
for tb in tb_alu tb_regfile tb_imm_gen tb_branch_cmp tb_mult_unit tb_lsu tb_address_decoder tb_crc_unit; do
  run "$tb" "$B/$tb.log"; check unit "$tb" "$B/$tb.log"
done

echo "==== 2. TESTES DE ISA ===="
for tb in tb_isa_alu tb_isa_mem_upper_sys tb_isa_branch_jump tb_isa_zmmul; do
  run "$tb" "$B/$tb.log"; check isa "$tb" "$B/$tb.log"
done

echo "==== 3. FIRMWARE AUTORAL (smoke) ===="
run tb_firmware_smoke "$B/firmware_smoke.log"; check firmware smoke_test "$B/firmware_smoke.log"

echo "==== 4. FIRMWARE OFICIAL DA FASE 2 ===="
run tb_firmware_official "$B/firmware_official.log" +vcd -voptargs=+acc
check firmware official "$B/firmware_official.log"

echo "==== 5. DIFERENCIAL RANDOMIZADO ($N_SEEDS x $N_INSTR instr., com Xicrc) ===="
$PY tools/iss/gen_random_program.py --seeds $(seq 1 "$N_SEEDS") --n "$N_INSTR" \
  --outdir "$B/random" > "$B/gen.log" || { cat "$B/gen.log"; exit 1; }
tail -1 "$B/gen.log"
PASSED=0
for s in $(seq 1 "$N_SEEDS"); do
  run tb_random "$B/random_$s.log" "+PROG=$B/random/prog_$s.hex" "+EXP=$B/random/expected_$s.hex"
  if grep -q ": PASS" "$B/random_$s.log"; then PASSED=$((PASSED + 1)); else FAIL=1; tail -10 "$B/random_$s.log"; fi
done
echo "random: $PASSED/$N_SEEDS programas identicos ao modelo de referencia"

echo "==== RESULTADO: $([ $FAIL = 0 ] && echo 'TUDO PASSOU' || echo 'HA FALHAS') ===="
exit $FAIL
