/* Same rules as server/app/recommend.py and advisory.py, so the demo works with no server. */
var DAY=864e5, iso=function(d){return new Date(d.getTime()-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)};
var plus=function(s,n){return new Date(Date.parse(s)+n*DAY).toISOString().slice(0,10)}, gap=function(a,b){return Math.round((Date.parse(b)-Date.parse(a))/DAY)};
var has=function(v){return v!==undefined&&v!==null};
function level(k,v){if(!has(v))return null;var l=D.LEVELS[k];return v<l[0]?'low':v>l[1]?'high':'medium'}
function rng(v,lo,hi,t){return v>=lo&&v<=hi?1:Math.max(0,1-(v<lo?lo-v:v-hi)/t)}
function climateFit(c,cl,water,stored){var y=c.perennial,temp=y?cl.year_temp:cl.mean_temp,rain=y?cl.year_rain:cl.rain_mm*Math.min(c.days,120)/120,
  usable=(y?rain:cl.rain_mm*Math.min(c.days,150)/120)*.75,lim=y?1.8:1.3,fit=Math.min(1,(usable+(y?D.SRC[water]*2:D.SRC[water]+stored))/c.water_mm),ex=rain/c.water_mm;
  if(c.humid)fit=Math.min(fit,rain/c.water_mm);if(ex>lim&&!c.wet)fit=Math.max(.15,1-(ex-lim)*.6);
  return{t:rng(temp,c.temp[0],c.temp[1],y?6:8),w:fit}}
function byScore(a,b){return b.score-a.score||(a.crop<b.crop?-1:1)}
function best(all,season,water,limit){var used={},out=[],key=function(r){return r.score+(D.COMMON.indexOf(r.crop)>=0?4:0)};
  all.filter(function(r){return r.plant_in.indexOf(season)>=0&&(!r.perennial||water!='rainfed'||season=='kharif')}).sort(function(a,b){return key(b)-key(a)||(a.crop<b.crop?-1:1)}).forEach(function(r){var n=used[r.group]||0;if(n<2&&out.length<limit){used[r.group]=n+1;out.push(r)}});
  return out.sort(byScore)}
function recommend(soil,cl,season,water,type){
  var miss=[],out=[],off=[];if(!['ph','n','p','k'].every(function(k){return has(soil[k])}))miss.push('soil_test');if(!cl)miss.push('climate');
  Object.keys(D.CROPS).forEach(function(name){var c=D.CROPS[name],f={};if(c.seasons.indexOf(season)<0&&!c.perennial)return off.push({crop:name,group:c.group,plant_in:c.seasons});
    if(has(soil.ph))f.ph=rng(soil.ph,c.ph[0],c.ph[1],1.8);
    var ns=[];['n','p','k'].forEach(function(k,i){var l=level(k,soil[k]);if(!l)return;var s={low:.45,medium:.8,high:1}[l],h=Math.min(1,(c.npk||D.NPK)[i]/[120,60,60][i]);ns.push(1-(1-s)*(.3+.7*h))});
    if(ns.length)f.nutrients=ns.reduce(function(a,b){return a+b})/ns.length;
    if(cl){var k=climateFit(c,cl,water,water=='rainfed'&&season=='rabi'?D.STORED[type]:0);f.temperature=k.t;f.water=k.w}
    else f.water=water!='rainfed'?Math.min(1,D.SRC[water]*(c.perennial?2:1)/c.water_mm):c.water_mm<=400?1:Math.max(.2,400/c.water_mm);
    if(type!='unknown')f.soil=c.soils.indexOf(type)>=0?1:.5;
    var ks=Object.keys(f),t=0,s=0;ks.forEach(function(k){t+=D.W[k];s+=D.W[k]*f[k]});s=s/t*(.5+.5*Math.min(1,Math.min.apply(0,ks.map(function(k){return f[k]}))/.5));
    out.push({crop:name,group:c.group,perennial:c.perennial,plant_in:c.seasons,score:Math.round(s*100),good:ks.filter(function(k){return f[k]>=.85}),weak:ks.filter(function(k){return f[k]<.6}),days:c.days,water_mm:c.water_mm,cost:c.cost,y:c.yield_t_ha.map(function(y){return Math.round(y*100/2.471)*10})})});
  out.sort(byScore);
  var tips=[];if(soil.ph<5.5)tips.push('add_lime');if(soil.ph>8.5)tips.push('add_gypsum');if(level('oc',soil.oc)=='low')tips.push('add_compost');if(soil.ec>2)tips.push('salty_soil');if(soil.zn<.6)tips.push('add_zinc');
  ['n','p','k'].forEach(function(k){if(level(k,soil[k])=='low')tips.push('low_'+k)});
  return{crops:best(out,season,water,5),all:out,off:off,tips:tips,missing:miss}}
