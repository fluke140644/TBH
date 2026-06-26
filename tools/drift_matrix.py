#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
drift_matrix.py -- olddumps/ icindeki TUM eski surum dump'larini (Il2CppInspector .hpp formati)
+ mevcut dUMPER/dump.cs'i tarayip her onemli hedefin SURUM SURUM nasil kaydigini cikarir.

Cikti: dUMPER/DRIFT_MATRIX.md  (hedef x surum -> obfuscate_isim@RVA  /  field offset)

Amac: yarinki patch oncesi "ne SABIT kalir, ne KAYAR" desenini kanitlamak.
- Imza her surumde tutuyorsa -> resolver guvenli.
- Offset/isim kayma gecmisi -> hangi hedefe ne kadar guveniriz.

NOT FORMAT FARKI:
  .hpp (eski): int32_t/int64_t/uint64_t/Il2CppString*, default param YOK, TypeDefIndex YOK,
               STRUCT field offsetleri +0x10 (boxed header pad) -- CLASS field'lari birebir.
  .cs  (guncel): int/long/ulong/string, '= False' default VAR, TypeDefIndex VAR.
Bu yuzden hpp ve cs icin AYRI imza setleri var; struct offsetleri normalize edilir (-0x10).
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / "olddumps"
CUR = ROOT / "dUMPER" / "dump.cs"
OUT = ROOT / "dUMPER" / "DRIFT_MATRIX.md"

RVA = re.compile(r"RVA:\s*(0x[0-9A-Fa-f]+)")


def load_versions():
    """[(etiket, asm_lines, actk_lines, format)] eski->yeni sirali."""
    vers = []
    if OLD.exists():
        for d in sorted(OLD.iterdir()):
            if not d.is_dir():
                continue
            asm = next(iter(d.glob("*Assembly-CSharp.dll.hpp")), None)
            actk = next(iter(d.glob("*ACTk.Runtime.dll.h*")), None)
            if asm:
                vers.append((d.name.replace("TBH ", ""),
                             asm.read_text(encoding="utf-8", errors="replace").splitlines(),
                             actk.read_text(encoding="utf-8", errors="replace").splitlines() if actk else [],
                             "hpp"))
    if CUR.exists():
        vers.append(("GUNCEL(.cs)", CUR.read_text(encoding="utf-8", errors="replace").splitlines(), None, "cs"))
    return vers


def class_span(lines, pat, fmt):
    p = re.compile(pat)
    if fmt == "hpp":
        hdr = re.compile(r"^\s*(class|struct)\s+\S")
    else:
        hdr = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:public|private|internal|protected|sealed|"
                         r"abstract|partial|static|\s)*(?:class|struct|enum|interface)\s+\S+")
    start = None
    for i, ln in enumerate(lines):
        if start is None:
            if p.search(ln):
                start = i
            continue
        if hdr.match(ln) and i > start:
            # hpp: ayni veya daha az girinti; cs: kolon-0
            if fmt == "cs" and (not ln or ln[0].isspace()):
                continue
            return start, i
    return (start, len(lines)) if start is not None else (None, None)


def find_methods(lines, sig, scope, fmt):
    """[(isim, rva)] - imzaya uyan tum metotlar."""
    s = re.compile(sig)
    rng = range(len(lines))
    if scope:
        a, b = class_span(lines, scope, fmt)
        if a is None:
            return None
        rng = range(a, b)
    out = []
    for i in rng:
        m = s.search(lines[i])
        if m:
            rm = RVA.search(lines[i])  # hpp: RVA ayni satirda
            rva = rm.group(1) if rm else None
            if rva is None:  # cs: RVA onceki satirlarda
                for j in range(i - 1, max(i - 4, -1), -1):
                    rm = RVA.search(lines[j])
                    if rm:
                        rva = rm.group(1)
                        break
            nm = m.group("n") if "n" in s.groupindex else "?"
            out.append((nm, rva or "?"))
    return out


