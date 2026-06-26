'use strict';
// runtime_intel.js -- SADECE OKUMA. Kilit "sink" fonksiyonlarina backtrace koyar
// (ne neyi cagirdi = gercek call graph) + canli degerleri (para birimleri) yakalar.
// Yakalanan adresler RVA olarak doner; tools/translate_intel.py script.json ile isimlendirir.
var base = Process.getModuleByName("GameAssembly.dll").base;
var ga = Process.getModuleByName("GameAssembly.dll");

// thread attach (degeri okuyan/decode eden managed cagrilar icin)
(function(){ try{ var d=ga.findExportByName("il2cpp_domain_get"),t=ga.findExportByName("il2cpp_thread_attach");
  if(d&&t) new NativeFunction(t,'pointer',['pointer'])(new NativeFunction(d,'pointer',[])()); }catch(e){} })();

// 2026-06-25 dump RVA'lari -- hooklanacak SINK'ler (sonuc noktalari)
var SINKS = {
  gold_iqv:      0x8EE8B0,  // va.tp.iqv(long,EGoldCurrencySource) - para degisimi
  damage_edg:    0xBF6E60,  // Unit.edg(DamageInfo,bool) - hasar girisi
  kill_gpx:      0xBFDB20,  // Monster.gpx - oldurucu hasar
  lim_kno:       0x9EDBE0,  // LocalInventoryManager.kno - local item ekle
  recipe_exec:   0x8B5BB0,  // va.Cube.imr - craft executor
  inv_apply_jvu: 0x98C4D0,  // wm.jvu(InventoryItemData) - tek item apply
};

var caught = {};   // sink -> [ {chain:[rva...], extra:str} ]  (unique chain)
var counts = {};

function rvaChain(ctx){
  var out=[];
  try{
    var bt = Thread.backtrace(ctx, Backtracer.ACCURATE);
    if(bt.length<2) bt = Thread.backtrace(ctx, Backtracer.FUZZY);
    for(var i=0;i<Math.min(bt.length,14);i++){
      var a=bt[i];
      if(a.compare(base)>=0 && a.compare(base.add(0x8000000))<0)  // modul ici
        out.push("0x"+a.sub(base).toString(16));
    }
  }catch(e){}
  return out;
}

function note(sink, ctx, extra){
  counts[sink]=(counts[sink]||0)+1;
  if(!caught[sink]) caught[sink]=[];
  if(caught[sink].length>=6) return;            // sink basina max 6 unique chain
  var chain=rvaChain(ctx);
  var key=chain.join(",");
  for(var i=0;i<caught[sink].length;i++) if(caught[sink][i].k===key) return;
  caught[sink].push({k:key, chain:chain, extra:extra||""});
}

function il2str(p){ if(!p||p.isNull())return null; try{var l=p.add(0x10).readS32(); if(l<=0||l>256)return null; return p.add(0x14).readUtf16String(l);}catch(e){return null;} }

function install(){
  // gold: this=va.tp, delta=a1, src=a2 ; CurrencyInfoData key+name
  Interceptor.attach(base.add(SINKS.gold_iqv), { onEnter:function(a){
    var tp=a[0], extra="delta="+a[1]+" src="+a[2];
    try{ var info=tp.add(0x10).readPointer(); if(!info.isNull()) extra+=" curKey="+info.add(0x30).readS32()+" name="+il2str(info.add(0x38).readPointer()); }catch(e){}
    note("gold_iqv", this.context, extra);
  }});
  // damage: a0=Unit, a1=DamageInfo -> isHero + OriginDamage
  Interceptor.attach(base.add(SINKS.damage_edg), { onEnter:function(a){
    var extra="";
    try{ extra="isHero="+a[0].add(0x100).readU8()+" dmg="+a[1].add(0x8).readFloat(); }catch(e){}
    note("damage_edg", this.context, extra);
  }});
  Interceptor.attach(base.add(SINKS.kill_gpx), { onEnter:function(a){ note("kill_gpx", this.context, ""); }});
  Interceptor.attach(base.add(SINKS.lim_kno), { onEnter:function(a){ note("lim_kno", this.context, "key="+a[1]); }});
  Interceptor.attach(base.add(SINKS.recipe_exec), { onEnter:function(a){ note("recipe_exec", this.context, ""); }});
  Interceptor.attach(base.add(SINKS.inv_apply_jvu), { onEnter:function(a){
    var extra=""; try{ extra="id="+a[0].add(0x30).readS32(); }catch(e){}
    note("inv_apply_jvu", this.context, extra);
  }});
}

rpc.exports = {
  start: function(){ install(); return "intel hooklari kuruldu. Oyunda: kill yap, item al, craft yap, kutu ac. Sonra report()."; },
  report: function(){
    var o={counts:counts, chains:{}};
    var ks=Object.keys(caught);
    for(var i=0;i<ks.length;i++){
      o.chains[ks[i]] = caught[ks[i]].map(function(c){ return {chain:c.chain, extra:c.extra}; });
    }
    return JSON.stringify(o);
  }
};
console.log("[intel] yuklendi base="+base);
