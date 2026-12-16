"""Validate exported FPGA sources, existing ISA tests and FPGA mapping.

Example: py -3.10 tools/validate_fpga_project.py --tool-bin PATH --gowin
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / 'chipinventor/fpga_project/design'
OUT = ROOT / 'build/fpga_v3_validation'


def check_constraints(netlist, constraints_path):
    ports = set()
    for name, port in netlist['modules']['top']['ports'].items():
        if len(port['bits']) == 1:
            ports.add(name)
        else:
            ports.update(f'{name}[{i}]' for i in range(port.get('offset',0),
                         port.get('offset',0)+len(port['bits'])))
    constraints = constraints_path.read_text(encoding='utf-8')
    locations = re.findall(r'IO_LOC\s+"([^"]+)"\s+(\w+)\s*;', constraints)
    if set(name for name, pin in locations) != ports or len(locations) != len(ports):
        raise RuntimeError('CST IO_LOC ports do not match synthesized top ports')
    if len(set(pin for name, pin in locations)) != len(locations):
        raise RuntimeError('CST assigns the same location twice')
    return dict(locations)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tool-bin', type=Path)
    parser.add_argument('--gowin', action='store_true')
    args = parser.parse_args()
    env = os.environ.copy()
    if args.tool_bin:
        env['PATH'] = str(args.tool_bin) + os.pathsep + env['PATH']
    suffix = '.exe' if os.name == 'nt' else ''
    def tool(name):
        return str(args.tool_bin / (name + suffix)) if args.tool_bin else name
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}

    def run(name, command, cwd=ROOT):
        proc = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                              text=True, encoding='utf-8', errors='replace', timeout=300)
        log = proc.stdout + proc.stderr
        (OUT / (name + '.log')).write_text(log, encoding='utf-8')
        if proc.returncode:
            raise RuntimeError(name + ': ' + log[-3000:])
        return log

    def test(name, tb, sources, cwd=ROOT, dialect='-g2012', extra=()):
        binary = OUT / (name + '.vvp')
        run(name + '_compile', [tool('iverilog'), dialect, '-s', name,
            '-I' + str(ROOT/'rtl/core'), '-I' + str(ROOT/'tb/common'),
            '-I' + str(ROOT/'tb/isa'), '-I' + str(DESIGN), '-o', str(binary),
            *map(str, sources), str(tb)], cwd=cwd)
        log = run(name, [tool('vvp'), str(binary), *extra], cwd=cwd)
        if 'PASS' not in log or 'FAIL' in log or '[INVARIANT]' in log:
            raise RuntimeError(name + ': ' + log[-2000:])
        results[name] = 'PASS'
        print(name + ': PASS', flush=True)
        return binary

    for entry in ('hdl.v',):
        command = (f'read_verilog -I. {entry}; hierarchy -check -top top; '
                   'proc; opt; memory -nomap; opt; check -assert')
        run('yosys_' + entry, [tool('yosys'), '-Q', '-T', '-p', command], cwd=DESIGN)
        results['yosys_' + entry] = 'PASS'
        print(entry + ': Yosys PASS', flush=True)
    canonical = (DESIGN/'hdl.v').read_bytes()
    for copy in ('dist/hdl.v', 'dist/championchip_tudo_em_um.v',
                 'dist/championchip_fpga_v3/design/hdl.v'):
        if (ROOT/copy).read_bytes() != canonical:
            raise RuntimeError('A delivered hdl.v copy is stale: ' + copy)
    canonical_code = re.sub(rb'//[^\n]*|/\*.*?\*/', b'', canonical, flags=re.S)
    if re.search(rb'`include\b|\$readmem[hb]\b', canonical_code):
        raise RuntimeError('The main hdl.v must have no external source/firmware dependencies')
    with zipfile.ZipFile(ROOT/'dist/championchip_fpga_v3.zip') as bundle:
        if bundle.read('design/hdl.v') != canonical:
            raise RuntimeError('The packaged hdl.v differs from the canonical source')
        if 'design/rtl/top.v' in bundle.namelist():
            raise RuntimeError('The archive must not publish a second circuit source')
    with tempfile.TemporaryDirectory(prefix='championchip_single_') as isolated:
        isolated = Path(isolated)
        (isolated/'hdl.v').write_bytes(canonical)
        run('single_file_compile', [tool('iverilog'), '-g2005', '-s', 'testbench',
            '-o', 'simulation.vvp', 'hdl.v'], cwd=isolated)
        log = run('single_file_simulation', [tool('vvp'), 'simulation.vvp'], cwd=isolated)
        if '=== ChampionCHIP TESTBENCH: PASS ===' not in log or 'FAIL' in log:
            raise RuntimeError('Single-file firmware verification failed: ' + log)
        if not (isolated/'testbench.vcd').is_file():
            raise RuntimeError('Expected a waveform when the output is writable')
        blocked_vcd = isolated/'blocked_vcd'
        blocked_vcd.mkdir()
        (blocked_vcd/'testbench.vcd').mkdir()
        log = run('single_file_vcd_unavailable',
                  [tool('vvp'), str(isolated/'simulation.vvp')], cwd=blocked_vcd)
        if ('=== ChampionCHIP TESTBENCH: PASS ===' not in log or
                'VCD unavailable:' not in log or 'VCD Error:' in log or 'FAIL' in log):
            raise RuntimeError('VCD output failure must not block verification: ' + log)
        run('single_file_yosys', [tool('yosys'), '-Q', '-T', '-p',
            'read_verilog hdl.v; hierarchy -check -top top; proc; opt; '
            'memory -nomap; opt; check -assert'], cwd=isolated)
    results['single_file_isolated_and_packaged'] = 'PASS'
    print('Canonical hdl.v alone, simulation and Yosys: PASS', flush=True)
    library = DESIGN.parent/'local/rtl/top.v'
    test('tb_top', DESIGN.parent/'local/testbench/tb_top.v', [DESIGN/'hdl.v'],
         cwd=DESIGN, dialect='-g2005')
    test('tb_top', DESIGN.parent/'local/testbench/tb_top.v', [ROOT/'dist/championchip_fpga_v3_unico.v'],
         cwd=DESIGN, dialect='-g2005')
    results['standalone'] = 'PASS'

    # A real deployment may use LEDs with either polarity.
    low = (DESIGN.parent/'local/testbench/tb_top.v').read_text(encoding='utf-8')
    low = low.replace('module tb_top;', 'module tb_led_low;')
    low = low.replace('top dut (', "top #(.LED_ACTIVE_LOW(1'b1)) dut (")
    low = low.replace("led_o !== 4'b0011", "led_o !== 4'b1100")
    low_path = OUT/'tb_led_low.v'
    low_path.write_text(low, encoding='utf-8')
    test('tb_led_low', low_path, [DESIGN/'hdl.v'], cwd=DESIGN, dialect='-g2005')
    for path in sorted((ROOT/'tb/unit').glob('*.sv')) + sorted((ROOT/'tb/isa').glob('*.sv')):
        test(path.stem, path, [library])

    # Compare the FPGA multiplier directly to the original implementation.
    original = (ROOT/'rtl/core/mult_unit.sv').read_text(encoding='utf-8')
    original = original.replace('module mult_unit (', 'module mult_unit_reference (')
    reference = OUT/'mult_reference.sv'
    reference.write_text(original, encoding='utf-8')
    miter = OUT/'tb_mult_equivalence.sv'
    miter.write_text('''`timescale 1ns/1ps
module tb_mult_equivalence;
reg [31:0] a,b; reg [3:0] sel;
wire [31:0] actual, expected;
reg [31:0] edge_values[0:7];
integer i,j,k,seed;
mult_unit dut(.a_i(a),.b_i(b),.mult_sel_i(sel),.result_o(actual));
mult_unit_reference ref_dut(.a_i(a),.b_i(b),.mult_sel_i(sel),.result_o(expected));
initial begin
 edge_values[0]=0; edge_values[1]=1; edge_values[2]=32'hffffffff;
 edge_values[3]=32'h80000000; edge_values[4]=32'h7fffffff;
 edge_values[5]=32'h80000001; edge_values[6]=32'hffff0000; edge_values[7]=32'h0000ffff;
 for(i=0;i<8;i=i+1) for(j=0;j<8;j=j+1) for(k=0;k<16;k=k+1) begin
  a=edge_values[i];b=edge_values[j];sel=k;#1;
  if(actual !== expected) $fatal(1,"FAIL: multiplier edge a=%h b=%h op=%d",a,b,sel);
 end
 seed=12345;
 for(i=0;i<10000;i=i+1) begin
  a=$random(seed);b=$random(seed);
  for(k=0;k<4;k=k+1) begin
   sel=k;#1;
   if(actual !== expected) $fatal(1,"FAIL: multiplier random a=%h b=%h op=%d",a,b,sel);
  end
 end
 $display("PASS: FPGA multiplier agrees with original on 1024 edge/op cases and 40000 random/op cases");
 $finish;
end
endmodule
''', encoding='utf-8')
    test('tb_mult_equivalence', miter, [library, reference])

    # The FPGA bank resets validity instead of the data RAM. Compare the public
    # read/write/reset contract, including reads before/after the active edge.
    original = (ROOT/'rtl/core/regfile.sv').read_text(encoding='utf-8')
    ref_regfile = OUT/'regfile_reference.sv'
    ref_regfile.write_text(original.replace('module regfile (', 'module regfile_reference ('), encoding='utf-8')
    rf_tb = OUT/'tb_regfile_equivalence.sv'
    rf_tb.write_text('''`timescale 1ns/1ps
module tb_regfile_equivalence;
reg clk=0,rst=1,we=0;
reg [4:0] rs1=0,rs2=0,rd=0;
reg [31:0] wd=0;
wire [31:0] a1,a2,e1,e2;
integer i,seed;
always #5 clk=~clk;
regfile dut(.clk_i(clk),.rst_i(rst),.rs1_addr_i(rs1),.rs2_addr_i(rs2),
 .rd_addr_i(rd),.rd_wdata_i(wd),.rd_we_i(we),.rs1_rdata_o(a1),.rs2_rdata_o(a2));
regfile_reference ref_dut(.clk_i(clk),.rst_i(rst),.rs1_addr_i(rs1),.rs2_addr_i(rs2),
 .rd_addr_i(rd),.rd_wdata_i(wd),.rd_we_i(we),.rs1_rdata_o(e1),.rs2_rdata_o(e2));
initial begin
 repeat(2) @(negedge clk); seed=2468;
 for(i=0;i<10000;i=i+1) begin
  @(negedge clk);
  rst=($random(seed)%17==0); we=$random(seed)&1;
  rs1=$random(seed)&31; rs2=$random(seed)&31; rd=(i%8==0)?0:($random(seed)&31);wd=$random(seed);
  #1;if(a1 !== e1 || a2 !== e2) $fatal(1,"FAIL: regfile async read %d",i);
  @(posedge clk);#1;
  if(a1 !== e1 || a2 !== e2) $fatal(1,"FAIL: regfile write/reset %d",i);
 end
 $display("PASS: FPGA register bank agrees with original on 10000 cycles with repeated resets and x0 writes");
 $finish;
end
endmodule
''', encoding='utf-8')
    test('tb_regfile_equivalence', rf_tb, [library, ref_regfile])

    random_dir = OUT/'random'
    run('generate_random', [sys.executable, 'tools/iss/gen_random_program.py',
        '--seeds', *map(str, range(1,21)), '--n', '200', '--outdir', str(random_dir)])
    binary = OUT/'tb_random.vvp'
    run('random_compile', [tool('iverilog'), '-g2012', '-s', 'tb_random',
        '-Irtl/core', '-o', str(binary), str(library), 'tb/random/tb_random.sv'])
    for seed in range(1,21):
        # Icarus on Windows does not reliably decode non-ASCII absolute paths
        # received through plusargs. These paths are relative to cwd=ROOT.
        program = (random_dir / ('prog_' + str(seed) + '.hex')).relative_to(ROOT).as_posix()
        expected = (random_dir / ('expected_' + str(seed) + '.hex')).relative_to(ROOT).as_posix()
        log = run(f'random_{seed}', [tool('vvp'), str(binary),
            f'+PROG={program}', f'+EXP={expected}'])
        if ': PASS' not in log or 'FAIL' in log:
            raise RuntimeError(log)
    results['random_vs_ISS'] = '20/20 PASS'
    print('random vs ISS: 20/20 PASS', flush=True)

    if args.gowin:
        netlist = OUT/'gowin_gw1n.json'
        # This is a family resource estimate, without claiming a specific device.
        command = ('read_verilog -I. hdl.v; synth_gowin -top top -family gw1n '
                   f'-json "{netlist.as_posix()}"; check -assert; stat')
        run('gowin_synth', [tool('yosys'), '-Q', '-T', '-p', command], cwd=DESIGN)
        net = json.loads(netlist.read_text())
        check_constraints(net, DESIGN/'pinData/fpga_16040.cst')
        results['constraints_port_match'] = 'PASS'
        counts = Counter(cell['type'] for cell in net['modules']['top']['cells'].values())
        results['gowin_gw1n'] = {'status':'PASS', 'device':None, 'cells':dict(sorted(counts.items()))}
        print('Gowin GW1N mapping: PASS', flush=True)
        print(json.dumps(dict(sorted(counts.items()))), flush=True)

    (OUT/'summary.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print('Validation summary: ' + str(OUT/'summary.json'), flush=True)


if __name__ == '__main__':
    main()
