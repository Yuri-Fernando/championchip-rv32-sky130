"""Síntese lógica do rv32_core com Yosys e resumo das células.

Gera em docs/evidence/synthesis/:
  yosys_stat.txt            saída do `stat` (células genéricas por módulo)
  netlist_cells.csv         células SKY130 da netlist final (run_fase2), por função
  sintese_resumo.png        figura: células por módulo (Yosys) + células da netlist final

Uso: py -3.10 tools/synth_stats.py
Requer: yowasp-yosys (pip), matplotlib.
"""
import collections
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/evidence/synthesis"
NETLIST = ROOT / "docs/evidence/openlane/run_fase2/rv32_core.nl.v"
SRC = ["regfile", "alu", "imm_gen", "branch_cmp", "mult_unit", "crc_unit", "lsu", "control_unit", "rv32_core"]


def run_yosys():
    yosys = shutil.which("yowasp-yosys") or shutil.which("yosys")
    if not yosys:
        cand = Path(sys.executable).parent / "Scripts" / "yowasp-yosys.exe"
        yosys = str(cand) if cand.exists() else None
    if not yosys:
        sys.exit("yosys não encontrado (pip install yowasp-yosys)")
    files = " ".join(f"rtl/core/{m}.sv" for m in SRC)
    stat = (OUT / "yosys_stat.txt").relative_to(ROOT).as_posix()
    cmd = f"read_verilog -sv -Irtl/core {files}; synth -top rv32_core; tee -o {stat} stat"
    subprocess.run([yosys, "-q", "-p", cmd], cwd=ROOT, check=True)


def parse_hierarchy():
    txt = (OUT / "yosys_stat.txt").read_text()
    block = txt.split("=== design hierarchy ===")[1]
    mods = {}
    for m, n in re.findall(r"^\s+(\d+)\s+(\w+)\s*$", block.split("wires")[0], re.M):
        mods[n] = int(m)
    total = mods.pop("rv32_core")
    return mods, total


def netlist_cells():
    if not NETLIST.exists():
        return None
    t = NETLIST.read_text()
    c = collections.Counter()
    for cell in re.findall(r"^\s*sky130_fd_sc_hd__(\w+?)(?:_\d+)?\s", t, re.M):
        c[cell] += 1
    with open(OUT / "netlist_cells.csv", "w") as f:
        f.write("celula,quantidade\n")
        for k, v in c.most_common():
            f.write(f"{k},{v}\n")
    return c


def plot(mods, total, cells):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=150, gridspec_kw={"width_ratios": [1, 1.15]})
    names = sorted(mods, key=mods.get)
    ax = axes[0]
    ax.barh(names, [mods[n] for n in names], color="#2a78d6")
    for i, n in enumerate(names):
        ax.text(mods[n], i, f" {mods[n]:,}".replace(",", "."), va="center", fontsize=8)
    ax.set_xscale("log")
    ax.set_title(f"Síntese lógica (Yosys): {total:,} células genéricas".replace(",", "."), fontsize=11)
    ax.set_xlabel("células (escala log)")
    ax.spines[["top", "right"]].set_visible(False)
    if cells:
        phys = {"decap", "fill", "tapvpwrvgnd"}
        logic = collections.Counter({k: v for k, v in cells.items() if k not in phys})
        top = logic.most_common(14)
        ax = axes[1]
        lab = [k for k, _ in top][::-1]
        val = [v for _, v in top][::-1]
        ax.barh(lab, val, color="#0a7a0a")
        for i, v in enumerate(val):
            ax.text(v, i, f" {v:,}".replace(",", "."), va="center", fontsize=8)
        nflop = sum(v for k, v in logic.items() if k.startswith(("dfxtp", "dfrtp", "dfstp", "edfxtp", "sdf")))
        ax.set_title(f"Netlist final SKY130 (run_fase2): {sum(logic.values()):,} células lógicas, "
                     f"{nflop:,} flip-flops".replace(",", "."), fontsize=11)
        ax.set_xlabel("instâncias (sem decap, fill e tap)")
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "sintese_resumo.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if "--sem-yosys" not in sys.argv:
        run_yosys()
    mods, total = parse_hierarchy()
    plot(mods, total, netlist_cells())
    print("total Yosys:", total, mods)


if __name__ == "__main__":
    main()
