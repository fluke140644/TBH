#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dump.cs'ten belirli class'larin TUM metotlarini (isim + RVA) cikarir.
Geniş probe (wideHook) icin data/cube_methods.json uretir.

Kullanim: python tools/extract_methods.py
"""
import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUMP = ROOT / "dUMPER" / "dump.cs"
OUT = ROOT / "data" / "probe_methods.json"

# Hangi class'lar (header'da gecen tam ad) -> etiket
CLASSES = {
    "public static class vb.Cube ": "Cube",
    "public class vb.ue.uc ": "ItemInst",
    "public class vw ": "BoxState",          # jsx/q (server sonucu uygula)
    "public class LocalInventoryManager ": "Inv",
    "public static class wk ": "wk",         # envanter facade (gercek grant yolu burada)
}

RVA_RE = re.compile(r"RVA:\s*(0x[0-9A-Fa-f]+)")
# metot satiri: "... isim(...) { }" veya "...;" -> isim yakala (son identifier( oncesi)
METH_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\([^;{]*\)\s*(\{\s*\}|;)")
TYPE_DECL = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:public|private|internal|protected|sealed|"
                       r"abstract|partial|static|\s)*(?:class|struct|enum|interface)\s+\S+")


def class_span(lines, header):
    start = None
    for i, ln in enumerate(lines):
        if start is None:
            if ln.startswith(header):
                start = i
            continue
        if ln and not ln[0].isspace() and TYPE_DECL.match(ln):
            return start, i
    return (start, len(lines)) if start is not None else (None, None)


def main():
    lines = DUMP.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    seen_rva = set()
    for header, tag in CLASSES.items():
        s, e = class_span(lines, header)
        if s is None:
            print(f"[!] bulunamadi: {header}")
            continue
        cnt = 0
        for i in range(s, e):
            if "RVA:" not in lines[i]:
                continue
            m = RVA_RE.search(lines[i])
            if not m or m.group(1) == "-1":
                continue
            rva = m.group(1)
            # metot ismi bir alt satirda
            if i + 1 < e:
                mm = METH_RE.search(lines[i + 1])
                if mm:
                    name = mm.group(1)
                    if name in (".ctor", ".cctor"):
                        continue
                    key = rva
                    if key in seen_rva:
                        continue
                    seen_rva.add(key)
                    out.append({"tag": tag, "name": name, "rva": rva})
                    cnt += 1
        print(f"[+] {tag}: {cnt} metot")
    OUT.parent.mkdir(exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"[+] toplam {len(out)} -> {OUT}")


if __name__ == "__main__":
    main()
