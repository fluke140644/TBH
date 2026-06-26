var base = Process.getModuleByName("GameAssembly.dll").base;

var DMG = 213123.0;
var KILL_BOSS = false;

var gnrAddr = base.add(0xC05780);   // Monster.gpx(DamageInfo, bool) - hasar uygula
var gnr = new NativeFunction(gnrAddr, 'void', ['pointer', 'pointer', 'int']);

var dmgBuf = null;
var done = {};

Interceptor.attach(gnrAddr, {
    onEnter: function (a) {
        if (dmgBuf !== null) return;
        var src = a[1];
        if (src.isNull()) return;
        try {
            dmgBuf = Memory.alloc(0x40);
            Memory.copy(dmgBuf, src, 0x40);
            dmgBuf.add(0x20).writePointer(ptr(0));
            dmgBuf.add(0x08).writeFloat(DMG);
            dmgBuf.add(0x0C).writeU8(0);
            console.log("[+] DamageInfo yakalandi. Artik moblar doguda " + DMG + " yiyip oluyor.");
        } catch (e) { dmgBuf = null; }
    }
});

Interceptor.attach(base.add(0xC05610), {   // Monster.Update() - her frame, her mob icin
    onEnter: function (a) {
        if (dmgBuf === null) return;
        var self = a[0];
        var k = self.toString();
        if (done[k]) return;
        var isBoss = (self.add(0x3C0).readInt() === 1);   // Monster.MonsterType (EMonsterType.BOSS=1)
        if (isBoss && !KILL_BOSS) return;
        done[k] = 1;
        try { gnr(self, dmgBuf, 0); } catch (e) {}
    }
});

console.log("[+] Stage oto-temizle aktif (mob doguda " + DMG + " hasar). boss=" + KILL_BOSS);
console.log("[!] BASLARKEN 1 mob'u elle vur (DamageInfo yakalansin), sonra hepsi otomatik olur.");
