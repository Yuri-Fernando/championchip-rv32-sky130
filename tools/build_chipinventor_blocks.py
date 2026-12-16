"""Generate the ChipInventor files for Phase 2: one circuit + one testbench per block.

Circuits are converted from rtl/ (same exporter rules as build_chipinventor.py,
with the FPGA register bank and multiplier from fpga/rtl/). The instruction
memory embeds the OFFICIAL Phase 2 firmware (firmware/official/firmware.hex,
see tools/fetch_official_firmware.py).

  hdl/NN_bloco.v           -> design/hdl.v       (Dynamic Simulation draws it)
  testbench/NN_bloco_tb.v  -> Testbench - Beta   (Advanced Simulation runs it)

Expected values come from independent Python reference models below.
Example: py -3.10 tools/build_chipinventor_blocks.py
"""
from pathlib import Path
import importlib.util
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'chipinventor/blocks'
FW_HEX = ROOT / 'firmware/official/firmware.hex'
M32 = 0xFFFFFFFF
PASS_PC, FAIL_PC = 0x004003EC, 0x004003F4

sys.path.insert(0, str(ROOT / 'tools/iss'))
from rv32_iss import crc16_ccitt  # noqa: E402  (same CRC definition as the ISS)

_spec = importlib.util.spec_from_file_location('build_chipinventor', ROOT / 'tools/build_chipinventor.py')
_exporter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_exporter)

SOURCES = [f'rtl/core/{n}.sv' for n in ('regfile', 'alu', 'imm_gen', 'branch_cmp', 'mult_unit',
                                        'crc_unit', 'lsu', 'control_unit', 'rv32_core')] + \
          ['rtl/memory/address_decoder.sv', 'rtl/memory/imem.sv', 'rtl/memory/dmem.sv', 'rtl/top/soc_top.sv']
FIRMWARE = [int(w, 16) for w in FW_HEX.read_text().split()]


# Observation ports added ONLY to the exported copy: the ASIC macro (rv32_core
# in OpenLane) keeps its original pins. The official firmware reports its
# result in x4, so the FPGA monitor watches register write-back.
CORE_DEBUG = [
    ('''    output logic          illegal_o
);''', '''    output logic          illegal_o,

    // Exportacao ChipInventor/FPGA: escrita no banco de registradores, so
    // observacao (o firmware oficial reporta o resultado em x4).
    output logic          wb_we_dbg_o,
    output logic [4:0]   wb_rd_dbg_o,
    output logic [31:0]  wb_data_dbg_o
);'''),
    ('''    assign state_dbg_o = state;
''', '''    assign state_dbg_o = state;
    assign wb_we_dbg_o   = reg_we;
    assign wb_rd_dbg_o   = rd_addr;
    assign wb_data_dbg_o = rd_wdata;
'''),
]
SOC_DEBUG = [
    ('''    output logic         illegal_o
);''', '''    output logic         illegal_o,

    // Exportacao ChipInventor/FPGA: write-back do nucleo (observacao de x4)
    output logic         wb_we_dbg_o,
    output logic [4:0]  wb_rd_dbg_o,
    output logic [31:0] wb_data_dbg_o
);'''),
    ('''        .illegal_o   (illegal_o)
    );''', '''        .illegal_o   (illegal_o),
        .wb_we_dbg_o  (wb_we_dbg_o),
        .wb_rd_dbg_o  (wb_rd_dbg_o),
        .wb_data_dbg_o(wb_data_dbg_o)
    );'''),
]


def convert(filename):
    source = (ROOT / filename).read_text(encoding='utf-8')
    source = re.sub(r'^`include "rv32_defs.vh"\s*$', '', source, flags=re.M)
    for suffix, edits in (('rv32_core.sv', CORE_DEBUG), ('soc_top.sv', SOC_DEBUG)):
        if filename.endswith(suffix):
            for old, new in edits:
                assert source.count(old) == 1, (filename, old)
                source = source.replace(old, new)
    if filename.endswith('rv32_core.sv'):  # assertions are simulation-only
        source = re.sub(r'`ifndef SYNTHESIS\b.*?`endif', '', source, flags=re.S)
    if filename.endswith('imem.sv'):
        embedded = '\n'.join(f'        if (DEPTH_WORDS > {i}) mem[{i}] = 32\'h{w:08x};'
                             for i, w in enumerate(FIRMWARE))
        old = 'if (HEXFILE != "") $readmemh(HEXFILE, mem);'
        assert old in source
        source = source.replace(old, '// Firmware oficial da Fase 2 embutido (HEXFILE mantido so por compatibilidade).\n'
                                + embedded)
    if filename.endswith('dmem.sv'):  # drop the SDF timing model
        start = source.index('`ifdef GLS_SDF')
        end = source.index('    initial begin', start)
        source = source[:start] + '    assign rdata_o = rdata_reg;\n\n' + source[end:]
    return _exporter.verilog_subset(source)


TEXT = '\n'.join(convert(f) for f in SOURCES)
for fpga_file in ('regfile', 'mult_unit'):
    TEXT, n = re.subn(r'^module %s\s*\(.*?^endmodule\s*$' % fpga_file,
                      lambda m, f=fpga_file: (ROOT / f'fpga/rtl/{f}.v').read_text(encoding='utf-8'),
                      TEXT, flags=re.M | re.S)
    assert n == 1, fpga_file
DEFS = dict(re.findall(r'^`define[ \t]+(\w+)[ \t]+(\S+)', (ROOT / 'rtl/core/rv32_defs.vh').read_text(), re.M))


def module_text(name):
    return re.search(r'^module %s\b.*?^endmodule' % name, TEXT, re.S | re.M).group(0)


