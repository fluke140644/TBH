var base = Process.getModuleByName("GameAssembly.dll").base;
console.log("[*] GameAssembly base: " + base);

var DMG_MULT = 1000;   // moblara verilen hasar carpani

Interceptor.attach(base.add(0xBFE930), {   // Unit.edg(DamageInfo, bool) - Hero+Monster ortak
    onEnter: function(args) {
        try {
            var isHero = args[0].add(0x100).readU8();
            var ptr = args[1];
            var original = ptr.add(0x08).readFloat();
            if (original > 0 && original < 99999) {
                if (isHero) {
                    ptr.add(0x08).writeFloat(0);
                } else {
                    ptr.add(0x08).writeFloat(original * DMG_MULT);
                }
            }
        } catch(e) {}
    }
});
console.log("[+] edg " + DMG_MULT + "x DMG / 0x hero aktif (@0xBFE930)");

var ebdFn = new NativeFunction(base.add(0x8316A0), 'void', ['pointer', 'float', 'pointer', 'int', 'pointer']);  // bl.edb/ddz/nnj/cey(float,Unit,EDamageType,Action)
var ebdHook = new NativeCallback(function(self, dmg, attacker, dmgType, cb) {
    try {
        var unitPtr = self.add(0x50).readPointer();
        var isHero = 0;
        try { isHero = unitPtr.add(0x100).readU8(); } catch(e2) {}
        if (isHero) {
            ebdFn(self, 0, attacker, dmgType, cb);
        } else {
            ebdFn(self, dmg, attacker, dmgType, cb);
        }
    } catch(e) {
        ebdFn(self, dmg, attacker, dmgType, cb);
    }
}, 'void', ['pointer', 'float', 'pointer', 'int', 'pointer']);
Interceptor.replace(base.add(0x8316A0), ebdHook);
console.log("[+] bl trap hasar blok aktif (@0x8316A0)");

var paGoqHook = new NativeCallback(function(self, dmg, attacker) {
}, 'void', ['pointer', 'float', 'pointer']);
Interceptor.replace(base.add(0xC1A240), paGoqHook);
console.log("[+] pd.grc hero hasar blok aktif (@0xC1A240)");

console.log("=== TBH Trainer: " + DMG_MULT + "x DMG | 0x Hasar ===");
