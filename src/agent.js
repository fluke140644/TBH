'use strict';
// =============================================================================
//  agent.js -- TBH birlesik Frida agent (panel.py rpc.exports ile konusur)
//  Tum hilelere tek yerden canli kontrol. RVA tablosu resolve_offsets.py ile
//  guncel tutulur (--write).  Eski ayri scriptler (damage_hook/monster_kill/
//  speed_hook) hala calisir; bu dosya panelli kullanim icindir.
// =============================================================================
var base = Process.getModuleByName("GameAssembly.dll").base;

// ===== RVA tablosu (resolve_offsets.py --write bunu gunceller) ================
var RVA = {
    edg:            0xBFE930,  // Unit.edg(DamageInfo,bool)
    bl_edb:         0x8316A0,  // bl.edb(float,Unit,EDamageType,Action)
    pd_grc:         0xC1A240,  // pd.grc(float,Unit) - hero HP son kapi
    monster_gpx:    0xC05780,  // Monster.gpx(DamageInfo,bool) - oldurucu hasar
    monster_update: 0xC05610,  // Monster.Update()
    input_update:   0x9A1E60,  // InputManager.Update() - ana thread pump
    set_timeScale:  0x46911D0, // Time.set_timeScale(float)
    get_timeScale:  0x4691030, // Time.get_timeScale()
    inv_instance:   0x9FB080,  // LocalInventoryManager.kne() singleton
    inv_add:        0x9FBB60,  // kno(int,ulong) - yerel cache ekle (phantom, izleme icin)
    inv_count:      0x9FB750,  // knj(int) -> adet
    // --- SENTEZ/CRAFT SWAP probe ---
    recipe_exec:    0x8A3F00,  // vb.Cube.imr() - gercek craft executor
    synth_ili:      0x89F690,  // vb.Cube.ili(EItemSynthesisType)
    craft_ilg:      0x89EF60,  // vb.Cube.ilg(EItemCraftingType)
    fac_fxm:        0x90A490,  // vb.ue.uc.fxm(ItemInfoData,ulong,bool)
    fac_iyc:        0x90A600,  // vb.ue.uc.iyc(...)
    fac_olu:        0x90C690,  // vb.ue.uc.olu(...)
    look_iyl:       0x9071C0,  // vb.ue.uc.iyl(int) -> ItemInfoData
    look_jxn:       0x9071C0,  // vb.ue.uc.jxn(int) -> ItemInfoData
    // --- ITEM SPAWN (spawnNative - ANA YONTEM) ---
    // resolve_offsets.py: static AddItemResult XXX(int a, ulong b, int c = 1, bool d = False) in va.ud class
    // 2026-06-25 dump'ta 4 aday (fzn/c/ize/ouh) -- hepsi ayni uid ile cagrilir (dedup -> tek item).
    spawn_fha:      0x907780,  // uz.uc AddItemResult [match 0]
    spawn_nuh:      0x906A30,  // uz.uc AddItemResult [match 1]
    spawn_3:        0x909AB0,  // uz.uc AddItemResult [match 2]
    spawn_4:        0x90CB10,  // uz.uc AddItemResult [match 3]
    // --- wk (static inventory facade, TDI 2883, dump.cs dogrulandi) ---
    wk_jwb:         0x9818F0,  // wk.jwb(int) -> InventoryItemData (GETTER, sahip olunan)
    wk_hyq:         0x98A4A0,  // wk.hyq(int) -> InventoryItemData (GETTER, alternatif)
    wk_jvu:         0x9825F0,  // wk.jvu(InventoryItemData) -> void  [TEK item apply - ANA ADAY]
    wk_jvp:         0x97B160,  // wk.jvp(InventoryItemData[]) -> void [DIZI apply aday 1]
    wk_jvq:         0x98CD60,  // wk.jvq(InventoryItemData[]) -> void [DIZI apply aday 2]
    wk_jsj:         0x98AD70,  // wk.jsj(InventoryItemData[]) -> void [DIZI apply aday 3]
    wk_kuj:         0x98EB10,  // wk.kuj(InventoryItemData[]) -> void [DIZI apply aday 4]
    wk_onj:         0x990AD0,  // wk.onj(InventoryItemData[]) -> void [DIZI apply aday 5]
    wk_oan:         0x990A40,  // wk.oan(InventoryItemData[]) -> void [DIZI apply aday 6]
    wk_nhl:         0x990040,  // wk.nhl(InventoryItemData[]) -> void [DIZI apply aday 7]
    // wk (int,ulong) imzali - itemKey+uniqueId ile dogrudan islem adaylari
    wk_hxg:         0x980F60,  // wk.hxg(int,ulong)
    wk_mda:         0x98F840,  // wk.mda(int,ulong)
    wk_jvt:         0x98D3A0,  // wk.jvt(int,ulong)
    wk_mim:         0x98F920,  // wk.mim(int,ulong)
    wk_wm:          0x9914B0,  // wk.wm(int,ulong)
    // InventoryItemData (dump.cs dogrulandi: itemKey@0x28 string, itemId@0x30 int)
    ii_ctor:        0x65F420,  // InventoryItemData..ctor() - ObscuredString/Int init
    ii_copy:        0x9676A0,  // InventoryItemData.CopyToObscured() - plain->obscured sync
    // --- wk: ek tek-item fonksiyonlari ---
    wk_hmc:         0x98A020,  // wk.hmc(InventoryItemData) - tek item, hmc (jvu'dan farkli)
    wk_hyq:         0x98A4A0,  // wk.hyq(int) -> InventoryItemData - int'ten item factory/getter
    // --- wk: private internal array isleyiciler (sunucudan item gelince bunlar cagirilir) ---
    wk_grf:         0x989640,  // wk.grf(InventoryItemData[]) - private
    wk_jsc:         0x98AA90,  // wk.jsc(InventoryItemData[]) - private
    wk_lbt:         0x98EE00,  // wk.lbt(InventoryItemData[]) - private
    wk_oaj:         0x990760,  // wk.oaj(InventoryItemData[]) - private
    wk_jvs:         0x98D0C0,  // wk.jvs(InventoryItemData[]) - private
    // --- wk: tum-liste getiriciler ---
    wk_jvx:         0x98D9F0,  // wk.jvx() -> IReadOnlyList<InventoryItemData>
    wk_ekc:         0x9889B0,  // wk.ekc() -> IReadOnlyList<InventoryItemData>
    wk_czo:         0x987610,  // wk.czo() -> IReadOnlyList<InventoryItemData>
};