def ports(body):
    found = re.findall(r'^\s*(input|output)\s+(?:wire|reg)?\s*(?:\[(\d+):0\])?\s*(\w+)', body, re.M)
    return [(d, int(w) + 1 if w else 1, n) for d, w, n in found]


def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v


# ---- small memories: keep Yosys output inside the platform buffer (1 MB) ----
SMALL = {
    'imem': [('parameter DEPTH_WORDS = 4096,               // 16 KiB (16\'d4096 * 4 bytes)',
              'parameter DEPTH_WORDS = 512,                // bloco: 512 palavras (projeto: 4096 = 16 KiB)')],
    'dmem': [('parameter DEPTH_WORDS = 2048,               // 8 KiB',
              'parameter DEPTH_WORDS = 64,                 // bloco: 64 palavras (projeto: 2048 = 8 KiB)')],
    'soc_top': [('parameter IMEM_DEPTH_WORDS = 4096,', 'parameter IMEM_DEPTH_WORDS = 512,  // bloco (projeto: 4096)'),
                ('parameter DMEM_DEPTH_WORDS = 2048,', 'parameter DMEM_DEPTH_WORDS = 64,   // bloco (projeto: 2048)')],
}
assert len(FIRMWARE) <= 512

# Phase 2 system for ChipInventor/FPGA: SoC + official-firmware monitor + LEDs.
SYSTEM = '''// Monitor do firmware oficial (nao altera a execucao do nucleo):
// fim = mesmo PC buscado duas vezes seguidas (`j .`); PASS = x4 escrito com 0.
module championchip_system (
    input  wire        clk_i,
    input  wire        rst_i,
    output wire [31:0] pc_o,
    output reg  [31:0] x4_o,
    output reg  [31:0] cycles_o,
    output reg         done_o,
    output wire        pass_o,
    output wire        fail_o
);
    wire [31:0] pc, wb_data;
    wire [3:0]  state;
    wire [4:0]  wb_rd;
    wire        halt, illegal, wb_we;
    reg  [31:0] last_fetch;
    reg         fetched, x4_written;

    soc_top u_soc (
        .clk_i(clk_i), .rst_i(rst_i), .pc_dbg_o(pc), .state_dbg_o(state),
        .halt_o(halt), .illegal_o(illegal),
        .wb_we_dbg_o(wb_we), .wb_rd_dbg_o(wb_rd), .wb_data_dbg_o(wb_data)
    );

    always @(posedge clk_i) begin
        if (rst_i) begin
            x4_o <= 32'd0; x4_written <= 1'b0; cycles_o <= 32'd0;
            done_o <= 1'b0; fetched <= 1'b0; last_fetch <= 32'd0;
        end else begin
            if (wb_we && wb_rd == 5'd4) begin
                x4_o <= wb_data;
                x4_written <= 1'b1;
            end
            if (!done_o) begin
                cycles_o <= cycles_o + 32'd1;
                if (state == 4'd0) begin           // S_FETCH: um PC por instrucao
                    if (fetched && pc == last_fetch) done_o <= 1'b1;
                    last_fetch <= pc;
                    fetched <= 1'b1;
                end
            end
        end
    end
    assign pc_o   = pc;
    assign pass_o = done_o && x4_written && (x4_o == 32'd0);
    assign fail_o = done_o && !pass_o;
endmodule

// Top para a placa: so clock, reset (sincrono, ativo alto) e 4 LEDs.
// led_o[0]=done, [1]=pass, [2]=fail, [3]=executando. Sucesso: led_o = 0011.
module top #(
    parameter LED_ACTIVE_LOW = 1'b0
) (
    input  wire       clk_i,
    input  wire       rst_i,
    output wire [3:0] led_o
);
    wire [31:0] pc, x4, cycles;
    wire done, pass, fail;
    wire [3:0] led_status;
    championchip_system u_system (
        .clk_i(clk_i), .rst_i(rst_i), .pc_o(pc), .x4_o(x4), .cycles_o(cycles),
        .done_o(done), .pass_o(pass), .fail_o(fail)
    );
    assign led_status = {(!rst_i && !done), fail, pass, done};
    assign led_o = LED_ACTIVE_LOW ? ~led_status : led_status;
endmodule'''


def circuit(names):
    bodies = []
    for name in names:
        body = SYSTEM if name == 'system' else module_text(name)
        body = body.replace('i++)', 'i = i + 1)')
        for old, new in SMALL.get(name, []):
            assert old in body, (name, old)
            body = body.replace(old, new)
        bodies.append(body)
    code = '\n\n'.join(bodies)
    used = sorted(set(re.findall(r'`(\w+)', code)) & set(DEFS))
    defs = '\n'.join('`define %-12s %s' % (k, DEFS[k]) for k in used)
    return defs + '\n\n' + code


# ---- reference models ----------------------------------------------------
def alu(a, b, sel):
    sh = b & 31
    r = {1: a + b, 2: a - b, 3: a & b, 4: a | b, 5: a ^ b, 6: a << sh, 7: a >> sh,
         8: s32(a) >> sh, 9: int(s32(a) < s32(b)), 10: int(a < b), 0: b}.get(sel, 0) & M32
    return {'result_o': r, 'zero_o': int(r == 0)}


def imm_gen(i, t):
    bit = lambda hi, lo: (i >> lo) & ((1 << (hi - lo + 1)) - 1)
    raw = {0: (bit(31, 20), 12), 1: ((bit(31, 25) << 5) | bit(11, 7), 12),
           2: ((bit(31, 31) << 12) | (bit(7, 7) << 11) | (bit(30, 25) << 5) | (bit(11, 8) << 1), 13),
           3: (bit(31, 12) << 12, 32),
           4: ((bit(31, 31) << 20) | (bit(19, 12) << 12) | (bit(20, 20) << 11) | (bit(30, 21) << 1), 21)}
    if t not in raw:
        return {'imm_o': 0}
    v, n = raw[t]
    if v >> (n - 1) & 1:
        v -= 1 << n
    return {'imm_o': v & M32}


