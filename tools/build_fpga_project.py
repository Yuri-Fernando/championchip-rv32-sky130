"""Package the existing CPU for FPGA with a small board-facing interface.

The platform's device configuration, pinout and programming command remain
external inputs. This script never invents physical pin assignments.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "chipinventor/fpga_project"

ENTRY = '''// CHAMPIONCHIP_FPGA_V3 - synthesizable FPGA entry, module top
// Complete circuit: no external source files are needed.
`ifndef CHAMPIONCHIP_FPGA_ENTRY_V
`define CHAMPIONCHIP_FPGA_ENTRY_V
// EMBED_IMPLEMENTATION_HERE

module top #(
    parameter LED_ACTIVE_LOW = 1'b0
) (
    input wire clk_i,
    input wire rst_i,
    output wire [3:0] led_o
);
    wire [31:0] pc_dbg_o, result_sig_o, result_blocks_o, cycles_o;
    wire [3:0] state_dbg_o;
    wire halt_o, illegal_o, done_o, pass_o, fail_o;
    wire [3:0] led_status;

    championchip_system u_system (
        .clk_i(clk_i), .rst_i(rst_i),
        .pc_dbg_o(pc_dbg_o), .state_dbg_o(state_dbg_o),
        .halt_o(halt_o), .illegal_o(illegal_o),
        .result_sig_o(result_sig_o), .result_blocks_o(result_blocks_o),
        .cycles_o(cycles_o), .done_o(done_o), .pass_o(pass_o), .fail_o(fail_o)
    );
    // bit0=done, bit1=pass, bit2=fail, bit3=running
    assign led_status = {(!rst_i && !done_o), fail_o, pass_o, done_o};
    assign led_o = LED_ACTIVE_LOW ? ~led_status : led_status;
endmodule
`endif
'''


def write(relative, text):
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    spec = importlib.util.spec_from_file_location("build_chipinventor", ROOT / "tools/build_chipinventor.py")
    exporter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exporter)
    exporter.main()
    source = (ROOT / "chipinventor/hdl.v").read_text(encoding="utf-8")
    assert len(re.findall(r'^module top\s*\(', source, re.M)) == 1
    source = re.sub(r'^module top\s*\(', 'module championchip_system (', source, flags=re.M)
    multiplier_path = ROOT / 'fpga/rtl/mult_unit.v'
    multiplier = multiplier_path.read_text(encoding='utf-8')
    source, replaced = re.subn(r'^module mult_unit\s*\(.*?^endmodule\s*$',
                              lambda match: multiplier, source, flags=re.M | re.S)
    if replaced != 1:
        raise ValueError('Expected exactly one multiplier implementation')
    regfile_path = ROOT / 'fpga/rtl/regfile.v'
    source, replaced = re.subn(r'^module regfile\s*\(.*?^endmodule\s*$',
                              lambda match: regfile_path.read_text(encoding='utf-8'),
                              source, flags=re.M | re.S)
    if replaced != 1:
        raise ValueError('Expected exactly one register-bank implementation')
    source = source.replace('// SOURCE: rtl/core/regfile.sv',
                            '// FPGA SOURCE: fpga/rtl/regfile.v')
    source = source.replace('// SOURCE: rtl/core/mult_unit.sv',
                            '// FPGA SOURCE: fpga/rtl/mult_unit.v')
    # Reject the exact faulty input conversion that caused the remote failure.
    code = re.sub(r'//[^\n]*|/\*.*?\*/', '', source, flags=re.S)
    if re.search(r'\binput\s+(?:signed\s+)?reg\b', code):
        raise ValueError("Verilog input declared as reg")
    if not re.search(r'\binput\s+wire\s+\[3:0\]\s+bw_i\b', code):
        raise ValueError("Expected byte-write input bw_i as wire")
    implementation = ('// CHAMPIONCHIP_FPGA_V3 - CPU, memories and result monitor\n'
                      '`ifndef CHAMPIONCHIP_FPGA_SYSTEM_V\n'
                      '`define CHAMPIONCHIP_FPGA_SYSTEM_V\n' + source + '\n`endif\n')
    write("local/rtl/top.v", implementation)
    write("design/rtl/top.v", '// All circuit modules are embedded in design/hdl.v.\n')
    constraint_path = ROOT / 'fpga/constraints/chipinventor_16040.cst'
    write("design/pinData/fpga_16040.cst", constraint_path.read_text(encoding='utf-8'))
    write("design/conversion/diagram.json", json.dumps(
        {"drawflow": {"Home": {"data": {}}}}, indent=4) + '\n')
    write(".gitignore", '*.vvp\n*.vcd\n*.log\ngowin_gw1n.json\n')
    write("design/simulate.v", '// O modulo testbench ja esta no arquivo hdl.v.\n')

    tb = (ROOT / "chipinventor/local/simulate.v").read_text(encoding="utf-8")
    tb = tb.replace('module simulate;', 'module tb_top;')
    tb = tb.replace('// LOCAL validation only (Icarus). The ChipInventor entry point is ../hdl.v.',
                    '// Procedural testbench: Icarus only. Do not pass this file to Yosys.')
    tb = tb.replace('''        .pc_dbg_o(pc_dbg_o), .state_dbg_o(state_dbg_o),
        .halt_o(halt_o), .illegal_o(illegal_o)''', '        .led_o(led_o)')
    tb = tb.replace('    integer cycles;', '''    wire [3:0] led_o;
    assign pc_dbg_o = dut.pc_dbg_o;
    assign state_dbg_o = dut.state_dbg_o;
    assign halt_o = dut.halt_o;
    assign illegal_o = dut.illegal_o;
    integer cycles;''')
    tb = tb.replace('dut.u_soc', 'dut.u_system.u_soc')
    tb = tb.replace('dut.fail_o !== 1\'b0 || dut.cycles_o',
                    'dut.fail_o !== 1\'b0 || led_o !== 4\'b0011 || dut.cycles_o', 1)
    tb = tb.replace('=== ChampionCHIP ChipInventor: PASS ===', '=== ChampionCHIP FPGA: PASS ===')
    write("local/testbench/tb_top.v", tb)
    write("design/testbench/tb_top.v", '// The automatic test is embedded in hdl.v.\n')
    web_tb = (ROOT / 'fpga/testbench/testbench_chipinventor.v').read_text(encoding='utf-8')
    write("local/testbench/testbench_chipinventor.v", web_tb)
    write("design/testbench/testbench_chipinventor.v", '// O modulo testbench ja esta no arquivo hdl.v.\n')

    flat = ENTRY.replace('// EMBED_IMPLEMENTATION_HERE', implementation)
    artifact = ROOT / "dist/championchip_fpga_v3_unico.v"
    artifact.parent.mkdir(exist_ok=True)
    artifact.write_text(flat, encoding="utf-8", newline="\n")
    (ROOT / 'dist/championchip_testbench_beta.v').write_text(web_tb, encoding='utf-8', newline='\n')
    combined_tb = web_tb.replace(
        '// Paste this complete file into ChipInventor\'s Testbench - Beta Version tab.\n'
        '// Keep the standalone FPGA V3 circuit in design/hdl.v.',
        '// Automatic test embedded in hdl.v; keep the Beta editor free of another module.')
    combined = ('// CHAMPIONCHIP_TUDO_EM_UM - complete CPU, memories, firmware and test\n'
                '// Replace ALL of design/hdl.v with this file. No include files needed.\n'
                '// In the Testbench Beta editor keep only a comment; module testbench is here.\n'
                + flat.replace('// Clock/reset are INPUTS. No procedural testbench is included here.',
                               '// Clock/reset are INPUTS. The guarded automatic test follows below.')
                + '\n\n`ifndef SYNTHESIS\n'
                '`ifndef CHAMPIONCHIP_COMPLETE_TESTBENCH\n'
                '`define CHAMPIONCHIP_COMPLETE_TESTBENCH\n'
                + combined_tb + '\n`endif\n`endif\n')
    combined_path = ROOT / 'dist/championchip_tudo_em_um.v'
    combined_path.write_text(combined, encoding='utf-8', newline='\n')
    # This is the canonical platform entry, not an optional fallback.
    combined_code = re.sub(r'//[^\n]*|/\*.*?\*/', '', combined, flags=re.S)
    assert not re.search(r'`include\b|\$readmem[hb]\b', combined_code)
    write('design/hdl.v', combined)
    (ROOT / 'dist/hdl.v').write_text(combined, encoding='utf-8', newline='\n')
    write('TUDO_EM_UM.md', '''# Um arquivo completo para a ChipInventor

1. Abra championchip_tudo_em_um.v e copie TODO o conteudo para design/hdl.v,
   substituindo a versao antiga que tinha include rtl/top.v. Salve o arquivo.
2. Na aba Testbench - Beta Version, apague todo o modelo antigo e deixe apenas:

```verilog
// O modulo testbench ja esta no arquivo hdl.v.
```

3. Salve tambem a aba Testbench e execute pelo controle Simulation.

O arquivo completo contem todos os modulos e o testbench. Nao tem diretivas
include, nao precisa de .hex e nao precisa importar rtl/top.v. O teste fica
protegido por ifndef SYNTHESIS: o Yosys le o circuito; um simulador procedural
como Icarus tambem le o modulo testbench e gera clock, reset e testbench.vcd.

Resultado esperado:

```text
cycles=349 pc=0040018c signature=600dc0de blocks=9 led=0011
=== ChampionCHIP TESTBENCH: PASS ===
```

O CST ja corrigido pode ser mantido. O diagram.json vazio tambem pode ficar.
Nao gere novamente o HDL por BLOCKS. Uma compilacao local nao confirma ainda
o funcionamento da aba web; confira a linha PASS no resultado da plataforma.
''')

    write("scripts/check_rtl.ys", '''# Run from the design directory.
read_verilog -I. hdl.v
hierarchy -check -top top
proc
opt
memory -nomap
opt
check -assert
stat
''')
    write("scripts/synth_gowin_gw1n.ys", '''# Resource estimate for the GW1N family; not a board-specific bitstream.
# Run from the design directory. Preserve the platform's actual device/pin config.
read_verilog -I. hdl.v
synth_gowin -top top -family gw1n -json ../gowin_gw1n.json
check -assert
stat
''')
    write("design/pinData/README.md", '''# Pinagem derivada do CST fornecido pelo usuario

O top de FPGA expoe seis pinos logicos: clk_i, rst_i e led_o[3:0].
clk_i recebe o oscilador; rst_i e sincrono ativo alto. LED_ACTIVE_LOW=0 por
padrao. led_o[0]=done, [1]=pass, [2]=fail, [3]=running.

O arquivo fpga_16040.cst deste pacote associa clk_i ao antigo clk (IOT27A),
rst_i ao antigo s0 (IOL45B, pull-down) e led_o[0..3] aos antigos led0..led3.
A chave/sinal S0 foi escolhida como reset: 1 segura o reset e 0 executa.
Os locais vieram do CST fornecido; nenhum local novo foi presumido.

Substitua o conteudo completo do CST ativo pelo do pacote. Isso evita
restricoes de uart/display/PMOD para portas ausentes do nosso top.
O modelo/package, clock e polaridade visual dos LEDs ainda dependem de
config.json, fpga_exec.sh e da documentacao da placa. Os locais foram
preservados do usuario, mas ainda nao houve validacao por PnR/bitstream.
''')
    write("README.md", """# ChampionCHIP: arquivo unico para ChipInventor

