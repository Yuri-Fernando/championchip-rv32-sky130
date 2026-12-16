"""Gera chipinventor/blocks/bloco_unico/: um arquivo por bloco da ChipInventor,
cada um com SOMENTE o proprio modulo (mais as macros `define que ele usa).

Fluxo da plataforma (confirmado por quem usa a ChipInventor): cada modulo e
criado em "adicionar bloco" colando o codigo; os blocos sao ligados no canvas e
o hdl.v e gerado a partir deles. Como o rv32_core usa alu, regfile etc. que ja
existem como blocos, o arquivo do rv32_core nao pode repetir esses modulos.

Fonte: chipinventor/blocks/hdl/*.v (gerados de rtl/ por build_chipinventor_blocks.py).
O script confere que cada modulo tem texto identico em todos os arquivos onde aparece.

Uso: py -3.10 tools/build_chipinventor_single.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "chipinventor" / "blocks" / "hdl"
OUT = ROOT / "chipinventor" / "blocks" / "bloco_unico"

# (arquivo de saida, modulos que vao nele, descricao)
BLOCKS = [
    ("01_alu.v", ["alu"], "ULA (Tabela 9)"),
    ("02_imm_gen.v", ["imm_gen"], "extensao de imediatos I/S/B/U/J"),
    ("03_branch_cmp.v", ["branch_cmp"], "comparador de branch"),
    ("04_mult_unit.v", ["mult_unit"], "multiplicador Zmmul (Tabela 10)"),
    ("05_crc_unit.v", ["crc16_byte", "crc_unit"], "CRC Xicrc (Tabela 11); crc16_byte e interno"),
    ("06_lsu.v", ["lsu"], "Load/Store Unit (Figura 3)"),
    ("07_regfile.v", ["regfile"], "banco de 32 registradores"),
    ("08_imem.v", ["imem"], "IMEM com o firmware oficial"),
    ("09_dmem.v", ["dmem"], "DMEM, escrita por byte"),
    ("10_address_decoder.v", ["address_decoder"], "decodificador de enderecos (Figura 4)"),
    ("11_control_unit.v", ["control_unit"], "unidade de controle (FSM)"),
    ("12_rv32_core.v", ["rv32_core"], "nucleo: liga os blocos 01-07 e 11"),
    ("13_soc_top.v", ["soc_top"], "sistema: liga rv32_core, address_decoder, imem e dmem"),
    ("14_top_fpga.v", ["championchip_system", "top"], "opcional: sistema com LEDs para a placa"),
]

MOD_RE = re.compile(r"^module\s+(\w+)", re.M)


def split_modules(text):
    mods = {}
    for m in MOD_RE.finditer(text):
        end = text.index("endmodule", m.start()) + len("endmodule")
        mods[m.group(1)] = text[m.start():end]
    return mods


def main():
    defines = {}
    modules = {}
    for f in sorted(SRC.glob("*.v")):
        text = f.read_text(encoding="utf-8")
        for line in text.splitlines():
            dm = re.match(r"\s*`define\s+(\w+)\s+(.*?)\s*$", line)
            if dm:
                name, val = dm.groups()
                if defines.setdefault(name, val) != val:
                    sys.exit(f"ERRO: `define {name} difere em {f.name}")
        for name, body in split_modules(text).items():
            if modules.setdefault(name, (body, f.name))[0] != body:
                sys.exit(f"ERRO: modulo {name} difere entre {modules[name][1]} e {f.name}")

    OUT.mkdir(exist_ok=True)
    for fname, names, desc in BLOCKS:
        bodies = [modules[n][0] for n in names]
        joined = "\n\n".join(bodies)
        used = sorted(n for n in defines if re.search(r"`" + n + r"\b", joined))
        head = [
            f"// ChampionCHIP - bloco {names[-1]}: {desc}.",
            "// Cole este arquivo em 'adicionar bloco' da ChipInventor. Contem SOMENTE este modulo;",
            "// os submodulos que ele instancia sao blocos proprios (ver README.md desta pasta).",
            "// Gerado por tools/build_chipinventor_single.py a partir de chipinventor/blocks/hdl/.",
            "`timescale 1ns/1ps",
        ]
        head += [f"`define {n:<12} {defines[n]}" for n in used]
        (OUT / fname).write_text("\n".join(head) + "\n\n" + joined + "\n", encoding="utf-8")
        print(f"{fname:24s} {', '.join(names):34s} defines={len(used)}")

    build_selfcontained_tbs(set(modules))


def build_selfcontained_tbs(module_names):
    """testbench_autocontido/: circuito + teste num arquivo so.

    Na Advanced Simulation a plataforma compila o testbench sem os blocos criados
    em 'adicionar bloco' (erro 'Unknown module type'). Aqui o circuito vai junto,
    com os modulos renomeados para tb_<nome> para nunca colidir com o hdl.v gerado.
    """
    tb_dir = ROOT / "chipinventor" / "blocks" / "testbench"
    out = ROOT / "chipinventor" / "blocks" / "testbench_autocontido"
    out.mkdir(exist_ok=True)
    names_re = re.compile(r"\b(" + "|".join(sorted(module_names, key=len, reverse=True)) + r")\b")
    for tb in sorted(tb_dir.glob("*_tb.v")):
        hdl = (SRC / tb.name.replace("_tb.v", ".v")).read_text(encoding="utf-8")
        # remove comentarios de linha antes de renomear (evita trocar palavras em texto)
        circ = "\n".join(l for l in hdl.splitlines() if not l.lstrip().startswith("//"))
        circ = names_re.sub(lambda m: "tb_" + m.group(1), circ)
        circ = circ.replace("`timescale 1ns/1ps\n", "")
        test = tb.read_text(encoding="utf-8")
        test_body = "\n".join(l for l in test.splitlines() if not l.lstrip().startswith("//"))
        test_body = test_body.replace("`timescale 1ns/1ps\n", "")
        test_body = names_re.sub(lambda m: "tb_" + m.group(1), test_body)
        txt = (
            f"// ChampionCHIP - {tb.stem}: TESTBENCH AUTOCONTIDO (circuito + teste).\n"
            "// Cole este arquivo inteiro em SIMULATE -> Testbench (Beta) e rode Advanced Simulation.\n"
            "// Os modulos do circuito usam o prefixo tb_ para nao colidir com o hdl.v gerado pelos blocos.\n"
            "// Gerado por tools/build_chipinventor_single.py.\n"
            "`timescale 1ns/1ps\n\n" + circ.strip() + "\n\n" + test_body.strip() + "\n"
        )
        (out / tb.name).write_text(txt, encoding="utf-8")
        print(f"autocontido: {tb.name}  ({len(txt) // 1024} KB)")
        if tb.name.startswith("13_"):
            build_firmware_simple(out, circ)


SIMPLE_TB = """
// ---------------- TESTE DO FIRMWARE OFICIAL ----------------
// Roda o firmware ate o laco final e mostra x4 (0 = PASS, ffffffff = FAIL).
module testbench;
    reg clk, rst;
    wire [31:0] pc, wb_data;
    wire [3:0]  state;
    wire [4:0]  wb_rd;
    wire        wb_we, halt, illegal;
    reg  [31:0] x4;

    tb_soc_top dut (.clk_i(clk), .rst_i(rst), .pc_dbg_o(pc), .state_dbg_o(state),
                    .halt_o(halt), .illegal_o(illegal),
                    .wb_we_dbg_o(wb_we), .wb_rd_dbg_o(wb_rd), .wb_data_dbg_o(wb_data));

    always #5 clk = ~clk;

    // guarda o valor escrito em x4 pelo firmware
    always @(posedge clk) if (wb_we && wb_rd == 5'd4) x4 <= wb_data;

    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(1, testbench);
        clk = 0; rst = 1; x4 = 32'hxxxxxxxx;
        #20 rst = 0;
        // 0x004003EC = laco de PASS, 0x004003F4 = laco de FAIL
        wait (pc == 32'h004003ec || pc == 32'h004003f4);
        #50;
        $display("PC final = %h   x4 = %h", pc, x4);
        if (pc == 32'h004003ec && x4 == 32'h0)
            $display("=== FIRMWARE OFICIAL: PASS (x4 = 0) ===");
        else
            $display("=== FIRMWARE OFICIAL: FAIL ===");
        $finish;
    end

    initial begin #20000; $display("=== TIMEOUT ==="); $finish; end
endmodule
"""


def build_firmware_simple(out, circ):
    """13_firmware_oficial.v: circuito + teste curto do firmware, num arquivo so."""
    circ = re.sub(r"if \(DEPTH_WORDS > \d+\) (mem\[\d+\] = [^;]+;)", r"\1", circ)
    txt = ("// ChampionCHIP - firmware oficial no sistema completo (nucleo + decoder + IMEM + DMEM).\n"
           "// Cole este arquivo inteiro em SIMULATE -> Testbench (Beta) e rode Advanced Simulation.\n"
           "// Gerado por tools/build_chipinventor_single.py.\n"
           "`timescale 1ns/1ps\n\n" + circ.strip() + "\n" + SIMPLE_TB)
    (out / "13_firmware_oficial.v").write_text(txt, encoding="utf-8")
    print("autocontido: 13_firmware_oficial.v")


if __name__ == "__main__":
    main()