// ===== Sabit field offsetleri (resolve_offsets.py field tablosu dogrular) =====
var OFF = {
    isHero:      0x100,  // Unit.b_isHero
    dmgOrigin:   0x08,   // DamageInfo.OriginDamage (float)
    dmgCrit:     0x0C,   // DamageInfo.IsCritical (bool)
    dmgHit:      0x20,   // DamageInfo.HitEffects (List, null'lanir)
    blUnit:      0x50,   // bl trap self -> Unit
    monsterType: 0x3C0,  // Monster.MonsterType (EMonsterType: BOSS=1)
};

var STAGE_DMG = 213123.0;   // stage temizleme hasari

// ===== Canli ayarlar (rpc ile degisir) =======================================
var cfg = {
    dmgMult:    1000.0,
    godmode:    true,
    gameSpeed:  1.0,     // 1.0 = kapali
    stageClear: false,
    killBoss:   false,
};

function log(m) { console.log("[agent] " + m); }

// ===== Ana-thread is kuyrugu (IL2CPP cagrilari buradan kosar) =================
var mainQueue = [];
function onMain(fn) { mainQueue.push(fn); }
function drainMain() {
    if (mainQueue.length === 0) return;
    var q = mainQueue; mainQueue = [];
    for (var i = 0; i < q.length; i++) { try { q[i](); } catch (e) { log("queue hata: " + e); } }
}

// =============================================================================
//  HASAR / OLUMSUZLUK
// =============================================================================
// edg: tum unitlerin hasar girisi. hero -> 0 (godmode), mob -> xMult.
Interceptor.attach(base.add(RVA.edg), {
    onEnter: function (args) {
        try {
            var isHero = args[0].add(OFF.isHero).readU8();
            var di = args[1];
            var orig = di.add(OFF.dmgOrigin).readFloat();
            if (orig > 0 && orig < 99999) {
                if (isHero) {
                    if (cfg.godmode) di.add(OFF.dmgOrigin).writeFloat(0);
                } else {
                    di.add(OFF.dmgOrigin).writeFloat(orig * cfg.dmgMult);
                }
            }
        } catch (e) {}
    }
});

// bl.edb trap hasar: hero ise godmode'da 0'la.
var edbFn = new NativeFunction(base.add(RVA.bl_edb), 'void', ['pointer', 'float', 'pointer', 'int', 'pointer']);
Interceptor.replace(base.add(RVA.bl_edb), new NativeCallback(function (self, dmg, attacker, dt, cb) {
    try {
        var unit = self.add(OFF.blUnit).readPointer();
        var isHero = 0; try { isHero = unit.add(OFF.isHero).readU8(); } catch (e2) {}
        if (isHero && cfg.godmode) { edbFn(self, 0, attacker, dt, cb); return; }
    } catch (e) {}
    edbFn(self, dmg, attacker, dt, cb);
}, 'void', ['pointer', 'float', 'pointer', 'int', 'pointer']));

// pd.grc hero HP son kapi: godmode'da hic uygulama.
var grcFn = new NativeFunction(base.add(RVA.pd_grc), 'void', ['pointer', 'float', 'pointer']);
Interceptor.replace(base.add(RVA.pd_grc), new NativeCallback(function (self, dmg, attacker) {
    if (cfg.godmode) return;
    grcFn(self, dmg, attacker);
}, 'void', ['pointer', 'float', 'pointer']));

// =============================================================================
//  STAGE OTO-TEMIZLE (mob)
// =============================================================================
var gpxFn = new NativeFunction(base.add(RVA.monster_gpx), 'void', ['pointer', 'pointer', 'int']);
var dmgBuf = null;
var killDone = {};

Interceptor.attach(base.add(RVA.monster_gpx), {
    onEnter: function (a) {
        if (dmgBuf !== null) return;
        var src = a[1]; if (src.isNull()) return;
        try {
            dmgBuf = Memory.alloc(0x40);
            Memory.copy(dmgBuf, src, 0x40);
            dmgBuf.add(OFF.dmgHit).writePointer(ptr(0));
            dmgBuf.add(OFF.dmgOrigin).writeFloat(STAGE_DMG);
            dmgBuf.add(OFF.dmgCrit).writeU8(0);
            log("DamageInfo yakalandi, stage temizleme hazir.");
        } catch (e) { dmgBuf = null; }
    }
});

Interceptor.attach(base.add(RVA.monster_update), {
    onEnter: function (a) {
        if (!cfg.stageClear || dmgBuf === null) return;
        var self = a[0]; var k = self.toString();
        if (killDone[k]) return;
        try {
            var isBoss = (self.add(OFF.monsterType).readInt() === 1);
            if (isBoss && !cfg.killBoss) return;
            killDone[k] = 1;
            gpxFn(self, dmgBuf, 0);
        } catch (e) {}
    }
});

