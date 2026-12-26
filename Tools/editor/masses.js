// White models keep their local rings separate from playable, floor-based outlines.
const originals=new Map(),massCache=new WeakMap();
const massKinds={building:'主体建筑',support:'配套与附楼',structure:'构筑物',outside:'周边建筑'};
function initMasses(project){
 originals.clear();
 for(const o of project.originals||[])originals.set(o.source,o);
 if(!project.survey||groups.includes('masses'))return;
 groups.unshift('masses');expanded.add('masses');
 $('massFilters').hidden=false;
 $('massAlpha').oninput=redraw;
 $('massFilter').onchange=()=>{
  hidden.delete('masses');expanded.add('masses');
  if(mode==='batch')return batchRefresh();
  if(sel?.k==='masses'&&!showMass(obj()))pick(null);
  else{tree();draw()}
 };
 $('search').placeholder='搜索楼名、编号或类型'
}
const localToMap=(m,p)=>plus(m.position,rotate(p,m.rotation));
const mapToLocal=(m,p)=>rotate(minus(p,m.position),-m.rotation).map(v=>Math.round(v*1000)/1000);
const massSignature=m=>str([m.name,m.kind,m.position,m.rotation,m.height,m.rings]);
function shape(m){
 if(massCache.has(m))return massCache.get(m);
 const rings=m.rings.map(r=>r.map(p=>localToMap(m,p))),path=new Path2D();
 let l=Infinity,b=Infinity,r=-Infinity,t=-Infinity;
 for(const ring of rings){
  for(const [i,[x,y]] of ring.entries()){
   if(i)path.lineTo(x,y);else path.moveTo(x,y);
   l=Math.min(l,x);r=Math.max(r,x);b=Math.min(b,y);t=Math.max(t,y)
  }
  path.closePath()
 }
 const original=originals.get(m.source);
 const info={rings,path,l,b,r,t,changed:!!original&&massSignature(original)!==massSignature(m)};
 massCache.set(m,info);return info
}
function showMass(m){
 const f=$('massFilter').value;
 return f==='all'||m.kind===f||(f==='walls'&&m.method==='walls')||
  (f==='changed'&&shape(m).changed)||(f==='open'&&!m.reviewed)||(f==='done'&&m.reviewed)
}
function massColor(m){
 return m.reviewed?'#007968':shape(m).changed?'#3778ae':m.method==='walls'?'#b25b20':'#48637a'
}
function massLabel(m){
 return (m.reviewed?'已复核':shape(m).changed?'已修改':'未复核')+' · '+
  (m.method==='walls'?'外墙推断':'网格投影')
}
function focusMass(i){
 const m=data.masses[i],{l,b,r,t}=shape(m);
 if(!showMass(m))$('massFilter').value='all';
 focusSite=null;
 focusMap(m.position.slice(0,2),Math.min(12,(W-88)/Math.max(r-l,10),(H-162)/Math.max(t-b,10)));
 pick('masses',i)
}
function drawMasses(){
 if(!survey||hidden.has('masses'))return;
 const list=data.masses||[],active=sel?.k==='masses'?sel.i:-1;
 const opacity=$('massAlpha').value/100;
 ctx.save();ctx.translate(ox,oy);ctx.scale(zoom,-zoom);
 for(let i=0;i<=list.length;i++){
  if(i===active)continue;
  const index=i===list.length?active:i,m=list[index];
  if(!m)continue;
  if(index!==active&&!showMass(m))continue;
  const g=shape(m),on=index===active;
  if(ox+g.r*zoom<0||ox+g.l*zoom>W||oy-g.b*zoom<0||oy-g.t*zoom>H)continue;
  ctx.fillStyle=on?'#9be9d9':m.reviewed?'#bef2da':g.changed?'#bddfff':m.method==='walls'?'#ffdeb0':'#fff';
  ctx.strokeStyle=on?'#00695c':massColor(m);
  ctx.globalAlpha=on?opacity*.57:opacity;
  ctx.fill(g.path,'evenodd');
  ctx.globalAlpha=1;ctx.lineWidth=(on?2.5:zoom<1?1:1.6)/zoom;ctx.stroke(g.path)
 }
 ctx.restore()
}
function hitMass(p){
 if(!survey||hidden.has('masses'))return;
 const list=data.masses||[];
 for(let i=list.length-1;i>=0;i--){
  const m=list[i],g=shape(m);
  if(p[0]<g.l||p[0]>g.r||p[1]<g.b||p[1]>g.t||!showMass(m))continue;
  // Canvas is scaled for the device. Hit-test the stored path in model units.
  ctx.save();ctx.resetTransform();const inside=ctx.isPointInPath(g.path,p[0],p[1],'evenodd');ctx.restore();
  if(inside)return {k:'masses',i}
 }
}
function missingMasses(){
 const present=new Set((data.masses||[]).map(m=>m.source));
 return [...originals.values()].filter(m=>!present.has(m.source))
}
function massSummary(section,row,note){
 const s=section('白模复核'),list=data.masses||[],done=list.filter(m=>m.reviewed).length;
 const changed=list.filter(m=>shape(m).changed).length,missing=missingMasses();
 const status=el('div',done+' / '+list.length+' 已复核　·　'+changed+' 已修改','mass-summary');
 const bar=el('progress');bar.max=list.length||1;bar.value=done;s.append(status,bar);
 const walls=list.filter(m=>m.method==='walls'&&!m.reviewed).length;
 const next=btn('下一栋',()=>focusMass(list.findIndex(m=>!m.reviewed)));next.disabled=done===list.length;
 const review=btn('外墙推断 '+walls,()=>focusMass(list.findIndex(m=>m.method==='walls'&&!m.reviewed)));
 review.disabled=!walls;row(s,next,review);
 if(missing.length){
  row(s,btn('补入缺失白模 '+missing.length,async()=>{
   if(!await ask('补入白模','仅补入缺失的 '+missing.length+' 个来源，包括曾删除的对象。已有白模和手工绘制内容将保留。'))return;
   change(()=>{(data.masses??=[]).push(...clone(missing));hidden.delete('masses');$('massFilter').value='all'})
  }))
 }else if(!originals.size)note(s,'运行 Tools/Launchers/JiadingBuildings.bat 可生成原始白模参考数据。')
}
function massPanel(m,s,f,section,row,note){
 f('建筑名称',m.name,v=>m.name=v,{text:true,full:true});
 f('类别',m.kind,v=>m.kind=v,{choices:massKinds,full:true});
 for(const [i,key] of ['中心 X · m','中心 Y · m','基底 Z · m'].entries())f(key,m.position[i],v=>m.position[i]=v);
 f('总高 · m',m.height,v=>m.height=v);
 f('旋转偏移 · °',m.rotation,v=>m.rotation=v);
 f('人工复核',m.reviewed?'yes':'no',v=>m.reviewed=v==='yes',{choices:{no:'待复核',yes:'已复核'}}).id='reviewState';
 const caption=el('small',null,'mass-caption');caption.id='massCaption';s.append(caption);
 const view=el('canvas');view.id='solid';view.width=440;view.height=200;s.append(view);
 const next=btn('下一栋待复核',()=>{
  const list=data.masses;
  for(let step=1;step<list.length;step++){
   const i=(sel.i+step)%list.length;
   if(!list[i].reviewed)return focusMass(i)
  }
  toast('没有其他待复核白模')
 });
 row(s,btn('居中查看',()=>focusMass(sel.i)),next);
 const idx=sel.ring??0,ring=m.rings[idx],n=ring.length;
 point=clamp(point,0,n-1);
 const box=section('顶点 '+(point+1)+' / '+n),g=fields(box);box.id='massVertex';
 if(m.rings.length>1)g('轮廓',String(idx),v=>{sel.ring=Number(v);point=0;panel();draw()},
  {choices:Object.fromEntries(m.rings.map((_,i)=>[i,i?'内院 '+i:'外轮廓'])),full:true});
 for(const j of [0,1]){
  g('XY'[j]+' · m',round(localToMap(m,ring[point])[j]),v=>{
   const p=localToMap(m,ring[point]);p[j]=v;ring[point]=mapToLocal(m,p)
  })
 }
 const nav=d=>{point=(point+d+n)%n;panel();draw()};
 row(box,btn('上一点',()=>nav(-1)),btn('下一点',()=>nav(1)));
 const ins=btn('插入中点',()=>change(()=>{
  ring.splice(point+1,0,mid(ring[point],ring[(point+1)%n]).map(round));point++
 }));
 const del=btn('删除顶点',()=>change(()=>ring.splice(point,1)));
 ins.disabled=n>=128;del.disabled=n<=3;row(box,ins,del);
 if(idx>0)row(box,btn('删除此内院',async()=>{
  if(!await ask('删除内院','删除“'+m.name+'”的内院 '+idx+'，保留外轮廓。可用 Ctrl+Z 撤销。'))return;
  change(()=>{m.rings.splice(idx,1);sel.ring=0;point=0})
 },'danger'));
 note(box,'可拖动楼体或当前轮廓的顶点。旋转相对原模型顺时针计算。');
 const src=section('模型来源');
 note(src,m.source);
 const restore=btn('恢复原模型',async()=>{
  if(!await ask('恢复单栋白模','将恢复本栋的轮廓、名称、高度、位置和复核状态。可撤销。'))return;
  change(()=>{data.masses[sel.i]=clone(originals.get(m.source));sel.ring=0;point=0})
 });
 restore.disabled=!originals.has(m.source);
 row(src,restore,btn('删除白模',remove,'danger'));
 refreshMassPanel(m)
}
function refreshMassPanel(m){
 const view=$('solid');if(!view)return;
 $('reviewState').value=m.reviewed?'yes':'no';
 const vertex=handles()[point];
 if(vertex)$('massVertex').querySelectorAll('input').forEach((e,i)=>e.value=round(vertex[i]));
 $('massCaption').textContent=massLabel(m)+' · '+uePosition(m.position);
 // Small oblique extrusion, drawn only for the selected object.
 const c=view.getContext('2d'),h=Math.max(.1,m.height);
 const rings=shape(m).rings.map(r=>r.map(([x,y])=>[.94*x+.342*y,.171*x-.47*y]));
 const all=rings.flat(),xs=all.map(p=>p[0]),ys=all.map(p=>p[1]);
 const l=Math.min(...xs),r=Math.max(...xs),u=Math.min(...ys)-h,b=Math.max(...ys);
 const k=Math.min(396/(r-l),176/(b-u));
 c.resetTransform();c.clearRect(0,0,440,200);c.translate(220,100);c.scale(k,k);c.translate(-(l+r)/2,-(b+u)/2);
 c.lineWidth=1.2/k;c.strokeStyle='#70909a';c.lineJoin='round';
 const sides=[],roof=new Path2D();
 for(const ring of rings){
  for(const [i,[x,y]] of ring.entries()){
   const [a,b]=ring[(i+1)%ring.length];
   sides.push([x,y,a,b]);
   if(i)roof.lineTo(x,y-h);else roof.moveTo(x,y-h)
  }
  roof.closePath()
 }
 for(const [x,y,a,b] of sides.sort((s,t)=>s[1]+s[3]-t[1]-t[3])){
  c.beginPath();c.moveTo(x,y);c.lineTo(a,b);c.lineTo(a,b-h);c.lineTo(x,y-h);c.closePath();
  c.fillStyle=(a-x)*(b-y)>0?'#b4cbd2':'#d7e5e7';c.fill();c.stroke()
 }
 c.fillStyle='#fff';c.fill(roof,'evenodd');c.stroke(roof)
}
