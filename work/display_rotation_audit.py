import sys
from pathlib import Path

sys.path.insert(0, "work/analysis_deps")
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from capstone.arm import ARM_OP_IMM

blob = Path("work/vela_ap.bin").read_bytes()
base = 0x0C100000
target = base + 0x42694
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
md.detail = True
calls = []
for off in range(0, len(blob) - 4, 2):
    ins = next(md.disasm(blob[off:off + 4], (base + off) | 1, count=1), None)
    if not ins or not ins.mnemonic.startswith("bl"):
        continue
    targets = [op.imm for op in ins.operands if op.type == ARM_OP_IMM]
    if targets and targets[0] == target:
        calls.append((off, ins.mnemonic, ins.op_str))

print("calls to lv_disp_drv_init candidate:", calls)
print("candidate init disassembly:")
for off in range(0x42680, 0x426D0, 2):
    ins = next(md.disasm(blob[off:off + 4], (base + off) | 1, count=1), None)
    if ins:
        print(f"{off:06x}: {ins.mnemonic:8} {ins.op_str}")

print("candidate bitfield words:")
for value in (0x4108, 0x4128, 0x412C):
    needle = value.to_bytes(4, "little")
    occ = []
    pos = 0
    while True:
        pos = blob.find(needle, pos)
        if pos < 0:
            break
        occ.append(pos)
        pos += 1
    print(hex(value), occ[:100], "count", len(occ))
