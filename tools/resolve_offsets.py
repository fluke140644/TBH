#!/usr/bin/env python3
"""
Yeni bir Il2CppDumper dump.cs cikinca tum Frida script adreslerini otomatik bulur.

Kullanim:
    python tools/resolve_offsets.py                # adres + field tablosunu yazdir
    python tools/resolve_offsets.py --write        # src/*.js RVA'larini guncelle
    python tools/resolve_offsets.py --dump path    # farkli bir dump.cs kullan

TASARIM (gecmis patch deneyiminden):
- Obfuscated METHOD isimleri (edg/gpx/grc/edb/kno...) patch'ler arasi DEGISIR.
  O yuzden hedefleri ISIMDEN DEGIL; class hiyerarsisi (sabit) + imza yapisi ile buluruz.
- "Sabit" field offsetleri bile kayabilir (MonsterType 0x3B8 -> 0x3C0 gozlemlendi).
  Field offsetlerini field-ADINDAN okur, JS ile karsilastirir, kaymissa UYARIR.
- Bulunamaz/coklasirsa script UYARIR, sessizce yanlis adres yazmaz.

Yazma hedefleri:
- src/agent.js : ust kisimdaki  RVA = { key: 0x..., }  tablosu (agent_key ile)
- eski ayri scriptler (damage_hook/monster_kill/speed_hook): eski hex global degisim
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DUMP = ROOT / "dUMPER" / "dump.cs"
SRC = ROOT / "src"
AGENT = SRC / "agent.js"

RVA_RE = re.compile(r"RVA:\s*(0x[0-9A-Fa-f]+)")
TYPE_DECL_RE = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:public|private|internal|protected|sealed|"
                          r"abstract|partial|static|\s)*(?:class|struct|enum|interface)\s+\S+")


def class_span(lines, class_pattern):
    pat = re.compile(class_pattern)
    start = None
    for i, ln in enumerate(lines):
        if start is None:
            if pat.search(ln):
                start = i
            continue
        if ln and not ln[0].isspace() and TYPE_DECL_RE.match(ln):
            return start, i
    return (start, len(lines)) if start is not None else (None, None)


def find_rvas(lines, sig_pattern, scope=None):
    sig = re.compile(sig_pattern)
    if scope:
        s, e = class_span(lines, scope)
        if s is None:
            return None
        rng = range(s, e)
    else:
        rng = range(len(lines))
    out = []
    for i in rng:
        if sig.search(lines[i]):
            for j in range(i - 1, max(i - 4, -1), -1):
                if "RVA:" in lines[j]:
                    m = RVA_RE.search(lines[j])
                    if m and m.group(1) != "-1" and " -1 " not in lines[j]:
                        out.append(m.group(1))
                    break
    return out


def find_field_offset(lines, scope, field_pattern):
    s, e = class_span(lines, scope)
    if s is None:
        return None
    fp = re.compile(field_pattern)
    off = re.compile(r"//\s*(0x[0-9A-Fa-f]+)\s*$")
    for i in range(s, e):
        if fp.search(lines[i]):
            m = off.search(lines[i].rstrip())
            if m:
                return m.group(1)
    return None


# key, agent_key(agent.js RVA tablosu alani), aciklama, class_capasi, imza_regex,
#   legacy_js(eski ayri dosya|None), legacy_anchor(eski RVA okumak/yazmak icin|None),
#   match_idx(kacinci eslesmeyi kullan, default 0 -- ayni imzada N farkli metot icin)
METHOD_TARGETS = [
    ("set_timeScale", "set_timeScale", "Time.set_timeScale(float)", None,
     r"static void set_timeScale\(float",
     "speed_hook.js", r"setTimeScale = new NativeFunction\(base\.add\((0x[0-9A-Fa-f]+)\)"),

    ("get_timeScale", "get_timeScale", "Time.get_timeScale()", None,
     r"static float get_timeScale\(",
     "speed_hook.js", r"getTimeScale = new NativeFunction\(base\.add\((0x[0-9A-Fa-f]+)\)"),

    # edg: (DamageInfo a, bool b) default param YOK; gpx ise '= False' iceriyor.
    ("edg_shared", "edg", "Unit.edg(DamageInfo,bool) - Hero+Monster ortak",
     r"^public class Hero : Unit", r"override void \w+\(DamageInfo a, bool b\)\s*\{",
     "damage_hook.js", r"Interceptor\.attach\(base\.add\((0x[0-9A-Fa-f]+)\), \{   // Unit\.edg"),

    ("bl_edb", "bl_edb", "bl.edb(float,Unit,EDamageType,Action) - trap hasar",
     r"^public class bl :", r"\w+\(float a, Unit b, EDamageType c, Action d\)",
     "damage_hook.js", r"ebdFn = new NativeFunction\(base\.add\((0x[0-9A-Fa-f]+)\)"),

    # 2026-06-25 dump: ph->pg (Unit.UnitHealthController tipi), pd->pc (leaf : pg). isim kayar,
    # iliski sabit: Unit'in HP-controller tabani + onu override eden 'void X(float,Unit)' leaf.
    ("pd_grc", "pd_grc", "pc.grr(float,Unit) - hero HP son kapi (: pg)",
     r"^public class pc : pg", r"override void \w+\(float a, Unit b\)",
     "damage_hook.js", r"Interceptor\.replace\(base\.add\((0x[0-9A-Fa-f]+)\), paGoqHook\)"),

    # gpx: (DamageInfo a, bool b = False) default param VAR.
    ("monster_gpx", "monster_gpx", "Monster.gpx(DamageInfo,bool=False) - oldurucu hasar",
     r"^public class Monster : Unit", r"override void \w+\(DamageInfo a, bool b = ",
     "monster_kill.js", r"base\.add\((0x[0-9A-Fa-f]+)\);   // Monster\.gpx"),

    ("monster_update", "monster_update", "Monster.Update() - savas ana thread",
     r"^public class Monster : Unit", r"\bvoid Update\(\)",
     "monster_kill.js", r"Interceptor\.attach\(base\.add\((0x[0-9A-Fa-f]+)\), \{   // Monster\.Update"),

    # --- sadece agent.js'te kullanilanlar (legacy yok) ---
    ("input_update", "input_update", "InputManager.Update() - evrensel ana thread tik",
     r"^public class InputManager", r"\bvoid Update\(\)",
     None, None),

    ("inv_instance", "inv_instance", "LocalInventoryManager.kne() - static singleton",
     r"^public class LocalInventoryManager", r"static LocalInventoryManager \w+\(\)",
     None, None),

    ("inv_add", "inv_add", "LocalInventoryManager.kno(int,ulong) - LOCAL item ekle",
     r"^public class LocalInventoryManager", r"void \w+\(int a, ulong b\)",
     None, None),

    ("inv_count", "inv_count", "LocalInventoryManager.knj(int) - item adedi",
     r"^public class LocalInventoryManager", r"\bint \w+\(int a\)",
     None, None),

    # --- InventoryItemData (TDI 2871, dump.cs dogrulandi) ---
    ("ii_ctor", "ii_ctor", "InventoryItemData..ctor() - ObscuredString/Int init",
     r"^public class InventoryItemData", r"void \.ctor\(\)",
     None, None),

    ("ii_copy", "ii_copy", "InventoryItemData.CopyToObscured() - plain->obscured sync",
     r"^public class InventoryItemData", r"void CopyToObscured\(\)",
     None, None),

    # --- wm static inventory facade (eski 'wk', 2026-06-22 dump'ta 'wm' = TDI 2887) ---
    # jvu: tek InventoryItemData alan tek void apply - pattern dikkatli (baska sinifta benzeri olabilir)
    ("wk_jvu", "wk_jvu", "wm.<jvu>(InventoryItemData) - tek item apply [ANA ADAY]",
     r"^public static class wk ", r"static void \w+\(InventoryItemData a\)",
     None, None),

    # jvp/jvq/jsj/kuj/onj/oan/nhl: InventoryItemData[] alan void'ler (hangisi craft grant = probe ile belirlenir)
    ("wk_jvp", "wk_jvp", "wm.<jvp>(InventoryItemData[]) - dizi apply aday 1",
     r"^public static class wk ", r"static void \w+\(InventoryItemData\[\] a\)",
     None, None),

    # (int, ulong) imzali wm fonksiyonlari - birden fazla eslesecek, ilki yazilir
    ("wk_hxg", "wk_hxg", "wm.<hxg>(int,ulong) - direct grant aday",
     r"^public static class wk ", r"static void \w+\(int a, ulong b\)",
     None, None),

    # wm.<jwb>(int) -> InventoryItemData getter (GETTER, sadece sahip olunan)
    ("wk_jwb", "wk_jwb", "wm.<jwb>(int) -> InventoryItemData getter",
     r"^public static class wk ", r"static InventoryItemData \w+\(int a\)",
     None, None),

    # --- va.Cube (eski 'vb.Cube'/'vb', craft executor + tip seciciler) ---
    # imr() -> async UniTaskVoid imw(): [AsyncStateMachine(...TriggerCurrentRecipeLogic...)] ile bezenmis,
    # va.Cube'da tek no-arg UniTaskVoid -> imza ile benzersiz (RVA attribute'tan sonra geldigi icin metot satirini hedefle).
    ("recipe_exec", "recipe_exec", "va.Cube.<imw>() - TriggerCurrentRecipeLogic async executor",
     r"^public static class \w+\.Cube\b", r"static UniTaskVoid \w+\(\)",
     None, None),

    ("synth_ili", "synth_ili", "va.Cube.<iln>(EItemSynthesisType) - sentez tip secici",
     r"^public static class \w+\.Cube\b", r"void \w+\(EItemSynthesisType [a-z]\)",
     None, None),

    ("craft_ilg", "craft_ilg", "va.Cube.<ill>(EItemCraftingType) - craft tip secici",
     r"^public static class \w+\.Cube\b", r"void \w+\(EItemCraftingType [a-z]\)",
     None, None),

    # --- va.ud craft factory (eski 'vb.ue.uc', donus tipi 'va.ud.ub'; craft output swap hedefi) ---
    # 5 aday var (hlz/lxz/iyi/kjp/elg); ilk 3'u match_idx ile alinir (probe ile dogru olan bulunur)
    ("fac_fxm", "fac_fxm", "va.ud.<hlz>(ItemInfoData,ulong,bool=False) -> va.ud.ub  [match 0]",
     None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)",
     None, None, 0),

    ("fac_iyc", "fac_iyc", "va.ud.<lxz>(ItemInfoData,ulong,bool=False) -> va.ud.ub  [match 1]",
     None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)",
     None, None, 1),

    ("fac_olu", "fac_olu", "va.ud.<iyi>(ItemInfoData,ulong,bool=False) -> va.ud.ub  [match 2]",
     None, r"static uz\.uc\.ua \w+\(ItemInfoData a, ulong b, bool c = False\)",
     None, None, 2),

    # --- va.ud lookup (key -> ItemInfoData; craft swap + debug icin) ---
    # Scope: 'va.ud' class; imza 'static ItemInfoData XXX(int a)' -- scope olmadan cok generic
    # NOT: scope 'class va\.ud ' (trailing space) -- 'class va\.ud\b' ayrica 'va.ud.ub' class'ina
    # da takiliyor (\b 'ud' sonrasi nokta ile eslesir), o yuzden bosluk ile tam class'i hedefle.
    ("look_iyl", "look_iyl", "va.ud.<lja>(int) -> ItemInfoData  [match 0]",
     r"class uz\.uc ", r"static ItemInfoData \w+\(int a\)",
     None, None, 0),

    # 2026-06-23 dump: va.ud'da artik TEK 'static ItemInfoData XXX(int a)' kaldi
    # (ikinci lookup fn kaldirildi/birlestirildi). look_jxn de match 0'a yonlenir
    # -> look_iyl ile ayni adres; craft-swap _lookup yedegi gecerli kalir.
    ("look_jxn", "look_jxn", "va.ud.<lja>(int) -> ItemInfoData  [match 0, tek kaldi]",
     r"class uz\.uc ", r"static ItemInfoData \w+\(int a\)",
     None, None, 0),

    # --- uz.uc AddItemResult -- ITEM SPAWN (ANA YONTEM: spawnNative) ---
    # Imza 'static AddItemResult XXX(int a, ulong b, int c = 1, bool d = False)' globalde BENZERSIZ.
    # Aday sayisi patch'le degisti: 3 (fha/nuh/olm) -> 2 (dtb/iyk) -> 2026-06-25 dump'ta 4 (fzn/c/ize/ouh).
    # Hangisi gercek native-grant statik bilinmez; spawnNative HEPSINI ayni uid ile cagirir (dedup -> tek
    # item duser), bu yuzden 4 adayi da yakalayip wire'liyoruz = patch-dayanikli. match 2/3 yoksa resolver
    # eksik der; aday <4'e duserse spawn_3/spawn_4 hedefini elle azalt.
    ("spawn_fha", "spawn_fha", "uz.uc.AddItemResult(int,ulong,int=1,bool=False)  [match 0]",
     None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)",
     None, None, 0),

    ("spawn_nuh", "spawn_nuh", "uz.uc.AddItemResult(int,ulong,int=1,bool=False)  [match 1]",
     None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)",
     None, None, 1),

    ("spawn_3", "spawn_3", "uz.uc.AddItemResult(int,ulong,int=1,bool=False)  [match 2]",
     None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)",
     None, None, 2),

    ("spawn_4", "spawn_4", "uz.uc.AddItemResult(int,ulong,int=1,bool=False)  [match 3]",
     None, r"static AddItemResult \w+\(int a, ulong b, int c = 1, bool d = False\)",
     None, None, 3),

]

# key, class_capasi, field_regex, kullanildigi_js_dosyalari
FIELD_CHECKS = [
    ("Unit.b_isHero", r"^public abstract class Unit :", r"\bb_isHero;", ["damage_hook.js", "agent.js"]),
    ("DamageInfo.OriginDamage", r"^public struct DamageInfo", r"\bOriginDamage;", ["damage_hook.js", "monster_kill.js", "agent.js"]),
    ("DamageInfo.IsCritical", r"^public struct DamageInfo", r"\bIsCritical;", ["monster_kill.js", "agent.js"]),
    ("DamageInfo.HitEffects", r"^public struct DamageInfo", r"\bHitEffects;", ["monster_kill.js", "agent.js"]),
    ("Monster.MonsterType", r"^public class Monster : Unit", r"\bMonsterType;", ["monster_kill.js", "agent.js"]),
]


def js_hex_ints(text):
    return {int(h, 16) for h in re.findall(r"0x[0-9A-Fa-f]+", text)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", default=str(DEFAULT_DUMP))
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    dump_path = Path(args.dump)
    if not dump_path.exists():
        sys.exit(f"dump bulunamadi: {dump_path}")
    print(f"[*] dump: {dump_path}")
    lines = dump_path.read_text(encoding="utf-8", errors="replace").splitlines()

    js_cache = {}

    def js_text(fname):
        p = SRC / fname
        if p not in js_cache:
            js_cache[p] = p.read_text(encoding="utf-8") if p.exists() else ""
        return js_cache[p]

    agent_txt = js_text("agent.js")

    # ---- METOTLAR ----
    resolved, missing = {}, []
    print(f"\n{'HEDEF':<20}{'YENI RVA':<14}{'AGENT/ESKI':<14}DURUM")
    print("-" * 78)
    for t in METHOD_TARGETS:
        key, akey, desc, scope, sig, legacy, lanchor = t[:7]
        match_idx = t[7] if len(t) > 7 else 0

        rvas = find_rvas(lines, sig, scope)
        # mevcut deger: once agent.js tablosu, yoksa legacy anchor
        am = re.search(rf"\b{akey}:\s*(0x[0-9A-Fa-f]+)", agent_txt)
        cur = am.group(1) if am else None
        if cur is None and legacy and lanchor:
            lm = re.search(lanchor, js_text(legacy))
            cur = lm.group(1) if lm else None
        cur = cur or "?"

        if rvas is None:
            missing.append(key); print(f"{key:<20}{'-':<14}{cur:<14}!! class yok -> ELLE BAK"); continue
        if len(rvas) <= match_idx:
            label = f"!! eslesme[{match_idx}] yok (toplam {len(rvas)}) -> ELLE BAK"
            missing.append(key); print(f"{key:<20}{'-':<14}{cur:<14}{label}"); continue
        new = rvas[match_idx]
        if match_idx == 0 and len(set(rvas)) > 1 and len(rvas) > match_idx + 1:
            # Sadece beklenmedik fazla eslesmede uyar (match_idx > 0 girdiler kasitli coklu)
            siblings = sum(1 for t2 in METHOD_TARGETS if len(t2) > 7 and t2[4] == sig and t2[7] > 0)
            if siblings == 0:
                print(f"{key:<20}{new:<14}{cur:<14}!! {len(set(rvas))} farkli eslesme -> DOGRULA")
        resolved[key] = (akey, new, cur, legacy, lanchor)
        same = (new.lower() == cur.lower()) if cur != "?" else False
        print(f"{key:<20}{new:<14}{cur:<14}{'ayni' if same else 'DEGISTI/yeni'}")

    # ---- FIELD OFFSETLERI ----
    print(f"\n{'FIELD':<26}{'DUMP':<10}DURUM")
    print("-" * 74)
    for key, scope, fre, jsfiles in FIELD_CHECKS:
        off = find_field_offset(lines, scope, fre)
        if off is None:
            print(f"{key:<26}{'-':<10}!! dump'ta yok -> ELLE BAK"); continue
        val = int(off, 16)
        miss_in = [f for f in jsfiles if (SRC / f).exists() and val not in js_hex_ints(js_text(f))]
        status = "JS'te var (ok)" if not miss_in else f"!! YOK: {', '.join(miss_in)} -> offset kaymis, elle guncelle"
        print(f"{key:<26}{off:<10}{status}")

    print("-" * 78)
    print(f"[*] metot: {len(resolved)}/{len(METHOD_TARGETS)} bulundu.")
    if missing:
        print(f"[!] eksik: {', '.join(missing)} -- imza/class degismis olabilir, dump.cs'e elle bak.")

    # ---- YAZ ----
    if args.write:
        if missing:
            sys.exit("[x] eksik metot var, yazma iptal. Once duzelt.")
        edits = {}
        for key, (akey, new, cur, legacy, lanchor) in resolved.items():
            # agent.js RVA tablosu
            if AGENT.exists():
                txt = edits.get(AGENT, agent_txt)
                txt2 = re.sub(rf"(\b{akey}:\s*)0x[0-9A-Fa-f]+", rf"\g<1>{new}", txt)
                if txt2 != txt:
                    edits[AGENT] = txt2
            # legacy ayri dosya: eski hex global degisim
            if legacy and lanchor and cur not in ("?",) and new.lower() != cur.lower():
                lp = SRC / legacy
                ltxt = edits.get(lp, js_text(legacy))
                edits[lp] = ltxt.replace(cur, new)
        for p, txt in edits.items():
            p.write_text(txt, encoding="utf-8")
            print(f"[+] guncellendi: {p.relative_to(ROOT)}")
        if not edits:
            print("[*] RVA degisikligi yok, JS zaten guncel.")
        print("[!] field offsetleri otomatik yazilmaz; yukarida 'YOK' uyarisi varsa elle duzelt.")


if __name__ == "__main__":
    main()
