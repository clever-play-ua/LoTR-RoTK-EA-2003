"""Assemble textpatch.asm into rotk/textpatch.json (needs `pip install keystone-engine`).

Only people changing the assembly need this; the result is committed.
"""
import json
import os
import re
import struct

import keystone

HERE = os.path.dirname(os.path.abspath(__file__))
SECTION_VA = 0x9C7000  # first free address after the last section of ROTK.exe
HOOKS = {  # address: (label, original bytes)
    0x49B856: ("hook_load", "8954be0c8b55fc"),
    0x49C136: ("hook_measure", "0fb6c08b44860c"),
    0x49C7E2: ("hook_line", "8a0784c00f84e8000000"),
    0x49C7F0: ("hook_draw", "0fb6c88b7c8d0c"),
    0x49C961: ("hook_wrap", "8a033c2088442424"),
    0x49CA78: ("hook_split", "f6c4417b0e"),
    0x49CB60: ("hook_skip", "3c2074043c0a7508"),
    0x4A6170: ("hook_select", "8b0db8e75b00"),
    0x49CCB7: ("hook_round", "0fb715249c5600"),
    0x49BCA3: ("hook_strikes", "8b8638040000"),
    0x4AE92C: ("hook_texture", "0fb748048b10"),
    0x4F2EEA: ("hook_combos", "e861fcffff"),
    0x4E5811: ("hook_title", "8b0c8570d85600"),
    0x4E1546: ("hook_ring", "5057ffd683c408"),
    0x4E34D8: ("hook_ring2", "57ffd68ad8"),
    0x4DFC94: ("hook_header", "837f340466c747160000"),
    0x4F9D94: ("hook_effect", "894c241489542418"),
}
LAYOUT = {"LANGS": 0, "MAIN": 0x78, "SETS": 0x80, "BUF": 0x100, "MASK": 0x900, "SCALEX": 0x904, "SCALEY": 0x908, "TMP": 0x90C,
          "SLOT": 0x914, "TITLE": 0x918, "STRIKES": 0x920,
          "RING": 0xF0, "ROTKFIX": 0xF4}
CODE = 0x9A0
# 0x4E4920 scales subtitles by the height of the letter M, which is a whole number of pixels and
# so gives a slightly different size on every screen.  In font 0 they get the fixed scale 0.792
# instead; the game multiplies it by 0.9, and font.py has pictures for exactly that size.
SUBTITLE_SCALE = """
    mov edx, dword ptr [0x56d628]
    mov eax, dword ptr [ecx + 0x828]
    test eax, eax
    jnz other
    mov dword ptr [ecx + 0x82c], 0x3f4ac083
    ret
other:
    mov eax, dword ptr [edx + eax*4 + 0xc]
    mov dword ptr [ecx + 0x82c], 0x3f800000
    test eax, eax
    je end
    mov eax, dword ptr [eax + 0x140]
    test eax, eax
    je end
    fld dword ptr [0x53eaa0]
    fdiv dword ptr [eax + 4]
    fmul dword ptr [0x53ea9c]
    fstp dword ptr [ecx + 0x82c]
end:
    ret
"""


def _patches(at):
    """Changes in place: (address, original bytes, new bytes)."""
    def address(name):
        return struct.pack("<I", at[name]).hex()
    subtitles = bytes(keystone.Ks(keystone.KS_ARCH_X86, keystone.KS_MODE_32).asm(SUBTITLE_SCALE, 0x4E4920)[0])
    assert len(subtitles) <= 0x50, len(subtitles)
    return [
        (0x4E4920, "8b1528d656008b8128080000", subtitles.ljust(0x50, b"\x90").hex()),
        (0x4A61B0, "a1fc245c00c1", "a1" + address("MASK") + "c3"),
        (0x4A61C0, "a1fc245c00c1e0", "d905" + address("SCALEX") + "c3"),
        (0x4A61D0, "a1fc245c00c1e0", "d905" + address("SCALEY") + "c3"),
        # the font slot is the low digit of the resource id, all other bits select sets
        (0x4DF4AE, "81e30fffffff", "81e30f000000"),
        (0x4DF506, "81e30fffffff", "81e30f000000"),
        # character advance 0..255 instead of -128..127 (no font has negative ones)
        (0x49B9FA, "0fbe540a08", "0fb6540a08"),
    ]


def build(section_va):
    at, code_va = {k: section_va + v for k, v in LAYOUT.items()}, section_va + CODE
    src = open(os.path.join(HERE, "textpatch.asm"), encoding="utf8").read()
    lines = [l.split(";")[0].strip() for l in src.splitlines()]
    text = "\n".join(l for l in lines if l)
    text = re.sub(r"\b(%s)\b" % "|".join(at), lambda m: hex(at[m[1]]), text)
    # the hook addresses are read back from a table assembled after the code
    text += "\n" + "\n".join(f".long {label}" for label, _ in HOOKS.values())
    ks = keystone.Ks(keystone.KS_ARCH_X86, keystone.KS_MODE_32)
    code = bytes(ks.asm(text, code_va)[0])
    targets = struct.unpack(f"<{len(HOOKS)}I", code[-4 * len(HOOKS):])
    code = code[:-4 * len(HOOKS)]
    hooks = [{"va": va, "target": t, "original": orig} for (va, (_, orig)), t in zip(HOOKS.items(), targets)]
    patches = [{"va": va, "original": old, "new": new} for va, old, new in _patches(at)]
    return {"section_va": section_va, "langs": LAYOUT["LANGS"], "sets": LAYOUT["SETS"],
            "strikes": LAYOUT["STRIKES"], "title": LAYOUT["TITLE"], "main": LAYOUT["MAIN"], "rotkfix": LAYOUT["ROTKFIX"],
            "code_at": CODE, "code": code.hex(), "hooks": hooks, "patches": patches}


if __name__ == "__main__":
    result = build(SECTION_VA)
    out = os.path.join(HERE, "..", "rotk", "textpatch.json")
    with open(out, "w", newline="\n") as f:
        json.dump(result, f, indent=1)
    print("code bytes:", len(result["code"]) // 2, [hex(h["target"]) for h in result["hooks"]])