O arquivo design/hdl.v contem o processador completo, ROM de 16 KiB, RAM de
8 KiB, programa incorporado, monitor de resultados e teste automatico.
Nao ha includes nem leitura de arquivos .hex. Nao importe rtl/top.v.

1. Substitua TODO o conteudo de design/hdl.v pelo hdl.v deste pacote e salve.
2. Na aba Testbench - Beta Version, apague o modelo antigo e deixe somente:

```verilog
// O modulo testbench ja esta no arquivo hdl.v.
```

3. Salve essa aba e execute Simulation.

Resultado esperado:

```text
cycles=349 pc=0040018c signature=600dc0de blocks=9 led=0011
=== ChampionCHIP TESTBENCH: PASS ===
```

Para simular, voce so precisa do hdl.v completo. O testbench embutido gera
clock e reset. O Yosys define SYNTHESIS e ignora esse teste procedural.
No simulador sintetizado, o circuito top recebe clk_i e rst_i externamente:
reset alto por duas bordas, depois baixo; o sucesso aparece em led_o=0011.

Para implementar na placa, o CST do pacote usa os locais fornecidos:
clk_i no antigo clk, rst_i em S0 e led_o[0..3] em LED0..LED3.
O diagram.json vazio pode permanecer assim. Nao gere HDL pela aba BLOCKS,
pois isso pode sobrescrever o codigo. Mantenha config.json e fpga_exec.sh
originais; dispositivo, clock, timing e bitstream ainda precisam de validacao.