def branch_cmp(a, b, f3):
    r = {0: a == b, 1: a != b, 4: s32(a) < s32(b), 5: s32(a) >= s32(b), 6: a < b, 7: a >= b}.get(f3, False)
    return {'taken_o': int(r)}


def mult_unit(a, b, sel):
    r = {0: a * b, 1: (s32(a) * s32(b)) >> 32, 2: (s32(a) * b) >> 32, 3: (a * b) >> 32}.get(sel, 0)
    return {'result_o': r & M32}


def crc_unit(rs1, rs2, sel):
    n = {0: 1, 1: 2, 2: 4}.get(sel)
    return {'result_o': crc16_ccitt(rs2, rs1, n) if n else 0, 'crc_blocked_o': 0}


def lsu(store, addr, op, mem):
    lsb = addr & 3
    byte = (mem >> (8 * lsb)) & 0xFF
    half = (mem >> 16) & 0xFFFF if lsb & 2 else mem & 0xFFFF
    load = {0: byte | (0xFFFFFF00 if byte & 0x80 else 0), 4: byte,
            1: half | (0xFFFF0000 if half & 0x8000 else 0), 5: half}.get(op, mem)
    if op == 0:
        wdata, bw = (store & 0xFF) * 0x01010101, 1 << lsb
    elif op == 1:
        wdata, bw = (store & 0xFFFF) * 0x00010001, 0b1100 if lsb & 2 else 0b0011
    elif op == 2:
        wdata, bw = store, 0b1111
    else:
        wdata, bw = store, 0
    return {'core_data_i': load, 'mem_data_i': wdata & M32, 'mem_address_i': addr, 'byte_write_i': bw}


def imem(addr, oe):
    idx = ((addr - 0x00400000) & M32) >> 2
    val = (FIRMWARE[idx] if idx < len(FIRMWARE) else 0x13) if idx < 512 else 0
    return {'rdata_o': val if oe else 0}


def address_decoder(addr, we, oe, bw, dmem_data, imem_data):
    in_i = 0x00400000 <= addr <= 0x007FFFFF
    in_d = 0x10010000 <= addr <= 0x10011FFF
    word = addr & ~3 & M32
    return {'dmem_address_o': word, 'dmem_we_o': int(in_d and we), 'dmem_oe_o': int(in_d and oe),
            'dmem_bw_o': bw if in_d else 0, 'imem_address_o': word, 'imem_oe_o': int(in_i and oe),
            'data_o': imem_data if in_i else dmem_data if in_d else 0}


# ---- tiny assembler for the rv32_core test program ------------------------
def r_type(f7, rs2, rs1, f3, rd, op=0x33):
    return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def i_type(imm, rs1, f3, rd, op=0x13):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def s_type(imm, rs2, rs1, f3=2):
    return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | ((imm & 0x1F) << 7) | 0x23


CORE_PROGRAM = [
    (i_type(5, 0, 0, 1), 'addi x1, x0, 5'),
    (i_type(7, 0, 0, 2), 'addi x2, x0, 7'),
    (r_type(0, 2, 1, 0, 3), 'add  x3, x1, x2      # 12'),
    (r_type(1, 2, 1, 0, 4), 'mul  x4, x1, x2      # 35'),
    ((0x10010 << 12) | (5 << 7) | 0x37, 'lui  x5, 0x10010'),
    (s_type(0, 3, 5), 'sw   x3, 0(x5)'),
    (s_type(4, 4, 5), 'sw   x4, 4(x5)'),
    (i_type(0, 5, 2, 6, 0x03), 'lw   x6, 0(x5)'),
    (i_type(1, 6, 0, 6), 'addi x6, x6, 1       # 13'),
    (s_type(8, 6, 5), 'sw   x6, 8(x5)'),
    (i_type(-1, 0, 0, 8), 'addi x8, x0, -1      # estado do CRC = 0xffff'),
    (i_type(0x12, 0, 0, 9), 'addi x9, x0, 0x12'),
    (r_type(0x40, 8, 9, 0, 10), 'crcb x10, x9, x8     # CRC(dado=0x12, estado=0xffff)'),
    (s_type(12, 10, 5), 'sw   x10, 12(x5)'),
    (0x00100073, 'ebreak'),
]
assert CORE_PROGRAM[0][0] == 0x00500093 and CORE_PROGRAM[2][0] == 0x002081B3
CORE_CRC = crc16_ccitt(0xFFFF, 0x12, 1)


# ---- testbench generators -------------------------------------------------
CHECK_TASK = '''    integer erros, testes;
    task chk(input [8*24-1:0] nome, input [31:0] obtido, input [31:0] esperado);
        begin
            testes = testes + 1;
            if (obtido !== esperado) begin
                erros = erros + 1;
                $display("   ERRO %0s = %h (esperado %h)", nome, obtido, esperado);
            end
        end
    endtask
'''


def footer(name):
    return '''        if (erros == 0) $display("=== %s TESTBENCH: PASS (%%0d verificacoes) ===", testes);
        else $display("=== %s TESTBENCH: FAIL (%%0d erros em %%0d) ===", erros, testes);
        $finish;
    end
endmodule
''' % (name, name)