// =============================================================================
//  HIZ + EVRENSEL ANA-THREAD PUMP
// =============================================================================
var setTS = new NativeFunction(base.add(RVA.set_timeScale), 'void', ['float']);
var getTS = new NativeFunction(base.add(RVA.get_timeScale), 'float', []);

Interceptor.attach(base.add(RVA.input_update), {
    onEnter: function () {
        // hiz zorla (oyun sahne gecislerinde sifirliyor)
        if (cfg.gameSpeed > 1.001) {
            try { if (getTS() < cfg.gameSpeed - 0.1) setTS(cfg.gameSpeed); } catch (e) {}
        }
        // bekleyen IL2CPP islerini ANA THREAD'de kosar (item spawn vb.)
        drainMain();
    }
});

// =============================================================================
//  ITEM SPAWNER (sadece non-tradeable; IsSteamItem=false item'ler kalici)
// =============================================================================
var invInst  = new NativeFunction(base.add(RVA.inv_instance), 'pointer', []);
var invAddFn = new NativeFunction(base.add(RVA.inv_add), 'void', ['pointer', 'int', 'uint64']);
var invCntFn = new NativeFunction(base.add(RVA.inv_count), 'int', ['pointer', 'int']);
var uidCounter = 0;

// --- IL2CPP thread attach: Frida RPC thread'ini GC'ye bagla ------------------
// kno() managed ItemInfoData ALLOCATE eder -> cagiran thread IL2CPP'ye bagli
// OLMALI; aksi halde GC bozulur/spawn olmaz. Boylece sahne (menu/stage) farketmez.
var _ga = Process.getModuleByName("GameAssembly.dll");
var _domainGet = null, _threadAttach = null, _attached = false;
(function () {
    var dg = _ga.findExportByName("il2cpp_domain_get");
    var ta = _ga.findExportByName("il2cpp_thread_attach");
    if (dg && ta) {
        _domainGet = new NativeFunction(dg, 'pointer', []);
        _threadAttach = new NativeFunction(ta, 'pointer', ['pointer']);
    } else {
        log("UYARI: il2cpp_thread_attach export yok, spawn pump'a duser.");
    }
})();

function ensureAttached() {
    if (_attached || !_threadAttach) return _attached;
    try {
        _threadAttach(_domainGet());
        _attached = true;
        log("frida thread IL2CPP'ye baglandi (spawn guvenli).");
    } catch (e) { log("thread_attach hata: " + e); }
    return _attached;
}

function genUid() {
    // yuksek32 = saniye zaman tabani, dusuk32 = artan sayac (lokal benzersiz)
    var hi = uint64(Math.floor(Date.now() / 1000));
    return hi.shl(32).or(uint64(++uidCounter));
}

function doSpawn(itemKey, count) {
    var inst = invInst();
    if (inst.isNull()) return "spawn: envanter yok (oyun yuklendi mi?)";
    var before = invCntFn(inst, itemKey);
    for (var i = 0; i < count; i++) invAddFn(inst, itemKey, genUid());
    var after = invCntFn(inst, itemKey);
    var msg = "spawn itemKey=" + itemKey + "  adet " + before + " -> " + after +
        (after > before ? "  [OK]" : "  [DEGISMEDI - itemKey gecersiz?]");
    log(msg);
    return msg;
}

// =============================================================================
//  SENTEZ/CRAFT SWAP PROBE (gear duper - once swap noktasini bul)
//  Eski yontem: kno (envanter inject) PHANTOM. Gercek yol: craft ciktisini swap.
//  3 factory adayindan (fxm/iyc/olu) hangisi craft sirasinda ateslyor -> o "isb".
//  Once LOG-ONLY gozlem; dogru olan bulununca swap acilir (setSynthSwap).
// =============================================================================
var _probeOn = false;
var _swapKeys = null;   // null=swap kapali; [..]=bu key'lerden rastgele swap
var _swapFac = null;    // "fxm" | "iyc" | "olu" - dogrulanan output factory
var _inSynthWin = false, _winTimer = null;

function _lookup(key) {
    // 1-arg ve 2-arg (ptr(0)) imzalarini dene; info.add(0x30) = itemId ile dogrula
    var cands1 = [RVA.look_iyl, RVA.look_jxn];
    for (var i = 0; i < cands1.length; i++) {
        try {
            var fn = new NativeFunction(base.add(cands1[i]), 'pointer', ['int']);
            var info = fn(key);
            if (!info.isNull() && info.add(0x30).readInt() === key) return info;
        } catch (e) {}
    }
    // synth_cosmic.js: fn(key, ptr(0)) imzasi - 2-arg versiyonlar
    var cands2 = [RVA.look_iyl, RVA.look_jxn, RVA.fac_fxm];
    for (var j = 0; j < cands2.length; j++) {
        try {
            var fn2 = new NativeFunction(base.add(cands2[j]), 'pointer', ['int', 'pointer']);
            var info2 = fn2(key, ptr(0));
            if (!info2.isNull() && info2.add(0x30).readInt() === key) return info2;
        } catch (e) {}
    }
    return null;
}

function _facHandler(name) {
    return {
        onEnter: function (a) {
            if (!_inSynthWin) return;
            var k = -1; try { k = a[0].add(0x30).readInt(); } catch (e) {}
            if (_swapKeys && (_swapFac === null || _swapFac === name)) {
                try {
                    var key = _swapKeys[Math.floor(Math.random() * _swapKeys.length)];
                    var info = _lookup(key);
                    if (info) { a[0] = info; log("[SWAP/" + name + "] cikti -> " + key); return; }
                } catch (e) {}
            }
            log("[probe] FACTORY " + name + " fired itemKey=" + k);
        }
    };
}

