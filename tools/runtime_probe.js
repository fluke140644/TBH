'use strict';
// runtime_probe.js v3 -- SADECE OKUMA (hook ile pasif dinleme, class lookup yok).
// va.tp.iqs() (bakiye getter, UI cagirir) + iqv (degisim) hook'lanir; gercek
// para birimleri this'ten okunur: CurrencyInfoData(key,NameKey) + decoded bakiye. YAZMAZ.
var base = Process.getModuleByName("GameAssembly.dll").base;

var RVA = { iqs:0x8EE800, iqv:0x8EE8B0 };  // va.tp instance metotlari
function il2str(p){ if(!p||p.isNull())return null; try{var l=p.add(0x10).readS32(); if(l<=0||l>512)return null; return p.add(0x14).readUtf16String(l);}catch(e){return null;} }
function info(tp){ // tp=va.tp* -> {key,name}
  try{ var i=tp.add(0x10).readPointer(); if(i.isNull())return {key:"?",name:"?"};
       return {key:i.add(0x30).readS32(), name:il2str(i.add(0x38).readPointer())}; }
  catch(e){ return {key:"err",name:"err"}; }
}
function rawHidden(tp){ try{ return tp.add(0x28).readS64().toString(); }catch(e){ return "?"; } }

var seen = {};   // currencyKey -> son gozlem
var fired = { iqs:0, iqv:0 };

function install(){
  var iqsHook = Interceptor.attach(base.add(RVA.iqs), {
    onEnter:function(a){ this.tp=a[0]; },
    onLeave:function(ret){
      fired.iqs++;
      try{ var inf=info(this.tp); var bal=ret.toInt32? ret.toString(): ret.toString();
        // ret int64
        var n = parseInt(ret.toString());
        seen[inf.key] = {name:inf.name, balance:n, raw:rawHidden(this.tp), via:"iqs"}; }catch(e){}
    }
  });
  var iqvHook = Interceptor.attach(base.add(RVA.iqv), {
    onEnter:function(a){ this.tp=a[0]; this.delta=a[1]; this.src=a[2]; },
    onLeave:function(ret){
      fired.iqv++;
      try{ var inf=info(this.tp); var n=parseInt(ret.toString());
        seen[inf.key] = {name:inf.name, balance:n, raw:rawHidden(this.tp), via:"iqv(delta="+this.delta+",src="+this.src+")"}; }catch(e){}
    }
  });
  return [iqsHook,iqvHook];
}

rpc.exports = {
  start: function(){ install(); return "hook kuruldu (iqs+iqv). 2-3 sn oyunda gez/menu ac, sonra report()."; },
  report: function(){
    var out=["fired: iqs="+fired.iqs+" iqv="+fired.iqv, "--- gorulen para birimleri ---"];
    var keys=Object.keys(seen);
    if(!keys.length) out.push("(hic yakalanmadi - UI'da bakiye gosteren ekrana gec, kill yap)");
    for(var i=0;i<keys.length;i++){ var s=seen[keys[i]];
      out.push("key="+keys[i]+"  name="+s.name+"  BAKIYE="+s.balance+"  (raw_obscured="+s.raw+")  ["+s.via+"]"); }
    return out.join("\n");
  }
};
console.log("[probe v3] yuklendi base="+base);
