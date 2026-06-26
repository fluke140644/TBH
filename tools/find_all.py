#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
find_all.py -- PROJENIN dump'a bagimli HER onemli seyini tek manifest'te tanimlar ve
mevcut dump.cs icinde BULUR. Cikti: konsol tablosu + dUMPER/MANIFEST.md raporu.

Kullanim:
    python tools/find_all.py                 # bul + MANIFEST.md yaz
    python tools/find_all.py --dump path     # baska dump

resolve_offsets.py CEKIRDEK trainer hedeflerini --write ile JS'e yazar; bu script ise
TUM projenin (cekirdek + derin kazi: anti-cheat codec, save semasi, para, managerlar,
spawn bayraklari, struct field'lari) tam envanterini bulur/dogrular. Yazma YAPMAZ (rapor).

Bulma felsefesi (resolve_offsets ile ayni): ISIMDEN DEGIL, class hiyerarsisi + imza ile.
Obfuscate isimler patch'te kayar; TDI/namespace/kalitim/imza/field-adi kalir.
"""
import argparse, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DUMP = ROOT / "dUMPER" / "dump.cs"
OUT = ROOT / "dUMPER" / "MANIFEST.md"

RVA_RE = re.compile(r"RVA:\s*(0x[0-9A-Fa-f]+)")
TYPE_DECL_RE = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:public|private|internal|protected|sealed|"
                          r"abstract|partial|static|\s)*(?:class|struct|enum|interface)\s+\S+")


def class_span(lines, pat):
    p = re.compile(pat); start = None
    for i, ln in enumerate(lines):
        if start is None:
            if p.search(ln): start = i
            continue
        if ln and not ln[0].isspace() and TYPE_DECL_RE.match(ln):
            return start, i
    return (start, len(lines)) if start is not None else (None, None)


def find_rvas(lines, sig, scope=None):
    s = re.compile(sig)
    rng = range(len(lines))
    if scope:
        a, b = class_span(lines, scope)
        if a is None: return None
        rng = range(a, b)
    out = []
    for i in rng:
        if s.search(lines[i]):
            for j in range(i - 1, max(i - 4, -1), -1):
                if "RVA:" in lines[j]:
                    m = RVA_RE.search(lines[j])
                    if m and m.group(1) != "-1": out.append(m.group(1))
                    break
    return out


def find_field(lines, scope, field):
    a, b = class_span(lines, scope)
    if a is None: return None
    fp = re.compile(field); off = re.compile(r"//\s*(0x[0-9A-Fa-f]+)\s*$")
    for i in range(a, b):
        if fp.search(lines[i]):
            m = off.search(lines[i].rstrip())
            if m: return m.group(1)
    return None


def find_tdi(lines, header):
    p = re.compile(header)
    for i, l in enumerate(lines):
        if p.search(l):
            m = re.search(r"TypeDefIndex:\s*(\d+)", l)
            return (m.group(1) if m else "?"), i + 1
    return None, None


# ===================== TAM PROJE MANIFESTI =====================
# (kategori, [ (etiket, tip, *args) ])
#   tip 'M' : metot  -> (etiket,'M', scope|None, imza, match_idx)
#   tip 'F' : field  -> (etiket,'F', scope, field_regex)
#   tip 'C' : class  -> (etiket,'C', header_regex)              [TDI dogrula]
#   tip 'X' : il2cpp export (RVA yok, runtime) -> (etiket,'X', export_adi)
MANIFEST = {
"1. SAVAS / GODMODE": [
 ("Unit.edg(DamageInfo,bool) ortak hasar", 'M', r"^public class Hero : Unit", r"override void \w+\(DamageInfo a, bool b\)\s*\{", 0),
 ("bl.trap edb(float,Unit,EDamageType,Action)", 'M', r"^public class bl :", r"\w+\(float a, Unit b, EDamageType c, Action d\)", 0),
 ("pc.grr(float,Unit) hero HP son kapi (:pg)", 'M', r"^public class pc : pg", r"override void \w+\(float a, Unit b\)", 0),
 ("Monster.gpx(DamageInfo,bool=False) oldurucu", 'M', r"^public class Monster : Unit", r"override void \w+\(DamageInfo a, bool b = ", 0),
 ("Monster.Update() savas ana-thread", 'M', r"^public class Monster : Unit", r"\bvoid Update\(\)", 0),
],
"2. HIZ / THREAD": [
 ("Time.set_timeScale(float)", 'M', None, r"static void set_timeScale\(float", 0),
 ("Time.get_timeScale()", 'M', None, r"static float get_timeScale\(", 0),
 ("InputManager.Update() pump", 'M', r"^public class InputManager", r"\bvoid Update\(\)", 0),
],
"3. ITEM SPAWN (ANA YONTEM)": [
 ("va.ud AddItemResult X(int,ulong,int=1,bool=False) #0", 'M', None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)", 0),
 ("va.ud AddItemResult X(...) #1", 'M', None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)", 1),
 ("va.ud lookup ItemInfoData X(int)", 'M', r"class uz\.uc ", r"static ItemInfoData \w+\(int a\)", 0),
],
"4. CRAFT / SENTEZ SWAP": [
 ("va.Cube recipe exec UniTaskVoid X()", 'M', r"^public static class \w+\.Cube\b", r"static UniTaskVoid \w+\(\)", 0),
 ("va.Cube synth tip X(EItemSynthesisType)", 'M', r"^public static class \w+\.Cube\b", r"void \w+\(EItemSynthesisType [a-z]\)", 0),
 ("va.Cube craft tip X(EItemCraftingType)", 'M', r"^public static class \w+\.Cube\b", r"void \w+\(EItemCraftingType [a-z]\)", 0),
 ("va.ud factory X(ItemInfoData,ulong,bool=False) #0", 'M', None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)", 0),
 ("va.ud factory #1", 'M', None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)", 1),
 ("va.ud factory #2", 'M', None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)", 2),
],
"5. LOCAL INVENTORY (phantom-referans)": [
 ("LocalInventoryManager.kne() singleton", 'M', r"^public class LocalInventoryManager", r"static LocalInventoryManager \w+\(\)", 0),
 ("LIM.kno(int,ulong) local ekle", 'M', r"^public class LocalInventoryManager", r"void \w+\(int a, ulong b\)", 0),
 ("LIM.knj(int) adet", 'M', r"^public class LocalInventoryManager", r"\bint \w+\(int a\)", 0),
],
"6. INVENTORY FACADE wm (server-backed)": [
 ("wm.jvu(InventoryItemData) tek apply", 'M', r"^public static class wk ", r"static void \w+\(InventoryItemData a\)", 0),
 ("wm.X(InventoryItemData[]) dizi apply #0", 'M', r"^public static class wk ", r"static void \w+\(InventoryItemData\[\] a\)", 0),
 ("wm.X(int,ulong) direct #0", 'M', r"^public static class wk ", r"static void \w+\(int a, ulong b\)", 0),
 ("wm.X(int)->InventoryItemData getter", 'M', r"^public static class wk ", r"static InventoryItemData \w+\(int a\)", 0),
],
"7. InventoryItemData kurma": [
 ("InventoryItemData..ctor()", 'M', r"^public class InventoryItemData", r"void \.ctor\(\)", 0),
 ("InventoryItemData.CopyToObscured()", 'M', r"^public class InventoryItemData", r"void CopyToObscured\(\)", 0),
],
"8. ANTI-CHEAT CODEC (ACTk) - HP/stat/gold oku-yaz": [
 ("ObscuredInt.op_Implicit(int) ENCODE", 'M', r"^public struct ObscuredInt ", r"static ObscuredInt op_Implicit\(int value\)", 0),
 ("ObscuredInt.op_Implicit(ObscuredInt) DECODE", 'M', r"^public struct ObscuredInt ", r"static int op_Implicit\(ObscuredInt value\)", 0),
 ("ObscuredFloat.op_Implicit(float) ENCODE", 'M', r"^public struct ObscuredFloat ", r"static ObscuredFloat op_Implicit\(float value\)", 0),
 ("ObscuredFloat.op_Implicit(ObscuredFloat) DECODE", 'M', r"^public struct ObscuredFloat ", r"static float op_Implicit\(ObscuredFloat value\)", 0),
 ("ObscuredLong.op_Implicit(long) ENCODE", 'M', r"^public struct ObscuredLong ", r"static ObscuredLong op_Implicit\(long value\)", 0),
 ("ObscuredLong.op_Implicit(ObscuredLong) DECODE", 'M', r"^public struct ObscuredLong ", r"static long op_Implicit\(ObscuredLong value\)", 0),
],
"9. SPAWN / STAGE KONTROL": [
 ("MonsterSpawnManager (TDI)", 'C', r"^public class MonsterSpawnManager"),
 ("StageManager (TDI)", 'C', r"^public class StageManager"),
],
}

# Field offsetleri (struct layout - patch'te kayabilir)
FIELDS = [
 ("Unit.b_isHero", r"^public abstract class Unit :", r"\bb_isHero;"),
 ("Unit.UnitHealthController", r"^public abstract class Unit :", r"\bUnitHealthController;"),
 ("Unit.b_isLive(ObscuredBool)", r"^public abstract class Unit :", r"ObscuredBool b_isLive;"),
 ("DamageInfo.OriginDamage", r"^public struct DamageInfo", r"\bOriginDamage;"),
 ("DamageInfo.IsCritical", r"^public struct DamageInfo", r"\bIsCritical;"),
 ("DamageInfo.HitEffects", r"^public struct DamageInfo", r"\bHitEffects;"),
 ("Monster.MonsterType", r"^public class Monster : Unit", r"\bMonsterType;"),
 ("ItemInfoData.ItemKey", r"^public class ItemInfoData", r"\bItemKey;"),
 ("ItemInfoData.GRADE", r"^public class ItemInfoData", r"EGradeType GRADE;"),
 ("ItemInfoData.IsSteamItem", r"^public class ItemInfoData", r"\bIsSteamItem;"),
 ("ItemInfoData.IsCanExchangeMarketable", r"^public class ItemInfoData", r"\bIsCanExchangeMarketable;"),
 ("InventoryItemData.itemKey(str)", r"^public class InventoryItemData", r"string itemKey;"),
 ("InventoryItemData.itemId", r"^public class InventoryItemData", r"\bint itemId;"),
 ("LIM.dict(int,dict)", r"^public class LocalInventoryManager", r"Dictionary<int, Dictionary<ulong, ItemInfoData>>"),
 ("MonsterSpawnManager.MonsterList", r"^public class MonsterSpawnManager", r"List<Unit> MonsterList;"),
 ("MonsterSpawnManager.IsForceEnterBossWave", r"^public class MonsterSpawnManager", r"\bIsForceEnterBossWave;"),
 ("StageManager.HeroList", r"^public class StageManager", r"Hero\[\] HeroList;"),
 ("ObscuredInt.hiddenValue", r"^public struct ObscuredInt ", r"\bhiddenValue;"),
 ("ObscuredInt.currentCryptoKey", r"^public struct ObscuredInt ", r"\bcurrentCryptoKey;"),
 ("ObscuredFloat.hiddenValue", r"^public struct ObscuredFloat ", r"\bhiddenValue;"),
]

# Save semasi class'lari (TDI + var-yok)
SAVE_CLASSES = [
 ("PlayerSaveData (kok)", r"^public class PlayerSaveData\b"),
 ("AccountSaveData", r"^public class AccountSaveData\b"),
 ("CurrencySaveData", r"^public class CurrencySaveData\b"),
 ("CurrencyInfoData", r"^public class CurrencyInfoData\b"),
 ("HeroSaveData", r"^public class HeroSaveData\b"),
 ("AttributeSaveData", r"^public class AttributeSaveData\b"),
 ("InventorySaveData", r"^public class InventorySaveData\b"),
 ("StashSaveData", r"^public class StashSaveData\b"),
 ("TradingStashSaveData", r"^public class TradingStashSaveData\b"),
 ("ItemSaveData", r"^public class ItemSaveData\b"),
 ("AggregateSaveData", r"^public class AggregateSaveData\b"),
 ("PetSaveData", r"^public class PetSaveData\b"),
 ("RuneSaveData", r"^public class RuneSaveData\b"),
 ("CubeLevelSaveData", r"^public class CubeLevelSaveData\b"),
]

# IL2CPP exportlari (RVA degil; runtime API. patch'te DEGISMEZ)
EXPORTS = ["il2cpp_domain_get","il2cpp_thread_attach","il2cpp_class_from_name","il2cpp_object_new",
           "il2cpp_string_new","il2cpp_class_get_static_field_data","il2cpp_array_new",
           "il2cpp_domain_get_assemblies","il2cpp_assembly_get_image"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", default=str(DEFAULT_DUMP))
    a = ap.parse_args()
    dp = Path(a.dump)
    if not dp.exists(): sys.exit(f"dump yok: {dp}")
    lines = dp.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"[*] dump: {dp}  ({len(lines)} satir)")

    md = ["# TBH MANIFEST -- projenin dump'a bagimli HER seyi + bulundu durumu",
          f"\n> Otomatik uretildi: `python tools/find_all.py`. dump: {len(lines)} satir.",
          "> RVA/offset/TDI patch'te kayar; isim-bagimsiz imza ile bulunur.\n"]
    total = found = 0

    # METOTLAR
    for cat, items in MANIFEST.items():
        md.append(f"\n## {cat}")
        md.append("| Hedef | Bulundu | Durum |")
        md.append("|---|---|---|")
        print(f"\n=== {cat} ===")
        for it in items:
            label, kind = it[0], it[1]
            total += 1
            if kind == 'M':
                _, _, scope, sig, mi = it
                rvas = find_rvas(lines, sig, scope)
                if rvas is None: val, st = "-", "!! class YOK"
                elif len(rvas) <= mi: val, st = "-", f"!! eslesme[{mi}] yok ({len(rvas)})"
                else:
                    val = rvas[mi]; found += 1
                    extra = f" ({len(rvas)} aday)" if len(rvas) > 1 else ""
                    st = "OK" + extra
            elif kind == 'C':
                tdi, ln = find_tdi(lines, it[2])
                if tdi: val, st = f"TDI {tdi} (L{ln})", "OK"; found += 1
                else: val, st = "-", "!! YOK"
            print(f"  {label:<50} {val:<14} {st}")
            md.append(f"| {label} | `{val}` | {st} |")

    # FIELD OFFSETLERI
    md.append("\n## 10. STRUCT FIELD OFFSETLERI (patch'te kayabilir)")
    md.append("| Field | Offset | Durum |"); md.append("|---|---|---|")
    print("\n=== FIELD OFFSETLERI ===")
    for label, scope, fre in FIELDS:
        total += 1
        off = find_field(lines, scope, fre)
        if off: val, st = off, "OK"; found += 1
        else: val, st = "-", "!! YOK"
        print(f"  {label:<42} {val:<10} {st}")
        md.append(f"| {label} | `{val}` | {st} |")

    # SAVE CLASS'LARI
    md.append("\n## 11. SAVE SEMASI CLASS'LARI (TDI)")
    md.append("| Class | TDI | Durum |"); md.append("|---|---|---|")
    print("\n=== SAVE CLASS'LARI ===")
    for label, hdr in SAVE_CLASSES:
        total += 1
        tdi, ln = find_tdi(lines, hdr)
        if tdi: val, st = f"TDI {tdi} (L{ln})", "OK"; found += 1
        else: val, st = "-", "!! YOK"
        print(f"  {label:<28} {val:<22} {st}")
        md.append(f"| {label} | `{val}` | {st} |")

    # IL2CPP EXPORTS
    md.append("\n## 12. IL2CPP EXPORTLARI (RVA yok; runtime, patch'te SABIT)")
    md.append("```\n" + "  ".join(EXPORTS) + "\n```")

    md.append(f"\n---\n**SONUC: {found}/{total} bulundu.**")
    print(f"\n[*] SONUC: {found}/{total} bulundu.")
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"[+] rapor: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