def comb_tb(name, vectors, model):
    p = ports(module_text(name))
    ins = [x for x in p if x[0] == 'input']
    outs = [x for x in p if x[0] == 'output']
    decl = lambda kind, w, n: '    %s %s%s;' % (kind, '[%d:0] ' % (w - 1) if w > 1 else '', n)
    lines = [decl('reg', w, n) for _, w, n in ins] + [decl('wire', w, n) for _, w, n in outs]
    lines.append('    %s dut (%s);' % (name, ', '.join('.%s(%s)' % (n, n) for _, _, n in p)))
    lines.append(CHECK_TASK)
    lines.append('''    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(0, testbench);
        erros = 0; testes = 0;''')
    rows = []
    for k, (vals, note) in enumerate(vectors, 1):
        exp = model(*vals)
        sets = ' '.join('%s = %d\'h%x;' % (n, w, v) for (_, w, n), v in zip(ins, vals))
        lines.append('        // %d: %s' % (k, note))
        lines.append('        %s #10;' % sets)
        fmt = ' '.join('%s=%%h' % n for _, _, n in ins) + ' -> ' + ' '.join('%s=%%h' % n for _, _, n in outs)
        lines.append('        $display("[%d] %s  (%s)", %s);' % (
            k, fmt, note, ', '.join(n for _, _, n in ins + outs)))
        for _, w, n in outs:
            lines.append('        chk("%s", %s, %d\'h%x);' % (n, n, w, exp[n]))
        rows.append((vals, exp, note))
    lines.append(footer(name))
    return '\n'.join(lines), ins, outs, rows


VECTORS = {
    'alu': [((5, 3, 1), 'ADD 5+3'), ((5, 3, 2), 'SUB 5-3'), ((5, 5, 2), 'SUB 5-5 -> zero_o=1'),
            ((0xF0F0F0F0, 0xFF00FF00, 3), 'AND'), ((0x0000F0F0, 0x00000F0F, 4), 'OR'),
            ((0xFFFFFFFF, 0x0000FFFF, 5), 'XOR'), ((1, 4, 6), 'SLL 1<<4'),
            ((0x80000000, 4, 7), 'SRL logico'), ((0x80000000, 4, 8), 'SRA aritmetico'),
            ((0xFFFFFFFF, 1, 9), 'SLT -1<1 com sinal'), ((0xFFFFFFFF, 1, 10), 'SLTU sem sinal'),
            ((0, 0x12345000, 0), 'PASS_B (LUI)'), ((5, 3, 15), 'codigo invalido -> 0')],
    'imm_gen': [((0xFFF00293, 0), 'tipo I: addi t0,x0,-1'), ((0x00500313, 0), 'tipo I: addi t1,x0,5'),
                ((0x00531423, 1), 'tipo S: sh t0,8(t1)'), ((0xFE532E23, 1), 'tipo S: sw t0,-4(t1)'),
                ((0x00628463, 2), 'tipo B: beq t0,t1,+8'), ((0xFE0008E3, 2), 'tipo B: beq x0,x0,-16'),
                ((0x123452B7, 3), 'tipo U: lui t0,0x12345'), ((0x008000EF, 4), 'tipo J: jal ra,+8'),
                ((0xFE1FF06F, 4), 'tipo J: jal x0,-32'), ((0xFFF00293, 7), 'tipo invalido -> 0')],
    'branch_cmp': [((5, 5, 0), 'BEQ iguais'), ((5, 5, 1), 'BNE iguais'),
                   ((0xFFFFFFFF, 1, 4), 'BLT -1<1'), ((0xFFFFFFFF, 1, 5), 'BGE -1>=1'),
                   ((0xFFFFFFFF, 1, 6), 'BLTU 0xffffffff<1'), ((0xFFFFFFFF, 1, 7), 'BGEU 0xffffffff>=1'),
                   ((3, 9, 0), 'BEQ diferentes'), ((3, 9, 2), 'funct3 invalido -> 0')],
    'mult_unit': [((100000, 2, 0), 'MUL 100000*2 (firmware oficial)'),
                  ((4000000000, 2, 0), 'MUL 4e9*2: parte baixa'),
                  ((4000000000, 2, 1), 'MULH (-294967296)*2: parte alta'),
                  ((4000000000, 2, 3), 'MULHU 4e9*2: parte alta'),
                  ((4000000000, 2, 2), 'MULHSU (-294967296)*2'),
                  ((2, 4000000000, 2), 'MULHSU 2*4e9 sem sinal'),
                  ((0xFFFFFFFF, 0xFFFFFFFF, 3), 'MULHU maximo*maximo'), ((7, 3, 4), 'codigo invalido -> 0')],
    'lsu': [((0, 0x10010000, 2, 0xDEADBEEF), 'LW'), ((0, 0x10010001, 0, 0xDEADBEEF), 'LB byte 1 com sinal'),
            ((0, 0x10010001, 4, 0xDEADBEEF), 'LBU byte 1'), ((0, 0x10010002, 1, 0xDEADBEEF), 'LH metade alta'),
            ((0, 0x10010002, 5, 0xDEADBEEF), 'LHU metade alta'),
            ((0x7A, 0x10010001, 0, 0), 'SB no byte 1'), ((0xABCD, 0x10010002, 1, 0), 'SH na metade alta'),
            ((0x12345678, 0x10010000, 2, 0), 'SW palavra')],
    'imem': [((0x00400000, 1), 'palavra 0 do firmware oficial: lui t0,0x12345'),
             ((0x004003E8, 1), 'all_good: li x4, 0'), ((0x004003EC, 1), 'laco de PASS: j .'),
             ((0x004003F8, 1), '.rodata: crc_data[0]'), ((0x0040040C, 1), 'apos o firmware: NOP'),
             ((0x00400000, 0), 'oe_i=0 -> 0'), ((0x00400800, 1), 'fora da ROM do bloco -> 0')],
    'address_decoder': [((0x00400010, 0, 1, 0, 0x11111111, 0x22222222), 'leitura na IMEM'),
                        ((0x10010008, 1, 0, 0xF, 0x11111111, 0x22222222), 'escrita na DMEM'),
                        ((0x10010003, 0, 1, 0, 0x11111111, 0x22222222), 'leitura DMEM, bits baixos zerados'),
                        ((0x00400020, 1, 0, 0xF, 0x11111111, 0x22222222), 'escrita na IMEM bloqueada'),
                        ((0x20000000, 1, 1, 0xF, 0x11111111, 0x22222222), 'fora do mapa -> nada')],
}
# CRC: the official firmware vector. rs1 = data, rs2 = state.
_c1 = crc16_ccitt(0xFFFF, 0x12345678, 4)
assert crc16_ccitt(_c1, 0x90ABCDEF, 4) == 0x1E82
VECTORS['crc_unit'] = [((0x12345678, 0xFFFF, 2), 'CRCW 0x12345678, estado ffff'),
                       ((0x90ABCDEF, _c1, 2), 'CRCW 0x90ABCDEF -> 1e82 (vetor oficial)'),
                       ((0x1234, 0xFFFF, 1), 'CRCH 0x1234, estado ffff'),
                       ((0x12, 0xFFFF, 0), 'CRCB 0x12, estado ffff'),
                       ((0xFFFFFF12, 0xDEADFFFF, 0), 'CRCB ignora rs1[31:8] e rs2[31:16]'),
                       ((0x12, 0xFFFF, 3), 'codigo invalido -> 0')]