function installSynthProbe() {
    if (_probeOn) return "probe zaten aktif";
    _probeOn = true;
    function win(tag) {
        return { onEnter: function () {
            _inSynthWin = true; log("[probe] " + tag + " -> pencere acik (6sn)");
            if (_winTimer) clearTimeout(_winTimer);
            _winTimer = setTimeout(function () { _inSynthWin = false; }, 6000);
        } };
    }
    try {
        Interceptor.attach(base.add(RVA.recipe_exec), win("RECIPE-EXEC (imr)"));
        Interceptor.attach(base.add(RVA.synth_ili), win("SENTEZ-tip"));
        Interceptor.attach(base.add(RVA.craft_ilg), win("CRAFT-tip"));
        Interceptor.attach(base.add(RVA.fac_fxm), _facHandler("fxm"));
        Interceptor.attach(base.add(RVA.fac_iyc), _facHandler("iyc"));
        Interceptor.attach(base.add(RVA.fac_olu), _facHandler("olu"));
    } catch (e) { return "probe kurulum hata: " + e; }
    return "probe kuruldu. Bir SENTEZ veya CRAFT yap, log'da hangi FACTORY ateslyor bak.";
}

// =============================================================================
//  DOGRUDAN GRANT (idea #2): wk.jwb(key) ile InventoryItemData KUR, sonra
//  wk.jvu/hmc ile local'e UYGULA (server round-trip yok). Hangi apply gercekten
//  envantere koyuyor runtime'da denenir. kno (phantom) yerine bu.
// =============================================================================
// --- IL2CPP managed nesne kurucu (InventoryItemData'yi sifirdan yarat) -------
var _il2 = {};
function _il2init() {
    if (_il2.ready) return _il2.ok;
    _il2.ready = true;
    try {
        function nf(name, ret, args) {
            var p = _ga.findExportByName(name);
            return p ? new NativeFunction(p, ret, args) : null;
        }
        _il2.domain_get   = nf("il2cpp_domain_get", 'pointer', []);
        _il2.get_asms     = nf("il2cpp_domain_get_assemblies", 'pointer', ['pointer', 'pointer']);
        _il2.asm_image    = nf("il2cpp_assembly_get_image", 'pointer', ['pointer']);
        _il2.class_name   = nf("il2cpp_class_from_name", 'pointer', ['pointer', 'pointer', 'pointer']);
        _il2.object_new   = nf("il2cpp_object_new", 'pointer', ['pointer']);
        _il2.string_new   = nf("il2cpp_string_new", 'pointer', ['pointer']);
        _il2.static_data  = nf("il2cpp_class_get_static_field_data", 'pointer', ['pointer']);
        _il2.array_new    = nf("il2cpp_array_new", 'pointer', ['pointer', 'uint64']);
        _il2.array_cls    = nf("il2cpp_array_class_get", 'pointer', ['pointer', 'uint32']);
        _il2.ok = !!(_il2.domain_get && _il2.get_asms && _il2.asm_image &&
                     _il2.class_name && _il2.object_new && _il2.string_new);
    } catch (e) { _il2.ok = false; log("il2 init hata: " + e); }
    return _il2.ok;
}

function _findClass(ns, name) {
    var dom = _il2.domain_get();
    var cp = Memory.alloc(8);
    var asms = _il2.get_asms(dom, cp);
    var count = cp.readU32();
    var nsB = Memory.allocUtf8String(ns), nmB = Memory.allocUtf8String(name);
    for (var i = 0; i < count; i++) {
        var asm = asms.add(i * Process.pointerSize).readPointer();
        if (asm.isNull()) continue;
        var img = _il2.asm_image(asm);
        if (img.isNull()) continue;
        var k = _il2.class_name(img, nsB, nmB);
        if (!k.isNull()) return k;
    }
    return ptr(0);
}

// NativeFunction cache (tekrar olusturma)
var _ctorFn = null;
var _copyFn = null;
var _jvuFn  = null;

var _iiClass = null;

// =============================================================================
//  ITEM SPAWN - Sync bypass sistemi
//  kuj(InventoryItemData[]) item'i bezc'ye ekliyor (onaylandi).
//  Problem: server sync sonrasi bezc sifirlaniyor.
//  Cozum: server sync fonksiyonlarini (grf/jsc/lbt/oaj/jvs) hook'la,
//  her sync sonrasi pinned key'leri otomatik geri ekle.
// =============================================================================

// --- IL2CPP string yardimcisi -----------------------------------------------
function readIL2CppString(p) {
    if (!p || p.isNull()) return "(null)";
    try {
        var len = p.add(0x10).readS32();
        if (len <= 0 || len > 1024) return "(?)";
        return p.add(0x14).readUtf16String(len);
    } catch(e) { return "(err)"; }
}

// --- InventoryItemData yardimcisi -------------------------------------------
function readItemPtr(p) {
    if (!p || p.isNull()) return null;
    try { return "id=" + p.add(0x30).readS32() + " key=" + readIL2CppString(p.add(0x28).readPointer()); }
    catch(e) { return null; }
}

// --- Ortak: InventoryItemData olustur -----------------------------------
// uid: unique ulong (genUid()), string olarak itemKey yazilir.
// uid verilmezse (0/undefined) itemKey = defId string (eski yontem, 1-per-key).
function _buildItem(key, uid) {
    if (!_ctorFn) _ctorFn = new NativeFunction(base.add(RVA.ii_ctor), 'void', ['pointer']);
    if (!_copyFn) _copyFn = new NativeFunction(base.add(RVA.ii_copy), 'void', ['pointer']);
    var obj = _il2.object_new(_iiClass);
    if (!obj || obj.isNull()) throw new Error("object_new null");
    _ctorFn(obj);
    // Display icin itemKey = defId string (oyun bunu "tanili item" olarak kabul ediyor).
    // uid LIM kaydinda kullanilir ama itemKey'e yazilmaz -- buyuk sayilar Steam'e sorulup reject ediliyor.
    var keyStr = "" + (key | 0);
    var ks = Memory.allocUtf8String(keyStr);
    obj.add(0x28).writePointer(_il2.string_new(ks));  // itemKey
    obj.add(0x30).writeInt(key | 0);                   // itemId = definition ID
    _copyFn(obj);
    return obj;
}

