'use strict';
// runtime_harvest.js -- SADECE OKUMA. Runtime'dan cekilebilen HER seyi toplar:
// tum para birimleri+bakiye, aggregate istatistikler, canli HP/hasar, kahraman,
// ve tum sink'lerin call-graph backtrace'i. Oyunun kendi getter'lariyla DECODE eder.
var base = Process.getModuleByName("GameAssembly.dll").base;
var ga = Process.getModuleByName("GameAssembly.dll");
(function(){ try{ var d=ga.findExportByName("il2cpp_domain_get"),t=ga.findExportByName("il2cpp_thread_attach");
  if(d&&t) new NativeFunction(t,'pointer',['pointer'])(new NativeFunction(d,'pointer',[])()); }catch(e){} })();

var R = {
  iqv:0x8EE8B0, iqs:0x8EE800,          // va.tp gold
  vs_mt:0x96FDD0, vs_add:0x96E6C0,     // vs aggregate get/add
  edg:0xBF6E60, gpx:0xBFDB20,          // damage/kill
  lim_kno:0x9EDBE0, recipe:0x8B5BB0, jvu:0x98C4D0,
  sm_ihq:0x8A21D0,                     // StageManager.ihq (kill-odul dagitici) [0x8a233d-0x16d]
};
function il2str(p){ if(!p||p.isNull())return null; try{var l=p.add(0x10).readS32(); if(l<=0||l>256)return null; return p.add(0x14).readUtf16String(l);}catch(e){return null;} }

var currencies={}, hp=[], vsInst=null, aggregates=null, ihqSeen=0, dmgSamples=[];
var caught={}, counts={};
function chain(ctx){ var o=[]; try{ var bt=Thread.backtrace(ctx,Backtracer.ACCURATE); if(bt.length<2)bt=Thread.backtrace(ctx,Backtracer.FUZZY);
  for(var i=0;i<Math.min(bt.length,12);i++){var a=bt[i]; if(a.compare(base)>=0&&a.compare(base.add(0x8000000))<0)o.push("0x"+a.sub(base).toString(16));} }catch(e){} return o; }
function note(s,ctx,ex){ counts[s]=(counts[s]||0)+1; if(!caught[s])caught[s]=[]; if(caught[s].length>=4)return;
  var c=chain(ctx),k=c.join(","); for(var i=0;i<caught[s].length;i++)if(caught[s][i].k===k)return; caught[s].push({k:k,chain:c,extra:ex||""}); }

function install(){
  var iqsFn=new NativeFunction(base.add(R.iqs),'int64',['pointer']);
  Interceptor.attach(base.add(R.iqv),{onEnter:function(a){ var tp=a[0],ex="delta="+a[1]+" src="+a[2];
    try{var info=tp.add(0x10).readPointer(),key="?",nm="?"; if(!info.isNull()){key=info.add(0x30).readS32();nm=il2str(info.add(0x38).readPointer());}
      var bal=parseInt(iqsFn(tp).toString()); currencies[key]={name:nm,balance:bal,raw:tp.add(0x28).readS64().toString()}; ex+=" key="+key+" bal="+bal;}catch(e){}
    note("gold_iqv",this.context,ex); }});
  // vs aggregate: instance yakala
  Interceptor.attach(base.add(R.vs_add),{onEnter:function(a){ if(!vsInst)vsInst=a[0]; }});
  Interceptor.attach(base.add(R.vs_mt), {onEnter:function(a){ if(!vsInst)vsInst=a[0]; }});
  // damage: hero/mob + HP ham
  Interceptor.attach(base.add(R.edg),{onEnter:function(a){ try{var isH=a[0].add(0x100).readU8(),dmg=a[1].add(0x8).readFloat();
    if(dmgSamples.length<8)dmgSamples.push("isHero="+isH+" dmg="+dmg);
    if(isH&&hp.length<3){ var u=a[0]; hp.push("hero Unit@"+u+" b_isLive_raw="+u.add(0xD8).readS32()+" ObsF@0x104_hidden="+u.add(0x108).readS32()+" @0x118="+u.add(0x11C).readS32()); } }catch(e){}
    note("damage_edg",this.context,""); }});
  Interceptor.attach(base.add(R.gpx),{onEnter:function(a){ note("kill_gpx",this.context,""); }});
  Interceptor.attach(base.add(R.sm_ihq),{onEnter:function(a){ ihqSeen++; note("stage_ihq",this.context,"args0="+a[0]+" a1="+a[1]+" a2="+a[2]); }});
  Interceptor.attach(base.add(R.lim_kno),{onEnter:function(a){ note("lim_kno",this.context,"key="+a[1]); }});
  Interceptor.attach(base.add(R.recipe),{onEnter:function(a){ note("recipe",this.context,""); }});
  Interceptor.attach(base.add(R.jvu),{onEnter:function(a){ var e=""; try{e="id="+a[0].add(0x30).readS32();}catch(x){} note("jvu",this.context,e); }});
}

function dumpAggregates(){
  if(!vsInst) return null;
  var mt=new NativeFunction(base.add(R.vs_mt),'int64',['pointer','int','int']);
  var names=["MonsterKill","HeroDeath","GoldEarn","BoxObtain","ItemObtain","Synthesis","Alchemy","Crafting","Offering","Extraction","Decoration","Engraving","Inscription","StageClear","StageFail","PlayTime","BoxOpen"];
  var o={};
  for(var t=0;t<17;t++){ try{ o[names[t]]=parseInt(mt(vsInst,t,0).toString()); }catch(e){ o[names[t]]="err"; } }
  return o;
}

rpc.exports = {
  start:function(){ install(); return "harvest hooklari kuruldu. Oyunda: kill + craft + kutu ac + item al."; },
  report:function(){
    var rep={counts:counts, currencies:currencies, damageSamples:dmgSamples, heroHP:hp,
             aggregates:dumpAggregates(), ihqFired:ihqSeen, chains:{}};
    var ks=Object.keys(caught); for(var i=0;i<ks.length;i++) rep.chains[ks[i]]=caught[ks[i]].map(function(c){return {chain:c.chain,extra:c.extra};});
    return JSON.stringify(rep);
  }
};
console.log("[harvest] yuklendi base="+base);