MODELS = {'alu': alu, 'imm_gen': imm_gen, 'branch_cmp': branch_cmp, 'mult_unit': mult_unit,
          'crc_unit': crc_unit, 'lsu': lsu, 'imem': imem, 'address_decoder': address_decoder}


REGFILE_TB = '''    reg clk_i, rst_i, rd_we_i;
    reg [4:0] rs1_addr_i, rs2_addr_i, rd_addr_i;
    reg [31:0] rd_wdata_i;
    wire [31:0] rs1_rdata_o, rs2_rdata_o;
    regfile dut (.clk_i(clk_i), .rst_i(rst_i), .rs1_addr_i(rs1_addr_i), .rs2_addr_i(rs2_addr_i),
                 .rd_addr_i(rd_addr_i), .rd_wdata_i(rd_wdata_i), .rd_we_i(rd_we_i),
                 .rs1_rdata_o(rs1_rdata_o), .rs2_rdata_o(rs2_rdata_o));
''' + CHECK_TASK + '''    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    task escreve(input [4:0] rd, input [31:0] dado);
        begin
            @(negedge clk_i); rd_addr_i = rd; rd_wdata_i = dado; rd_we_i = 1;
            @(negedge clk_i); rd_we_i = 0;
            $display("escrita x%0d = %h", rd, dado);
        end
    endtask
    task le(input [4:0] a, input [4:0] b, input [31:0] ea, input [31:0] eb);
        begin
            rs1_addr_i = a; rs2_addr_i = b; #1;
            $display("leitura x%0d=%h x%0d=%h (esperado %h %h)", a, rs1_rdata_o, b, rs2_rdata_o, ea, eb);
            chk("rs1_rdata_o", rs1_rdata_o, ea); chk("rs2_rdata_o", rs2_rdata_o, eb);
        end
    endtask
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(0, testbench);
        erros = 0; testes = 0;
        rst_i = 1; rd_we_i = 0; rd_addr_i = 0; rd_wdata_i = 0; rs1_addr_i = 0; rs2_addr_i = 0;
        repeat (2) @(negedge clk_i); rst_i = 0;
        le(5, 6, 32'h0, 32'h0);                       // apos reset tudo le zero
        escreve(5, 32'h12345678);
        le(5, 6, 32'h12345678, 32'h0);                // x6 ainda nao escrito
        escreve(0, 32'hffffffff);
        le(0, 5, 32'h0, 32'h12345678);                // x0 sempre zero
        escreve(6, 32'hcafef00d);
        le(5, 6, 32'h12345678, 32'hcafef00d);
        escreve(31, 32'h80000001);
        le(31, 6, 32'h80000001, 32'hcafef00d);
        @(negedge clk_i); rst_i = 1; @(negedge clk_i); rst_i = 0;
        $display("reset aplicado");
        le(5, 31, 32'h0, 32'h0);                      // reset zera as leituras
''' + footer('regfile')

DMEM_TB = '''    reg clk_i, oe_i, we_i;
    reg [3:0] bw_i;
    reg [31:0] addr_i, wdata_i;
    wire [31:0] rdata_o;
    dmem dut (.clk_i(clk_i), .addr_i(addr_i), .oe_i(oe_i), .we_i(we_i), .bw_i(bw_i),
              .wdata_i(wdata_i), .rdata_o(rdata_o));
''' + CHECK_TASK + '''    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    task escreve(input [31:0] a, input [31:0] d, input [3:0] bw);
        begin
            @(negedge clk_i); addr_i = a; wdata_i = d; bw_i = bw; we_i = 1; oe_i = 0;
            @(negedge clk_i); we_i = 0;
            $display("escrita %h = %h  bw=%b", a, d, bw);
        end
    endtask
    task le(input [31:0] a, input [31:0] e);
        begin
            @(negedge clk_i); addr_i = a; oe_i = 1;
            @(negedge clk_i); oe_i = 0;             // dado so aparece depois de 1 clock
            $display("leitura %h -> %h (esperado %h)", a, rdata_o, e);
            chk("rdata_o", rdata_o, e);
        end
    endtask
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(0, testbench);
        erros = 0; testes = 0;
        oe_i = 0; we_i = 0; bw_i = 0; addr_i = 32'h10010000; wdata_i = 0;
        escreve(32'h10010000, 32'hdeadbeef, 4'b1111);
        le(32'h10010000, 32'hdeadbeef);
        escreve(32'h10010004, 32'h11223344, 4'b1111);
        escreve(32'h10010004, 32'haabbccdd, 4'b0101);  // so bytes 0 e 2
        le(32'h10010004, 32'h11bb33dd);
        le(32'h10010008, 32'h00000000);                // nunca escrito
        le(32'h10011000, 32'h00000000);                // fora da memoria do bloco
        @(negedge clk_i); addr_i = 32'h10010000;       // oe_i=0: saida mantem o ultimo dado
        @(negedge clk_i);
        $display("oe_i=0 mantem a saida: %h", rdata_o);
        chk("rdata_o", rdata_o, 32'h0);
''' + footer('dmem')