def find_field(lines, scope, field, fmt, struct=False):
    a, b = class_span(lines, scope, fmt)
    if a is None:
        return None
    fp = re.compile(field)
    off = re.compile(r"//\s*(0x[0-9A-Fa-f]+)")
    for i in range(a, b):
        if fp.search(lines[i]):
            m = off.search(lines[i])
            if m:
                v = int(m.group(1), 16)
                if struct and fmt == "hpp":
                    v -= 0x10  # hpp struct boxed-header normalize
                return f"0x{v:X}"
    return None


# ======= HEDEF TANIMLARI (hpp ve cs ayri imza) =======
# Metotlar: (etiket, hpp_scope, hpp_sig, cs_scope, cs_sig)
#   isim yakalamak icin grup adi 'n'.
M = [
 ("Damage giris+kill (Hero, DamageInfo,bool)",
    r"class Hero : public Unit", r"void (?P<n>\w+)\(DamageInfo a, bool b\);",
    r"^public class Hero : Unit",  r"override void (?P<n>\w+)\(DamageInfo a, bool b"),
 ("Monster kill+update (Monster)",
    r"class Monster : public Unit", r"void (?P<n>\w+)\(DamageInfo a, bool b\);",
    r"^public class Monster : Unit", r"override void (?P<n>\w+)\(DamageInfo a, bool b ="),
 ("Trap hasar (float,Unit,EDamageType,Action)",
    None, r"void (?P<n>\w+)\(float a, Unit\* b, EDamageType c, Action\* d\);",
    None, r"void (?P<n>\w+)\(float a, Unit b, EDamageType c, Action d\)"),
 ("SPAWN AddItemResult(int,ulong,int,bool)",
    None, r"static AddItemResult (?P<n>\w+)\(int32_t a, uint64_t b, int32_t c, bool d\);",
    None, r"static AddItemResult (?P<n>\w+)\(int a, ulong b, int c = 1, bool d = False\)"),
 ("Item factory(ItemInfoData,ulong,bool)",
    None, r"static \S+ (?P<n>\w+)\(ItemInfoData\* a, uint64_t b, bool c\);",
    None, r"static va\.ud\.ub (?P<n>\w+)\(ItemInfoData a, ulong b, bool c = False\)"),
 ("Lookup ItemInfoData(int)",
    None, r"static ItemInfoData\* (?P<n>\w+)\(int32_t a\);",
    r"class va\.ud ", r"static ItemInfoData (?P<n>\w+)\(int a\)"),
 ("LIM.kno local-ekle(int,ulong)",
    r"class LocalInventoryManager", r"void (?P<n>\w+)\(int32_t a, uint64_t b\);",
    r"^public class LocalInventoryManager", r"void (?P<n>\w+)\(int a, ulong b\)"),
 ("InventoryItemData.CopyToObscured()",
    r"class InventoryItemData", r"void (?P<n>CopyToObscured)\(\);",
    r"^public class InventoryItemData", r"void (?P<n>CopyToObscured)\(\)"),
]

# ACTk codec (ayri dosya; cs'te ana dump'ta)
MA = [
 ("ObscuredInt DECODE op_Implicit(ObscuredInt)",
    r"(struct|class) ObscuredInt\b", r"static int32_t (?P<n>op_Implicit)\(ObscuredInt value\);",
    r"^public struct ObscuredInt ", r"static int (?P<n>op_Implicit)\(ObscuredInt value\)"),
 ("ObscuredFloat DECODE op_Implicit(ObscuredFloat)",
    r"(struct|class) ObscuredFloat\b", r"static float (?P<n>op_Implicit)\(ObscuredFloat value\);",
    r"^public struct ObscuredFloat ", r"static float (?P<n>op_Implicit)\(ObscuredFloat value\)"),
]

