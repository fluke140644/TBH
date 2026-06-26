#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  build.py  --  DEV ONLY (DAGITMA!)
#  src/*.js  ->  hooks/*.enc   (AES-256-GCM ile sifreler)
#
#  Kullanim:
#    1) src/ icindeki hook kaynaklarini duzenle (yeni dump offsetleri vb.)
#    2) python.exe build.py          (veya RUN-BUILD.bat)
#    3) hooks/ icine sifreli .enc dosyalari yazilir
#    4) build_panel.bat ile exe'yi derle (PyInstaller)
#
#  ONEMLI: src/ ve build.py'yi ASLA dagitma. Sadece derlenen exe paylasilir.
# =============================================================================
import os
import sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# --- Sifreleme anahtari (panel.py ile AYNI anahtari uretir) ------------------
#  Anahtar XOR-maskeli iki parcadan yeniden kurulur (kaynakta duz durmaz).
_MASK   = bytes.fromhex("b0ad60d78313efa4bf1a8f172c526a832196e51fd40e212d66524ffe686426c3")
_MASKED = bytes.fromhex("6a613bcf906f59c1473922706a1f8ae0658912b612b17c67ef15093d1a6532ad")
KEY = bytes(a ^ b for a, b in zip(_MASK, _MASKED))   # 32 byte AES-256 key

BASE  = os.path.dirname(os.path.abspath(__file__))
SRC   = os.path.join(BASE, "src")
HOOKS = os.path.join(BASE, "hooks")

HOOK_FILES = [
    "agent.js",          # birlesik panel agent (panel.py bunu yukler)
    "damage_hook.js",    # legacy ayri scriptler
    "speed_hook.js",
    "monster_kill.js",
]


def encrypt(plaintext: bytes) -> bytes:
    """nonce(12) || ciphertext || tag(16)"""
    nonce = os.urandom(12)
    ct = AESGCM(KEY).encrypt(nonce, plaintext, None)
    return nonce + ct


def main() -> int:
    if not os.path.isdir(HOOKS):
        os.makedirs(HOOKS)

    ok = 0
    for name in HOOK_FILES:
        src_path = os.path.join(SRC, name)
        if not os.path.isfile(src_path):
            print(f"[ATLANDI] src/{name} bulunamadi")
            continue
        with open(src_path, "rb") as f:
            data = f.read()
        enc = encrypt(data)
        out_path = os.path.join(HOOKS, name.replace(".js", ".enc"))
        with open(out_path, "wb") as f:
            f.write(enc)
        print(f"[OK] hooks/{os.path.basename(out_path)}  ({len(data)} -> {len(enc)} byte)")
        ok += 1

    print(f"\nSifreleme tamamlandi: {ok}/{len(HOOK_FILES)} dosya.")
    print("Simdi build_panel.bat (PyInstaller) ile exe'yi derleyebilirsin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