# (instruction, branch_taken, description, [(state, {signal: value}), ...] after each clock)
CONTROL_STEPS = [
    (0x006283B3, 0, 'add x7,x5,x6', [(1, {}), (2, {'alu_sel_o': 1, 'alu_b_sel_imm_o': 0}),
                                       (12, {'reg_we_o': 1, 'pc_we_o': 1, 'rd_sel_o': 0}), (0, {})]),
    (0x00032383, 0, 'lw x7,0(x6)', [(1, {}), (5, {'mem_addr_sel_alu_o': 1}), (6, {'mem_oe_o': 1}),
                                      (7, {'mem_oe_o': 1}), (13, {'reg_we_o': 1, 'rd_sel_o': 1}), (0, {})]),
    (0x00532023, 0, 'sw t0,0(t1)', [(1, {}), (5, {}), (8, {'mem_we_o': 1, 'pc_we_o': 1}), (0, {})]),
    (0x00628463, 1, 'beq t0,t1,+8 (tomado)', [(1, {}), (3, {'pc_we_o': 1, 'pc_sel_target_o': 1,
                                                               'alu_a_sel_pc_o': 1}), (0, {})]),
    (0x026283B3, 0, 'mul x7,x5,x6', [(1, {}), (9, {'mult_sel_o': 0}),
                                       (14, {'reg_we_o': 1, 'rd_sel_o': 2}), (0, {})]),
    (r_type(0x40, 8, 9, 0, 8), 0, 'crcb s0,s1,s0', [(1, {}), (10, {'crc_sel_o': 0}),
                                                     (15, {'reg_we_o': 1, 'rd_sel_o': 3}), (0, {})]),
    (0x0062C3B3, 0, 'xor x7,x5,x6', [(1, {}), (2, {'alu_sel_o': 5}), (12, {}), (0, {})]),
    (0x008000EF, 0, 'jal ra,+8', [(1, {}), (4, {'pc_we_o': 1, 'pc_sel_target_o': 1}),
                                    (12, {'reg_we_o': 1, 'rd_sel_pc4_o': 1, 'pc_we_o': 0}), (0, {})]),
    (0x00100073, 0, 'ebreak', [(1, {}), (11, {'halt_o': 1}), (0, {})]),
    (0x00000000, 0, 'instrucao ilegal 0x00000000', [(1, {'illegal_o': 1}), (0, {})]),
]


def control_tb():
    p = ports(module_text('control_unit'))
    outs = [(w, n) for d, w, n in p if d == 'output']
    lines = ['    reg clk_i, rst_i, branch_taken_i;', '    reg [31:0] instr_i;']
    lines += ['    wire %s%s;' % ('[%d:0] ' % (w - 1) if w > 1 else '', n) for w, n in outs]
    lines.append('    control_unit dut (%s);' % ', '.join('.%s(%s)' % (n, n) for _, _, n in p))
    lines.append(CHECK_TASK)
    lines.append('''    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(0, testbench);
        erros = 0; testes = 0;
        rst_i = 1; branch_taken_i = 0; instr_i = 32'h00000013;
        repeat (2) @(negedge clk_i); rst_i = 0;
        $display("FETCH apos reset: estado=%0d ir_we=%b mem_oe=%b", state_o, ir_we_o, mem_oe_o);
        chk("state_o", state_o, 0); chk("ir_we_o", ir_we_o, 1); chk("mem_oe_o", mem_oe_o, 1);''')
    for instr, taken, note, steps in CONTROL_STEPS:
        lines.append('        // %s' % note)
        lines.append('        instr_i = 32\'h%08x; branch_taken_i = %d;' % (instr, taken))
        lines.append('        $display("--- %s (%08x)");' % (note, instr))
        for state, sigs in steps:
            lines.append('        @(negedge clk_i);')
            lines.append('        $display("   estado=%%0d reg_we=%%b pc_we=%%b mem_we=%%b halt=%%b illegal=%%b", '
                         'state_o, reg_we_o, pc_we_o, mem_we_o, halt_o, illegal_o);')
            lines.append('        chk("state_o", state_o, %d);' % state)
            for sig, val in sigs.items():
                lines.append('        chk("%s", %s, %d);' % (sig, sig, val))
    lines.append(footer('control_unit'))
    return '\n'.join(lines)


