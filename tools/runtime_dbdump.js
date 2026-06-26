'use strict';
// runtime_dbdump.js v2 -- SADECE OKUMA. bal/ban/vs instance'larini HOOK ile yakalar
// (UI acilinca ateser), sonra save agaci + envanter + master DB + aggregate doker.
var base = Process.getModuleByName("GameAssembly.dll").base;
var ga = Process.getModuleByName("GameAssembly.dll");
(function(){ try{ var d=ga.findExportByName("il2cpp_domain_get"),t=ga.findExportByName("il2cpp_thread_attach");
  if(d&&t) new NativeFunction(t,'pointer',['pointer'])(new NativeFunction(d,'pointer',[])()); }catch(e){} })();

function il2str(p){ if(!p||p.isNull())return null; try{var l=p.add(0x10).readS32(); if(l<=0||l>256)return null; return p.add(0x14).readUtf16String(l);}catch(e){return null;} }
function listInfo(p){ if(!p||p.isNull())return null; try{ var it=p.add(0x10).readPointer(); var sz=p.add(0x18).readS32(); if(sz<0||sz>1000000)return null; return {items:it,size:sz}; }catch(e){ return null; } }
function elem(items,i){ return items.add(0x20+i*8).readPointer(); }
// .NET/IL2CPP Dictionary<K,V>: buckets@0x10, entries@0x18, count@0x20 (free dahil), version@0x2C
function dictCount(p){ if(!p||p.isNull())return -1; try{ var c=p.add(0x20).readS32(); if(c>=0&&c<500000)return c; }catch(e){}
  try{ var c2=p.add(0x18).readS32(); if(c2>=0&&c2<500000)return c2; }catch(e){} return -2; }

var balI=null, banI=null, vsI=null;
function cap(rva, set){ try{ Interceptor.attach(base.add(rva), { onEnter:function(a){ set(a[0]); } }); }catch(e){} }
function install(){
  // bal getter'lari -> bal instance (UI item/gear/hero acinca)
  [0xA70980,0xA78A90,0xA6F5A0,0xA7B190,0xA7C100,0xA7BF20,0xA82320,0xA7C490,0xA6F5A0]
    .forEach(function(r){ cap(r,function(p){ if(!balI)balI=p; }); });
  // ban -> save manager instance (genis: ES3 yazma izy + tum public/save metotlari)
  [0xA8A930,0xA877A0,0xA90190,0xA87000,0xA89C10,0xA8C8A0,0xA92250,0xA8A370,0xA93C80,0xA91F70,
   0xA90A90,0xA8E7F0,0xA87E70,0xA8EB00,0xA8F1F0,0xA8F3D0,0xA89DC0,0xA880B0,0xA8BA00,0xA906E0,0xA8C940]
    .forEach(function(r){ cap(r,function(p){ if(!banI)banI=p; }); });
  // vs -> aggregate instance
  [0x96FDD0,0x96E6C0,0x96BE20].forEach(function(r){ cap(r,function(p){ if(!vsI)vsI=p; }); });
}

function dumpSave(){
  if(!banI) return {error:"ban yakalanmadi (oyunda bir sey kaydet/menude gez)"};
  var psd=banI.add(0x28).readPointer();
  if(psd.isNull()) return {error:"PlayerSaveData null"};
  var o={};
  var cur=listInfo(psd.add(0x48).readPointer()), C=[];
  if(cur) for(var i=0;i<Math.min(cur.size,40);i++){ var e=elem(cur.items,i); if(!e.isNull()) C.push({key:e.add(0x10).readS32(), qty:e.add(0x18).readS64().toString()}); }
  o.currencies=C;
  var her=listInfo(psd.add(0x50).readPointer()), H=[];
  if(her) for(var i=0;i<Math.min(her.size,50);i++){ var e=elem(her.items,i); if(!e.isNull()) H.push({heroKey:e.add(0x10).readS32(),level:e.add(0x14).readS32(),exp:e.add(0x1C).readFloat(),ap:e.add(0x20).readS32(),unlock:e.add(0x18).readU8()}); }
  o.heroes=H;
  var it=listInfo(psd.add(0xA0).readPointer());
  o.itemSaveCount=it?it.size:-1;
  var ag=listInfo(psd.add(0xA8).readPointer()), A=[];
  if(ag) for(var i=0;i<Math.min(ag.size,80);i++){ var e=elem(ag.items,i); if(!e.isNull()) A.push({type:e.add(0x10).readS32(),sub:e.add(0x14).readS32(),val:e.add(0x18).readS64().toString()}); }
  o.aggregates=A;
  return o;
}
function dumpDB(){
  if(!balI) return {error:"bal yakalanmadi (Envanter/Forge/Hero ekrani ac)"};
  var m={item:0x28,gear:0x38,level:0x88,skill:0x90,hero:0xA8,grade:0xE0,attr:0x108,material:0x148,buff:0x168,sound:0x178,rune:0x180,pet:0x1C0};
  var o={};
  for(var k in m){ try{ o[k]=dictCount(balI.add(m[k]).readPointer()); }catch(e){ o[k]="err"; } }
  return o;
}
function dumpAgg(){
  if(!vsI) return null;
  var mt=new NativeFunction(base.add(0x96FDD0),'int64',['pointer','int','int']);
  var nm=["MonsterKill","HeroDeath","GoldEarn","BoxObtain","ItemObtain","Synthesis","Alchemy","Crafting","Offering","Extraction","Decoration","Engraving","Inscription","StageClear","StageFail","PlayTime","BoxOpen"];
  var o={}; for(var t=0;t<17;t++){ try{ o[nm[t]]=parseInt(mt(vsI,t,0).toString()); }catch(e){ o[nm[t]]="err"; } } return o;
}

rpc.exports = {
  start:function(){ install(); return "hooklar kuruldu. Oyunda: ENVANTER + HERO + FORGE/SHOP ac, biraz gez."; },
  status:function(){ return "bal="+(balI?balI:"YOK")+" ban="+(banI?banI:"YOK")+" vs="+(vsI?vsI:"YOK"); },
  dump:function(){ var r={};
    try{r.save=dumpSave();}catch(e){r.save={error:""+e};}
    try{r.db=dumpDB();}catch(e){r.db={error:""+e};}
    try{r.aggregates=dumpAgg();}catch(e){r.aggregates={error:""+e};}
    return JSON.stringify(r); }
};
console.log("[dbdump v2] yuklendi base="+base);