# Field offsetleri: (etiket, hpp_scope, hpp_field, cs_scope, cs_field, struct?)
F = [
 ("Unit.b_isHero", r"class Unit\b", r"bool b_isHero;", r"^public abstract class Unit :", r"\bb_isHero;", False),
 ("Unit.b_isLive(ObscuredBool)", r"class Unit\b", r"ObscuredBool b_isLive;", r"^public abstract class Unit :", r"ObscuredBool b_isLive;", False),
 ("Monster.MonsterType", r"class Monster : public Unit", r"EMonsterType MonsterType;", r"^public class Monster : Unit", r"\bMonsterType;", False),
 ("DamageInfo.OriginDamage(struct)", r"struct DamageInfo", r"float OriginDamage;", r"^public struct DamageInfo", r"\bOriginDamage;", True),
 ("DamageInfo.IsCritical(struct)", r"struct DamageInfo", r"bool IsCritical;", r"^public struct DamageInfo", r"\bIsCritical;", True),
 ("DamageInfo.HitEffects(struct)", r"struct DamageInfo", r"HitEffects;", r"^public struct DamageInfo", r"\bHitEffects;", True),
 ("InventoryItemData.itemId", r"class InventoryItemData", r"int32_t itemId;", r"^public class InventoryItemData", r"\bint itemId;", False),
 ("ItemInfoData.IsSteamItem", r"class ItemInfoData", r"bool IsSteamItem;", r"^public class ItemInfoData", r"\bIsSteamItem;", False),
]


def cell(matches):
    if matches is None:
        return "class YOK"
    if not matches:
        return "-"
    return " ".join(f"{n}@{r}" for n, r in matches[:4]) + (" +" if len(matches) > 4 else "")


def main():
    vers = load_versions()
    if not vers:
        sys.exit("surum bulunamadi (olddumps/ + dUMPER/dump.cs)")
    labels = [v[0] for v in vers]
    print(f"[*] {len(vers)} surum: {', '.join(labels)}")

    md = ["# TBH DRIFT MATRIX -- surum surum RVA/offset/isim kaymasi",
          f"\n> `python tools/drift_matrix.py`. Surumler: {', '.join(labels)}.",
          "> hpp(eski): isim@RVA, struct offset +0x10 normalize edildi. cs(guncel): son sutun.",
          "> Hucre: `obfuscate_isim@RVA`. Coklu = imzaya uyan tum adaylar (rename takibi).\n"]

    def table(title, rows, kind):
        md.append(f"\n## {title}")
        md.append("| Hedef | " + " | ".join(labels) + " |")
        md.append("|---" * (len(labels) + 1) + "|")
        print(f"\n=== {title} ===")
        for r in rows:
            label = r[0]
            cells = []
            for vlabel, lines, actk, fmt in vers:
                if kind == "M":
                    scope = r[1] if fmt == "hpp" else r[3]
                    sig = r[2] if fmt == "hpp" else r[4]
                    src = lines
                    cells.append(cell(find_methods(src, sig, scope, fmt)))
                elif kind == "MA":
                    scope = r[1] if fmt == "hpp" else r[3]
                    sig = r[2] if fmt == "hpp" else r[4]
                    src = (actk if fmt == "hpp" else lines)
                    src = src if src else []
                    cells.append(cell(find_methods(src, sig, scope, fmt)) if src else "dosya yok")
                else:  # F
                    scope = r[1] if fmt == "hpp" else r[3]
                    fld = r[2] if fmt == "hpp" else r[4]
                    off = find_field(lines, scope, fld, fmt, struct=r[5])
                    cells.append(off or "-")
            md.append(f"| {label} | " + " | ".join(cells) + " |")
            print(f"  {label:<42} | " + " | ".join(c[:22] for c in cells))

    table("1. METOTLAR (isim@RVA)", M, "M")
    table("2. ANTI-CHEAT CODEC (ACTk.Runtime, ayri dosya)", MA, "MA")
    table("3. FIELD OFFSETLERI (struct = +0x10 normalize)", F, "F")

    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"\n[+] matris: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
