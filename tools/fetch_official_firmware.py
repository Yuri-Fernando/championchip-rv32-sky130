"""Fetch the official Stage 2 validation firmware and convert it to a hex image.

The firmware source is marked confidential by its owner, so it is downloaded
into firmware/official/ (ignored by git) instead of being committed here.

Example: py -3.10 tools/fetch_official_firmware.py
"""
from pathlib import Path
import hashlib
import json
import re
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'firmware/official'
REPO = 'championchip-experience-community/CCX_Brasil_Edition_Firmware_Stage_2'
COMMIT = 'edc7d5990d2185942081ee8a6899aa603cc91569'
# remote name -> local name (README.md here belongs to this project)
FILES = {'firmware.s': 'firmware.s', 'firmware.txt': 'firmware.txt', 'README.md': 'README_oficial.md'}
IMEM_BASE = 0x0040_0000

# Facts read from firmware.s and checked against firmware.txt by parse_words().
PASS_PC = 0x0040_03EC   # `j .` after `li x4, 0`
FAIL_PC = 0x0040_03F4   # `j .` after `li x4, -1`


def parse_words(text):
    pairs = re.findall(r"32'h([0-9A-Fa-f]{8}):\s*r_Instruction\s*=\s*32'h([0-9A-Fa-f]{8});", text)
    words = {int(a, 16): int(v, 16) for a, v in pairs}
    addresses = sorted(words)
    expected = list(range(IMEM_BASE, IMEM_BASE + 4 * len(words), 4))
    if addresses != expected:
        raise ValueError('firmware.txt is not one contiguous image starting at 0x00400000')
    image = [words[a] for a in addresses]
    for pc in (PASS_PC, FAIL_PC):
        if image[(pc - IMEM_BASE) // 4] != 0x0000006F:  # jal x0, 0
            raise ValueError(f'expected `j .` at 0x{pc:08x}')
    return image


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    digests = {}
    for name, local in FILES.items():
        url = f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/{name}'
        data = urllib.request.urlopen(url, timeout=60).read()
        (OUT / local).write_bytes(data)
        digests[name] = hashlib.sha256(data).hexdigest()
    image = parse_words((OUT / 'firmware.txt').read_text(encoding='utf-8'))
    (OUT / 'firmware.hex').write_text(''.join(f'{w:08x}\n' for w in image), encoding='ascii')
    source = {'repository': f'https://github.com/{REPO}', 'commit': COMMIT, 'sha256': digests,
              'words': len(image), 'pass_pc': f'0x{PASS_PC:08x}', 'fail_pc': f'0x{FAIL_PC:08x}'}
    (OUT / 'SOURCE.json').write_text(json.dumps(source, indent=2) + '\n', encoding='utf-8')
    print(f'{len(image)} words -> {OUT / "firmware.hex"}')


if __name__ == '__main__':
    main()