// --- DIREKT INJECT: wk.bezc List<InventoryItemData>'ye raw write ----------
// Her inject icin genUid() ile unique ulong uretilir.
// Ayni uid: (1) LIM.kno(defId, uid) ile LocalInventoryManager'a kaydedilir,
//           (2) bezc'ye itemKey=uid.toString() ile yazilir.
// Boylece game bezc'yi display ederken LIM'de validate eder -> kabul eder.
// List<T> layout: [+0x10]=_items(T[]), [+0x18]=_size(int), [+0x1C]=_version(int)
// T[]   layout:   [+0x18]=max_length,  [+0x20]=elem[0], [+0x28]=elem[1]...
function directInject(key) {
    if (!_wkClass) {
        _wkClass = _findClass("", "wk");
        if (_wkClass.isNull()) throw new Error("wk class yok");
    }
    if (!_il2.static_data) throw new Error("static_data export yok");
    var sd = _il2.static_data(_wkClass);
    if (sd.isNull()) throw new Error("static_data null");
    var bezc = sd.readPointer();
    if (bezc.isNull()) throw new Error("bezc null - envanter ekranina gir");

    var items = bezc.add(0x10).readPointer();
    var size  = bezc.add(0x18).readS32();
    var cap   = items.add(0x18).readS32();

    if (size >= cap) {
        if (!_il2.array_new) throw new Error("il2cpp_array_new export yok");
        var newCap  = Math.max(cap * 2, size + 32);
        var newArr  = _il2.array_new(_iiClass, newCap);
        if (!newArr || newArr.isNull()) throw new Error("array_new null (newCap=" + newCap + ")");
        Memory.copy(newArr.add(0x20), items.add(0x20), size * 8);
        bezc.add(0x10).writePointer(newArr);
        items = newArr;
        cap   = newCap;
    }

    // Unique instance ID: hem LIM'e kaydet hem bezc'ye yaz
    var uid = genUid();
    try {
        var inst = invInst();
        if (!inst.isNull()) invAddFn(inst, key | 0, uid);
    } catch (e) { /* LIM kayit basarisiz, devam et */ }

    var obj = _buildItem(key, uid);
    items.add(0x20 + size * 8).writePointer(obj);
    bezc.add(0x18).writeS32(size + 1);
    bezc.add(0x1C).writeS32(bezc.add(0x1C).readS32() + 1);

    return "inject key=" + key + " uid=" + uid.toString() + " | bezc " + size + "->" + (size+1) + "/" + cap;
}

function _buildAndApply(key) {
    return directInject(key);
}

// --- NATIVE SPAWN: vb.ue.uc static AddItemResult fonksiyonlari ---------------
// fha/nuh/olm: (int defId, ulong uid, int qty=1, bool=false) -> AddItemResult
// synth_cosmic.js yaklasimi: oyunun direkt item-add path'i, craft gerekmez.
// Her cagri unique uid ile -> sinirsiz item, her tiklama 1 yeni instance.
var _addFns = null;
function _initAddFns() {
    if (_addFns) return _addFns;
    // 4 AddItemResult adayi (fzn/c/ize/ouh) -- ayni uid -> gercek grant hangisiyse o atesler, dedup tek item
    _addFns = [
        ['s0', new NativeFunction(base.add(RVA.spawn_fha), 'int', ['int', 'uint64', 'int', 'int'])],
        ['s1', new NativeFunction(base.add(RVA.spawn_nuh), 'int', ['int', 'uint64', 'int', 'int'])],
        ['s2', new NativeFunction(base.add(RVA.spawn_3), 'int', ['int', 'uint64', 'int', 'int'])],
        ['s3', new NativeFunction(base.add(RVA.spawn_4), 'int', ['int', 'uint64', 'int', 'int'])],
    ];
    return _addFns;
}

function spawnNative(key) {
    key = key | 0;
    if (!ensureAttached()) return "thread attach yok";
    try {
        var fns = _initAddFns();
        var uid = genUid();
        var results = [];
        for (var i = 0; i < fns.length; i++) {
            try {
                var r = fns[i][1](key, uid, 1, 0);
                results.push(fns[i][0] + "=" + r);
            } catch (e) {
                results.push(fns[i][0] + "=ERR(" + e.message + ")");
            }
        }
        return "spawnNative key=" + key + " uid=" + uid.toString() + " | " + results.join(", ");
    } catch (e) { return "spawnNative hata: " + e; }
}

// --- Pinned key listesi (server sync'ten sonra otomatik geri eklenir) ------
var _pinnedKeys = [];
var _syncBypassActive = false;
var _bypassRunning = false;  // rekursif coruma