function stagesOf(crop){var c=D.CROPS[crop];return c.perennial?D.PSTAGES:c.leafy?D.LSTAGES:D.STAGES}
function stageOf(crop,sow,today){var age=gap(sow,today),days=D.CROPS[crop].days;if(age<0)return{stage:'not_sown',age:age,days:days};
  var c=D.CROPS[crop],n=stagesOf(crop),e=c.perennial?[1]:c.leafy?D.LENDS:D.ENDSBY[crop]||D.ENDS;for(var i=0;i<e.length;i++)if(age<e[i]*days)return{stage:n[i],age:age,days:days};return{stage:n[n.length-1],age:age,days:days}}
function advice(o){var st=stageOf(o.crop,o.sow,o.today),s=st.stage,w=o.wx,items=[],T=o.today,add=function(kind,code,p,u){items.push({kind:kind,code:code,params:p||{},urgent:!!u})};
  var sum=function(n){return w.filter(function(d){return d.date>=T&&d.date<=plus(T,n)}).reduce(function(a,d){return a+d.rain},0)};
  if(s=='harvest')add('harvest','harvest_ready',{},1);
  if(s!='not_sown')(function(){
    if(s=='harvest')return add('irrigation','stop_before_harvest');if(!w)return add('irrigation','check_soil_no_forecast');
    var r3=Math.round(sum(2));if(o.crop=='rice'&&o.water!='rainfed'&&(s=='vegetative'||s=='flowering'))return r3>=20?add('irrigation','wait_for_rain',{rain:r3}):add('irrigation','rice_standing_water');
    var start=[o.irrigated||'',o.sow,plus(T,-14)].sort().pop(),raw=D.RAW[o.type],def=0,use=function(d){def=Math.max(0,def+d.et0*D.KC[s]-d.rain*.8)};
    w.forEach(function(d){if(d.date>start&&d.date<T)use(d)});def=Math.min(def,raw*1.5);
    if(def>=raw){if(r3*.8>=.6*def)return add('irrigation','wait_for_rain',{rain:r3});if(o.water=='rainfed')return add('irrigation','rainfed_dry',{},1);
      var mm=def/D.EFF[o.water];return add('irrigation','irrigate_now',{mm:Math.round(mm),litres:Math.round(mm*4047*o.acres/1000)*1000},1)}
    for(var i=0;i<w.length;i++)if(w[i].date>=T){use(w[i]);if(def>=raw)return o.water=='rainfed'?add('irrigation','rainfed_ok'):add('irrigation','irrigate_on',{date:plus(w[i].date,1)})}
    add('irrigation','enough_water')})();
  var c=D.CROPS[o.crop],parts=c.leafy?2:3,npk=['n','p','k'].map(function(k,i){return (c.npk||D.NPK)[i]*({low:1.25,high:.75}[level(k,o.soil[k])]||1)/2.471*o.acres}),fp={};
  var sb=['n','p','k'].every(function(k){return has(o.soil[k])}),hold=w?sum(1)>=20:false;
  if(c.perennial)add('fertilizer','perennial');
  else if(s=='not_sown'||s=='germination'){var dap=npk[1]/.46;add('fertilizer','basal',{dap:Math.round(dap),urea:Math.round(Math.max(0,(c.legume?npk[0]:npk[0]/parts)-dap*.18)/.46),mop:Math.round(npk[2]/.6),soil_based:sb,hold_for_rain:hold})}
  else if((s=='vegetative'||s=='flowering')&&!c.legume)add('fertilizer','top_dress_'+s,{urea:Math.round(npk[0]/parts/.46),soil_based:sb,hold_for_rain:hold});
  else add('fertilizer','none_now');
  if(s!='not_sown'&&s!='harvest'&&(!o.lastPhoto||gap(o.lastPhoto,T)>=7))add('protection','take_photo');
  if(w){var a=w.filter(function(d){return d.date>=T&&d.date<=plus(T,4)}),mx=function(k){return Math.max.apply(0,a.map(function(d){return d[k]}))};
    if(a.length){var tmin=Math.min.apply(0,a.map(function(d){return d.tmin})),hum=a.reduce(function(x,d){return x+d.humidity},0)/a.length;
      if(a.filter(function(d){var m=(d.tmax+d.tmin)/2;return d.humidity>=80&&m>=15&&m<=30}).length>=2&&['vegetative','flowering','maturity','bulking','establishing','bearing'].indexOf(s)>=0)add('protection','fungal_risk',{issue:D.FUNGAL[o.crop]||'leaf_spot'});
      if(mx('tmax')>=35&&hum<50)add('protection','hot_dry_pests');if(mx('rain')>=50)add('protection','heavy_rain',{rain:Math.round(mx('rain'))},1);if(mx('tmax')>=40)add('protection','heat',{temp:Math.round(mx('tmax'))},1);if(tmin<=4)add('protection','frost',{temp:Math.round(tmin)},1)}}
  return{stage:st,items:items,forecast:w?w.filter(function(d){return d.date>=T}):null}}
if(typeof module!='undefined')module.exports={recommend:recommend,advice:advice};