def core_tb():
    rom = '\n'.join('        rom[%d] = 32\'h%08x;  // %s' % (k, w, a) for k, (w, a) in enumerate(CORE_PROGRAM))
    halt_pc = 0x00400000 + 4 * (len(CORE_PROGRAM) - 1)
    return '''    reg clk_i, rst_i;
    wire [31:0] address_o, data_o, pc_dbg_o, wb_data_dbg_o;
    wire [31:0] data_i;
    wire oe_o, we_o, halt_o, illegal_o, wb_we_dbg_o;
    wire [3:0] bw_o, state_dbg_o;
    wire [4:0] wb_rd_dbg_o;
    rv32_core dut (.clk_i(clk_i), .rst_i(rst_i), .address_o(address_o), .data_o(data_o),
                   .data_i(data_i), .oe_o(oe_o), .we_o(we_o), .bw_o(bw_o), .pc_dbg_o(pc_dbg_o),
                   .state_dbg_o(state_dbg_o), .halt_o(halt_o), .illegal_o(illegal_o),
                   .wb_we_dbg_o(wb_we_dbg_o), .wb_rd_dbg_o(wb_rd_dbg_o), .wb_data_dbg_o(wb_data_dbg_o));
''' + CHECK_TASK + '''    // Memoria do teste: ROM combinacional em 0x00400000 e RAM sincrona em 0x10010000.
    reg [31:0] rom [0:15];
    reg [31:0] ram [0:15];
    reg [31:0] ram_q;
    integer k, ciclos;
    wire na_rom = (address_o[31:16] == 16'h0040);
    wire na_ram = (address_o[31:16] == 16'h1001);
    assign data_i = na_rom ? (oe_o ? rom[address_o[5:2]] : 32'd0) : ram_q;
    always @(posedge clk_i) begin
        if (we_o && na_ram) begin
            for (k = 0; k < 4; k = k + 1)
                if (bw_o[k]) ram[address_o[5:2]][k*8 +: 8] <= data_o[k*8 +: 8];
            $display("store: endereco %h dado %h bw %b", address_o, data_o, bw_o);
        end
        if (oe_o && na_ram) ram_q <= ram[address_o[5:2]];
    end
    initial begin
        for (k = 0; k < 16; k = k + 1) begin rom[k] = 32'h00000013; ram[k] = 32'd0; end
''' + rom + '''
    end
    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(0, testbench);
        erros = 0; testes = 0; ram_q = 0; ciclos = 0;
        rst_i = 1; repeat (2) @(negedge clk_i); rst_i = 0;
        while (halt_o !== 1'b1 && ciclos < 500) begin @(negedge clk_i); ciclos = ciclos + 1; end
        $display("ebreak apos %0d ciclos, pc=%h", ciclos, pc_dbg_o);
        $display("RAM: [0]=%h [1]=%h [2]=%h [3]=%h", ram[0], ram[1], ram[2], ram[3]);
        chk("halt_o", halt_o, 1); chk("illegal_o", illegal_o, 0);
        chk("pc_dbg_o", pc_dbg_o, 32'hHALT_PC);
        chk("ram[0] x3=5+7", ram[0], 32'd12);
        chk("ram[1] x4=5*7", ram[1], 32'd35);
        chk("ram[2] lw+1", ram[2], 32'd13);
        chk("ram[3] crcb", ram[3], 32'hCORE_CRC);
'''.replace('HALT_PC', '%08x' % halt_pc).replace('CORE_CRC', '%08x' % CORE_CRC) + footer('rv32_core')


# Official firmware on the SoC: end = same PC fetched twice; PASS = x4 written with 0.
FW_RUN = '''        rst_i = 1; repeat (2) @(negedge clk_i); rst_i = 0;
        ultimo = 32'hffffffff; preso = 0; ciclos = 0; instrucoes = 0;
        while (!preso && ciclos < 20000) begin
            @(negedge clk_i); ciclos = ciclos + 1;
            if (state == 4'd0) begin preso = (pc == ultimo); ultimo = pc; instrucoes = instrucoes + 1; end
        end
'''

SOC_TB = '''    reg clk_i, rst_i;
    wire [31:0] pc, wb_data;
    wire [3:0] state;
    wire [4:0] wb_rd;
    wire halt, illegal, wb_we;
    reg [31:0] x4, ultimo;
    reg x4_escrito, preso;
    integer ciclos, instrucoes;
    soc_top dut (.clk_i(clk_i), .rst_i(rst_i), .pc_dbg_o(pc), .state_dbg_o(state),
                 .halt_o(halt), .illegal_o(illegal),
                 .wb_we_dbg_o(wb_we), .wb_rd_dbg_o(wb_rd), .wb_data_dbg_o(wb_data));
''' + CHECK_TASK + '''    // x4 = resultado do firmware oficial (0 = PASS, ffffffff = FAIL)
    always @(posedge clk_i) begin
        if (rst_i) begin x4 <= 0; x4_escrito <= 0; end
        else if (wb_we && wb_rd == 5'd4) begin x4 <= wb_data; x4_escrito <= 1; end
    end
    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(1, testbench);
        $dumpvars(1, dut.u_core);
        erros = 0; testes = 0;
''' + FW_RUN + '''        $display("firmware oficial: fim em pc=%h apos %0d ciclos (%0d instrucoes); x4=%h",
                 pc, ciclos, instrucoes, x4);
        if (pc == 32'hPASS_PC) $display("laco final = all_good (PASS)");
        else if (pc == 32'hFAIL_PC) $display("laco final = _error (FAIL)");
        chk("chegou ao laco final", preso, 1);
        chk("pc no laco de PASS", pc, 32'hPASS_PC);
        chk("x4 escrito", x4_escrito, 1);
        chk("x4 = 0 (PASS)", x4, 32'h00000000);
        chk("dest_data[0]", dut.u_dmem.mem[4], 32'h11111111);
        chk("dest_data[2]", dut.u_dmem.mem[6], 32'h33333333);
'''.replace('PASS_PC', '%08x' % PASS_PC).replace('FAIL_PC', '%08x' % FAIL_PC) + footer('soc_top')