A simulacao local passou; ainda nao ha confirmacao de execucao na sessao web
nem de programacao da placa. Xicrc continua provisorio.
Consulte VALIDATION.md para os resultados locais e seus limites.
""")
    # Publish only the canonical single-file flow; local verification fixtures
    # and historical alternate entry points must not enter the user archive.
    published = (
        'design/hdl.v', 'design/simulate.v',
        'design/pinData/fpga_16040.cst', 'design/pinData/README.md',
        'design/conversion/diagram.json', 'README.md', 'TUDO_EM_UM.md',
        'VALIDATION.md', 'scripts/check_rtl.ys', 'scripts/synth_gowin_gw1n.ys',
    )
    files = [OUT / name for name in published if (OUT / name).is_file()]
    manifest = {"release": "CHAMPIONCHIP_FPGA_V3", "top": "top",
                "clock": "clk_i", "reset": "rst_i (synchronous active high)",
                "device": None, "pinout_status": "mapped from user CST; device/package/clock pending",
                "constraints_source_sha256": hashlib.sha256(constraint_path.read_bytes()).hexdigest(),
                "fpga_multiplier_sha256": hashlib.sha256(multiplier_path.read_bytes()).hexdigest(),
                "fpga_regfile_sha256": hashlib.sha256(regfile_path.read_bytes()).hexdigest(),
                "sha256": {str(p.relative_to(OUT)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},
                "standalone_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                "combined_sha256": hashlib.sha256(combined_path.read_bytes()).hexdigest()}
    write("manifest.json", json.dumps(manifest, indent=2) + '\n')
    archive = ROOT / "dist/championchip_fpga_v3.zip"
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in files + [OUT/'manifest.json']:
            bundle.write(path, path.relative_to(OUT).as_posix())
        bundle.write(ROOT/'LICENSE', 'LICENSE')
    # Keep the previously delivered extracted directory synchronized too.
    # Otherwise a user can copy its stale include-based hdl.v after rebuilding.
    extracted = ROOT / 'dist/championchip_fpga_v3'
    for path in files + [OUT/'manifest.json']:
        destination = extracted/path.relative_to(OUT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    for name in ('design/rtl/top.v', 'design/testbench/tb_top.v'):
        destination = extracted/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text('// All modules and the automatic test are embedded in design/hdl.v.\n',
                               encoding='utf-8', newline='\n')
    shutil.copyfile(combined_path, extracted/'championchip_fpga_v3_unico.v')
    shutil.copyfile(ROOT/'LICENSE', extracted/'LICENSE')
    print(f'FPGA V3 source package: {archive}')


if __name__ == '__main__':
    main()