function activateSyncBypass() {
    if (_syncBypassActive) return "syncBypass zaten aktif, pinned=" + _pinnedKeys.length;
    _syncBypassActive = true;
    if (!_il2init()) return "il2cpp init basarisiz";
    if (!_iiClass) {
        _iiClass = _findClass("TaskbarHero", "InventoryItemData");
        if (_iiClass.isNull()) return "InventoryItemData class bulunamadi";
    }

    // grf/jsc/lbt/oaj/jvs = private internal array handler'lar.
    // Sunucu yeni envanter gonderdikten sonra bunlar cagirilir ve bezc guncellenir.
    // onLeave'de pinned key'leri geri ekle.
    var syncFns = [
        ["grf", RVA.wk_grf], ["jsc", RVA.wk_jsc], ["lbt", RVA.wk_lbt],
        ["oaj", RVA.wk_oaj], ["jvs", RVA.wk_jvs],
    ];
    var hooked = [];
    for (var i = 0; i < syncFns.length; i++) {
        (function(nm, rva) {
            try {
                Interceptor.attach(base.add(rva), {
                    onLeave: function() {
                        if (_bypassRunning || _pinnedKeys.length === 0) return;
                        _bypassRunning = true;
                        try {
                            for (var j = 0; j < _pinnedKeys.length; j++) {
                                try { _buildAndApply(_pinnedKeys[j]); } catch(e) {}
                            }
                            log("syncBypass:" + nm + " " + _pinnedKeys.length + " key geri eklendi");
                        } finally { _bypassRunning = false; }
                    }
                });
                hooked.push(nm);
            } catch(e) { log("bypass-hook-hata " + nm + ": " + e); }
        })(syncFns[i][0], syncFns[i][1]);
    }
    return "syncBypass aktif | hooked: " + hooked.join(",");
}

// --- Pin + hemen uygula (ana fonksiyon) -------------------------------------
function pinAndGrant(key) {
    key = key | 0;
    if (!ensureAttached()) return "thread attach yok";
    if (!_il2init()) return "il2cpp init basarisiz";
    if (!_iiClass) {
        _iiClass = _findClass("TaskbarHero", "InventoryItemData");
        if (_iiClass.isNull()) return "class bulunamadi";
    }
    _pinnedKeys.push(key);  // dupe izinli: her click = +1 inject after sync
    try {
        return directInject(key);
    } catch(e) { return "pinAndGrant hata: " + e; }
}

function clearPinned() {
    var n = _pinnedKeys.length;
    _pinnedKeys = [];
    return "temizlendi (" + n + " key silindi)";
}

// --- wk.bezc static listesini oku (debug) -----------------------------------
var _wkClass = null;
function readWkBezc() {
    ensureAttached();
    if (!_il2init()) return "il2cpp init basarisiz";
    try {
        if (!_wkClass) {
            _wkClass = _findClass("", "wk");
            if (_wkClass.isNull()) return "wk class bulunamadi";
        }
        if (!_il2.static_data) return "static_data export yok";
        var sd = _il2.static_data(_wkClass);
        if (sd.isNull()) return "static_data null";
        var bezc = sd.readPointer();
        if (bezc.isNull()) return "bezc null";
        var items = bezc.add(0x10).readPointer();
        var size  = bezc.add(0x18).readS32();
        var out = ["bezc.size=" + size];
        if (!items.isNull() && size > 0) {
            // ilk 3 + son 3 item'i goster (server vs inject karsilastirmasi icin)
            var indices = [];
            for (var i = 0; i < Math.min(3, size); i++) indices.push(i);
            if (size > 6) out.push("...");
            for (var i = Math.max(3, size - 3); i < size; i++) indices.push(i);
            for (var j = 0; j < indices.length; j++) {
                var idx = indices[j];
                var p = items.add(0x20 + idx * 8).readPointer();
                if (!p || p.isNull()) { out.push("[" + idx + "] null"); continue; }
                try {
                    var itemId  = p.add(0x30).readS32();
                    var keyPtr  = p.add(0x28).readPointer();
                    var keyStr  = readIL2CppString(keyPtr);
                    out.push("[" + idx + "] id=" + itemId + " key=" + keyStr);
                } catch(e) { out.push("[" + idx + "] err"); }
            }
        }
        return out.join("\n");
    } catch(e) { return "readWkBezc hata: " + e; }
}

// --- hookInternals: hangi fonksiyon item ekliyor/siliyor logla (debug) ------
var _internalsHooked = false;
function hookInternals() {
    if (_internalsHooked) return "zaten aktif";
    _internalsHooked = true;
    // Hem public hem private void(InventoryItemData[]) + void(InventoryItemData)
    var fns = [
        ["jvu",0x98D480,false], ["hmc",0x98A020,false],
        ["kuj",0x98EB10,true],  ["jvp",0x98CCD0,true],  ["jsj",0x98AD70,true],
        ["grf",0x989640,true],  ["jsc",0x98AA90,true],  ["lbt",0x98EE00,true],
        ["oaj",0x990760,true],  ["jvs",0x98D0C0,true],
    ];
    var ok = [];
    for (var i = 0; i < fns.length; i++) {
        (function(nm, rva, isArr) {
            try {
                Interceptor.attach(base.add(rva), { onEnter: function(args) {
                    try {
                        if (isArr) {
                            var cnt = args[0].isNull() ? 0 : args[0].add(0x18).readU32();
                            log("HOOK wk." + nm + " arr.len=" + cnt);
                            for (var j = 0; j < Math.min(cnt, 3); j++)
                                log("  [" + j + "] " + readItemPtr(args[0].add(0x20 + j*8).readPointer()));
                        } else {
                            log("HOOK wk." + nm + " " + readItemPtr(args[0]));
                        }
                    } catch(e) {}
                }});
                ok.push(nm);
            } catch(e) {}
        })(fns[i][0], fns[i][1], fns[i][2]);
    }
    return "hooklar: " + ok.join(",") + " | Item al/craft yap ve log'a bak";
}

// wk.jwc() -> int : wk envanterindeki GERCEK item sayisi (bezc listesi)
// wk.jvx() -> IReadOnlyList<InventoryItemData> : tum itemleri doner
var _jwcFn = null;
var _jvxFn = null;

function wkRealCount() {
    ensureAttached();
    if (!_jwcFn) _jwcFn = new NativeFunction(base.add(0x98E160), 'int', []);
    try { return _jwcFn(); } catch (e) { return "jwc hata: " + e; }
}