TOP_TB = '''    reg clk_i, rst_i;
    wire [3:0] led_o;
    integer ciclos;
    top dut (.clk_i(clk_i), .rst_i(rst_i), .led_o(led_o));
''' + CHECK_TASK + '''    initial clk_i = 0;
    always #5 clk_i = ~clk_i;
    initial begin
        $dumpfile("testbench.vcd");
        $dumpvars(1, testbench);
        $dumpvars(1, dut.u_system);
        erros = 0; testes = 0; ciclos = 0;
        rst_i = 1; repeat (2) @(negedge clk_i); rst_i = 0; #1;
        $display("executando: led_o=%b (esperado 1000)", led_o);
        chk("led_o executando", led_o, 4'b1000);
        while (dut.u_system.done_o !== 1'b1 && ciclos < 20000) begin
            @(negedge clk_i); ciclos = ciclos + 1;
        end
        $display("fim: pc=%h x4=%h ciclos=%0d led_o=%b (esperado 0011 = done + pass)",
                 dut.u_system.pc_o, dut.u_system.x4_o, dut.u_system.cycles_o, led_o);
        chk("done", dut.u_system.done_o, 1);
        chk("pass", dut.u_system.pass_o, 1);
        chk("fail", dut.u_system.fail_o, 0);
        chk("x4", dut.u_system.x4_o, 32'h00000000);
        chk("pc no laco de PASS", dut.u_system.pc_o, 32'hPASS_PC);
        chk("led_o", led_o, 4'b0011);
        repeat (20) @(negedge clk_i);
        chk("resultado retido", led_o, 4'b0011);
'''.replace('PASS_PC', '%08x' % PASS_PC) + footer('top')

CORE_MODULES = ['regfile', 'alu', 'imm_gen', 'branch_cmp', 'mult_unit', 'crc16_byte', 'crc_unit', 'lsu',
                'control_unit', 'rv32_core']
SOC_MODULES = CORE_MODULES + ['address_decoder', 'imem', 'dmem', 'soc_top']
BLOCKS = [  # (file, top module, circuit modules, testbench builder)
    ('01_alu', 'alu', ['alu'], None),
    ('02_imm_gen', 'imm_gen', ['imm_gen'], None),
    ('03_branch_cmp', 'branch_cmp', ['branch_cmp'], None),
    ('04_mult_unit', 'mult_unit', ['mult_unit'], None),
    ('05_crc_unit', 'crc_unit', ['crc16_byte', 'crc_unit'], None),
    ('06_lsu', 'lsu', ['lsu'], None),
    ('07_regfile', 'regfile', ['regfile'], lambda: REGFILE_TB),
    ('08_imem', 'imem', ['imem'], None),
    ('09_dmem', 'dmem', ['dmem'], lambda: DMEM_TB),
    ('10_address_decoder', 'address_decoder', ['address_decoder'], None),
    ('11_control_unit', 'control_unit', ['control_unit'], control_tb),
    ('12_rv32_core', 'rv32_core', CORE_MODULES, core_tb),
    ('13_soc_top', 'soc_top', SOC_MODULES, lambda: SOC_TB),
    ('14_top_fpga', 'top', SOC_MODULES + ['system'], lambda: TOP_TB),
]


def main():
    (OUT / 'hdl').mkdir(parents=True, exist_ok=True)
    (OUT / 'testbench').mkdir(parents=True, exist_ok=True)
    tables = {}
    for fname, top, mods, tb_builder in BLOCKS:
        if tb_builder:
            tb = tb_builder()
        else:
            tb, ins, outs, rows = comb_tb(top, VECTORS[top], MODELS[top])
            tables[top] = (ins, outs, rows)
        hdl = ('// ChampionCHIP - bloco %s: CIRCUITO. Cole este arquivo inteiro em design/hdl.v.\n'
               '// O testbench fica em testbench/%s_tb.v (aba Testbench - Beta).\n'
               '// Gerado por tools/build_chipinventor_blocks.py a partir de rtl/.\n'
               '`timescale 1ns/1ps\n\n%s\n') % (top, fname, circuit(mods))
        tb = ('// ChampionCHIP - bloco %s: TESTBENCH. Cole este arquivo inteiro na aba Testbench - Beta.\n'
              '// O circuito fica em hdl/%s.v (design/hdl.v).\n'
              '`timescale 1ns/1ps\n\nmodule testbench;\n%s') % (top, fname, tb)
        assert '`ifndef' not in tb and not re.search(r'^module (?!testbench)', tb, re.M)
        (OUT / 'hdl' / (fname + '.v')).write_text(hdl, encoding='utf-8', newline='\n')
        (OUT / 'testbench' / (fname + '_tb.v')).write_text(tb, encoding='utf-8', newline='\n')
        print(fname, len(hdl), len(tb))
    md = ['# Valores de teste por bloco', '',
          'Gerado por `tools/build_chipinventor_blocks.py`. Use para testar o bloco na Dynamic Simulation.', '']
    for top, (ins, outs, rows) in tables.items():
        md += ['## ' + top, '', '| # | ' + ' | '.join(n for _, _, n in ins) + ' | ' +
               ' | '.join(n for _, _, n in outs) + ' | caso |',
               '|' + '---|' * (len(ins) + len(outs) + 2)]
        for k, (vals, exp, note) in enumerate(rows, 1):
            md.append('| %d | %s | %s | %s |' % (k, ' | '.join('%x' % v for v in vals),
                                                 ' | '.join('**%x**' % exp[n] for _, _, n in outs), note))
        md.append('')
    (OUT / 'VALORES.md').write_text('\n'.join(md), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
