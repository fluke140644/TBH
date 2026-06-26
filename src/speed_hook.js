var base = Process.getModuleByName("GameAssembly.dll").base;

var GAME_SPEED = 5.0;   // oyun hizi carpani (1-10) - bat menusu "5x" ile uyumlu

var setTimeScale = new NativeFunction(base.add(0x46911D0), 'void', ['float']);
var getTimeScale = new NativeFunction(base.add(0x4691030), 'float', []);

setTimeScale(GAME_SPEED);
console.log("[SPEED] Time.timeScale = " + GAME_SPEED + "x set edildi");
console.log("[SPEED] Kontrol: " + getTimeScale());

var interval = setInterval(function() {
    var current = getTimeScale();
    if (current < GAME_SPEED - 0.1) {
        setTimeScale(GAME_SPEED);
        if (current > 0.05) {
            console.log("[SPEED] sifirlandi, tekrar " + GAME_SPEED + "x uygulandi");
        }
    }
}, 2000);

console.log("[+] " + GAME_SPEED + "x GAME SPEED aktif (Time.timeScale)");