function wkItemCheck(key) {
    // wk.jwb(key) -> null=sahip degil, ptr=sahip
    try {
        var fn = new NativeFunction(base.add(RVA.wk_jwb), 'pointer', ['int']);
        var r = fn(key | 0);
        return r.isNull() ? "wk.jwb(" + key + ") = null (wk listesinde YOK)" :
                            "wk.jwb(" + key + ") = " + r + " (wk listesinde VAR)";
    } catch (e) { return "jwb hata: " + e; }
}

function grantConstruct(key) {
    // dump.cs dogrulandi: InventoryItemData { itemKey@0x28(string), itemId@0x30(int) }
    // .ctor() zorunlu: ObscuredString/ObscuredInt alanlarini init eder
    if (!ensureAttached()) return "thread attach yok";
    if (!_il2init()) return "il2cpp exportlari yok";
    try {
        if (!_iiClass) {
            _iiClass = _findClass("TaskbarHero", "InventoryItemData");
            if (_iiClass.isNull()) return "InventoryItemData class bulunamadi";
        }
        if (!_ctorFn) _ctorFn = new NativeFunction(base.add(RVA.ii_ctor), 'void', ['pointer']);
        if (!_copyFn) _copyFn = new NativeFunction(base.add(RVA.ii_copy), 'void', ['pointer']);
        if (!_jvuFn)  _jvuFn  = new NativeFunction(base.add(RVA.wk_jvu),  'void', ['pointer']);

        var obj = _il2.object_new(_iiClass);
        if (obj.isNull()) return "object_new null";

        _ctorFn(obj);   // ObscuredString/Int init (KRITIK - onceden eksikti)

        var keyStr = Memory.allocUtf8String("" + (key | 0));
        obj.add(0x28).writePointer(_il2.string_new(keyStr));  // itemKey (string)
        obj.add(0x30).writeInt(key | 0);                      // itemId  (int)

        _copyFn(obj);   // plain -> obscured anti-cheat alanlara kopyala
        _jvuFn(obj);    // wk.jvu(item) -> envantere ekle

        var inList = wkItemCheck(key);
        return "grantConstruct key=" + key + " jvu+nug tamamlandi | " + inList;
    } catch (e) { return "grantConstruct hata: " + e; }
}

// (int, ulong) imzali wk fonksiyonlari - hangisi "ekle" onu bulmak icin
var _directFns = [
    ["hxg", RVA.wk_hxg],
    ["mda", RVA.wk_mda],
    ["jvt", RVA.wk_jvt],
    ["mim", RVA.wk_mim],
    ["wm",  RVA.wk_wm],
];
function tryDirectGrant(key) {
    if (!ensureAttached()) return "thread attach yok";
    var uid = genUid();
    var r = [];
    for (var i = 0; i < _directFns.length; i++) {
        var name = _directFns[i][0], rva = _directFns[i][1];
        try {
            new NativeFunction(base.add(rva), 'void', ['int', 'uint64'])(key | 0, uid);
            r.push(name + ":OK");
        } catch (e) { r.push(name + ":ERR(" + e.message + ")"); }
    }
    return "directGrant key=" + key + " uid=" + uid.toString(16) + " -> " + r.join(", ");
}

// GRANT PROBE: craft/kutu sirasmda hangi wk grant fonksiyonu atesliyor?
var _grantProbeOn = false;
var _grantFired = [];

function installGrantProbe() {
    if (_grantProbeOn) {
        var snap = _grantFired.slice();
        _grantFired = [];
        return "fired: " + (snap.length ? snap.join(", ") : "(hic)") + " -- sayac sifirlandi";
    }
    _grantProbeOn = true;
    var targets = [
        ["jvu", RVA.wk_jvu],
        ["jvp", RVA.wk_jvp],
        ["jvq", RVA.wk_jvq],
        ["jsj", RVA.wk_jsj],
        ["kuj", RVA.wk_kuj],
        ["onj", RVA.wk_onj],
        ["oan", RVA.wk_oan],
        ["nhl", RVA.wk_nhl],
    ];
    var n = 0;
    targets.forEach(function (t) {
        try {
            Interceptor.attach(base.add(t[1]), {
                onEnter: function () {
                    log("[GRANT-PROBE] " + t[0] + " atesli!");
                    _grantFired.push(t[0]);
                }
            });
            n++;
        } catch (e) { log("[GRANT-PROBE] " + t[0] + " hook hata: " + e); }
    });
    return "grant probe kuruldu (" + n + " fonksiyon). Bir CRAFT/SENTEZ yap, sonra tekrar cagir -> hangi grant atesledi.";
}

function grantItem(key, builder, applier) {
    // jwb/hyq GETTER (sahip olunan item'i dondurur, unowned=null)
    // Sadece sahip olunan item'in RVA'sini bulmak icin kullan
    if (!ensureAttached()) return "thread attach yok";
    var bRva = (builder === "hyq") ? RVA.wk_hyq : RVA.wk_jwb;
    try {
        var build = new NativeFunction(base.add(bRva), 'pointer', ['int']);
        var ii = build(key | 0);
        if (ii.isNull()) return "grant: null (sahip degilsin ya da gecersiz key)";
        new NativeFunction(base.add(RVA.wk_jvu), 'void', ['pointer'])(ii);
        return "grantItem key=" + key + " build=" + builder + " -> jvu cagrildi";
    } catch (e) { return "grantItem hata: " + e; }
}

// =============================================================================
//  GENIS PROBE: verilen [{tag,name,rva}] listesindeki TUM metotlara tek-seferlik
//  log hook'u. Akis: wideHook(list) -> wideReset() -> oyunda craft/chest ac ->
//  log'da hangi metotlar atesledi gor. (probe_methods.json panel'den gelir)
// =============================================================================
var _wideCount = {};   // method -> kac kez atesledi (reset sonrasi)
var _wideTotal = 0;    // toplam fire (reset sonrasi)
var _wideOn = false;

function wideHook(list) {
    if (_wideOn) { _wideCount = {}; _wideTotal = 0; return "wide zaten kurulu, sayac sifirlandi (" + list.length + ")"; }
    var n = 0, fail = 0;
    for (var i = 0; i < list.length; i++) {
        (function (it) {
            try {
                Interceptor.attach(base.add(Number(it.rva)), {
                    onEnter: function () {
                        var k = it.tag + "." + it.name;
                        _wideTotal++;
                        var c = (_wideCount[k] || 0) + 1;
                        _wideCount[k] = c;
                        if (c <= 3) log("[wide] " + k + " @" + it.rva);   // ilk 3 fire
                    }
                });
                n++;
            } catch (e) { fail++; }
        })(list[i]);
    }
    Interceptor.flush();
    _wideOn = true;
    return "wide hook: " + n + " kuruldu / " + fail + " basarisiz. 'Wide Reset' -> craft/chest -> 'Wide Stats'.";
}


// =============================================================================
//  RPC (panel.py cagirir)
// =============================================================================
rpc.exports = {
    setDamageMult: function (v) { cfg.dmgMult = v; log("dmgMult=" + v); },
    setGodmode:    function (b) { cfg.godmode = !!b; log("godmode=" + cfg.godmode); },
    setGameSpeed:  function (v) {
        cfg.gameSpeed = v;
        onMain(function () { try { setTS(v); } catch (e) {} });
        log("gameSpeed=" + v);
    },
    setStageClear: function (b) { cfg.stageClear = !!b; if (!b) killDone = {}; log("stageClear=" + cfg.stageClear); },
    setKillBoss:   function (b) { cfg.killBoss = !!b; log("killBoss=" + cfg.killBoss); },
    // item spawn: once thread-attach + DOGRUDAN cagir (sahne bagimsiz);
    // attach yoksa ana-thread kuyruguna duser (eski yol, stage'de calisir).
    spawnItem:     function (itemKey, count) {
        count = count || 1;
        try {
            if (ensureAttached()) return doSpawn(itemKey | 0, count | 0);
            onMain(function () { doSpawn(itemKey | 0, count | 0); });
            return "kuyruga eklendi (attach yok, stage'de dener)";
        } catch (e) { return "spawn hata: " + e; }
    },
    itemCount:     function (itemKey) {
        try {
            ensureAttached();
            var inst = invInst();
            return inst.isNull() ? -1 : invCntFn(inst, itemKey | 0);
        } catch (e) { return -1; }
    },
    diag:          function () {
        var inst = ptr(0);
        try { inst = invInst(); } catch (e) {}
        return {
            attached: _attached,
            hasAttachExport: !!_threadAttach,
            invInstance: inst.toString(),
            queueLen: mainQueue.length,
        };
    },
    // --- Item Spawn (ana yontem: bezc'ye direkt raw write) ---
    pinAndGrant:        function (key) { try { return pinAndGrant(key|0); } catch(e) { return "hata: "+e; } },
    directInject:       function (key) { try { return directInject(key|0); } catch(e) { return "hata: "+e; } },
    // kaydedilmis listeyi toplu uygula: panel baglantida otomatik cagirir
    applyMany: function(keys) {
        if (!keys || !keys.length) return "bos liste";
        var ok = 0, fail = 0;
        for (var i = 0; i < keys.length; i++) {
            try { pinAndGrant(keys[i] | 0); ok++; } catch(e) { fail++; }
        }
        return "applyMany: " + ok + " OK / " + fail + " fail | pinned=" + _pinnedKeys.length;
    },
    activateSyncBypass: function ()    { try { return activateSyncBypass(); } catch(e) { return "hata: "+e; } },
    clearPinned:        function ()    { try { return clearPinned(); } catch(e) { return "hata: "+e; } },
    readWkBezc:         function ()    { try { return readWkBezc(); } catch(e) { return "hata: "+e; } },
    hookInternals:      function ()    { try { return hookInternals(); } catch(e) { return "hata: "+e; } },
    wkItemCheck:        function (key) { try { return wkItemCheck(key|0); } catch(e) { return "hata: "+e; } },
    wkRealCount:        function ()    { try { return wkRealCount(); } catch(e) { return "hata: "+e; } },
    installGrantProbe:  function ()    { try { return installGrantProbe(); } catch(e) { return "hata: "+e; } },
    spawnNative:        function (key) { try { return spawnNative(key|0); } catch(e) { return "hata: "+e; } },
    // setSynthSwap: keys=[itemId,...] = craft yapinca bu item'lardan biri gelir; null = kapat
    setSynthSwap: function(keys) {
        try {
            if (!keys || !keys.length) {
                _swapKeys = null; _swapFac = null;
                return "craft swap KAPALI";
            }
            if (!installSynthProbe()) {}  // probe zaten aktifse ignore
            _swapKeys = keys.map(function(k) { return k | 0; });
            _swapFac  = null;  // tum factory adaylarinda dene
            var test  = _lookup(_swapKeys[0]);
            var ok    = test ? " | lookup OK (" + _swapKeys[0] + ")" : " | UYARI: lookup null, craft yap lookup dogrulansin";
            return "craft swap AKTIF | " + _swapKeys.length + " item" + ok;
        } catch(e) { return "hata: "+e; }
    },
    getConfig:     function () { return cfg; },
    ping:          function () { return "agent canli"; },
};

// Sync bypass otomatik aktive edilmiyor -- directInject server round-trip tetiklemiyor.

log("yuklendi. base=" + base + "  (RPC hazir)");
