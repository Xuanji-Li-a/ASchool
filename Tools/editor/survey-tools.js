// Map-only gestures. Object identities are valid until history/load replaces the dataset.
const brushWidths={drive:6,walk:2.2,trail:2,bridge:7};
let brushKind='trail',brushTolerance=.45,joinStroke=true,batchScope='roads';
const selected=new Set();
function surveyTools(){
 document.querySelector('.version').textContent='V0.5.7';
 for(const [key,label] of [['batch','多选'],['brush','画笔']]){
  const b=btn(label,()=>setMode(key),'',key);
  b.dataset.mode=key;b.title=key==='brush'?'按住拖动画路径 (B)':'点选或框选 (M)';
  $('tools').querySelector('[data-mode=pan]').after(b)
 }
}
function choice(host,title,id,values,current,onChange){
 const label=el('label',title),select=el('select');select.id=id;
 for(const [key,name] of Object.entries(values))select.add(new Option(name,key));
 select.value=current;select.onchange=()=>{onChange(select.value);select.blur()};
 label.append(select);host.append(label)
}
function brushPanel(section,row,note){
 const s=section('路径画笔'),g=el('div',null,'fields');s.append(g);
 choice(g,'道路类型','brushKind',routeKinds,brushKind,v=>{brushKind=v;panel()});
 const width=el('input'),l=el('label','路宽 · m');
 Object.assign(width,{type:'number',id:'brushWidth',value:brushWidths[brushKind],min:.3,max:60,step:.1});
 width.onchange=()=>{width.value=brushWidths[brushKind]=clamp(round(width.valueAsNumber||brushWidths[brushKind]),.3,60)};
 l.append(width);g.append(l);
 choice(g,'简化精度','brushTolerance',{'.2':'精细 · 0.2 m','.45':'标准 · 0.45 m','1':'平滑 · 1 m'},String(brushTolerance).replace(/^0/,''),v=>brushTolerance=+v);
 const join=el('input'),j=el('label','吸附同类端点');
 Object.assign(join,{type:'checkbox',checked:joinStroke});join.onchange=()=>joinStroke=join.checked;
 j.prepend(join);g.append(j);
 note(s,'按住左键描线，松开完成一段。可以接着画，Ctrl+Z 撤回上一笔。');
 note(s,'画笔保留小数坐标，忽略 1 m 网格。画好的路段可在提取路网中选中、调宽和修改节点。');
 row(s,btn('结束绘制',()=>pick(null)),btn('多选复核',()=>setMode('batch'),'primary'))
}
// Iterative Ramer–Douglas–Peucker simplification avoids recursion on long strokes.
function simplifyStroke(ps,tol){
 const keep=new Set([0,ps.length-1]),stack=[[0,ps.length-1]];
 while(stack.length){
  const [a,b]=stack.pop();let high=tol,idx=-1;
  for(let i=a+1;i<b;i++){
   const d=distanceToLine(ps[i],ps[a],ps[b]);
   if(d>high){high=d;idx=i}
  }
  if(idx!==-1){keep.add(idx);stack.push([a,idx],[idx,b])}
 }
 return ps.filter((_,i)=>keep.has(i))
}
function brushPoint(p){return p.map((v,i)=>clamp(round(v),-size()[i]/2,size()[i]/2))}
function strokeEnd(p){
 if(!joinStroke||hidden.has(ROAD)||disabledKinds.has(brushKind)||!+$('networkOpacity').value)return p;
 let found=p,best=Math.min(3,9/zoom);
 for(const i of nearby(p,best)){
  const r=data[ROAD][i];if(r.kind!==brushKind)continue;
  for(const v of [r.points[0],r.points.at(-1)]){
   const d=dist(v,p);if(d<best){found=v;best=d}
  }
 }
 return [...found]
}
function commitStroke(d){
 const raw=d.points,roads=data[ROAD]||[];
 if(raw.length<2||d.travel<4)return toast('拖动鼠标绘制路径');
 if(roads.length>=5000)return toast('路网已达到 5000 段上限');
 raw[0]=strokeEnd(raw[0]);raw[raw.length-1]=strokeEnd(raw.at(-1));
 let tol=brushTolerance,ps=simplifyStroke(raw,tol);
 while(ps.length>512){tol*=1.5;ps=simplifyStroke(raw,tol)}
 const points=[];
 for(const p of ps)if(!points.length||dist(points.at(-1),p)>=.101)points.push(p);
 if(points.length<2)return toast('路径过短，放大地图再试');
 const used=new Set([...roads,...(data[WATER]||[])].map(r=>r.source));
 let i=1;while(used.has('brush'+i))i++;
 const r={source:'brush'+i,name:routeKinds[brushKind]+' · 手绘'+i,kind:brushKind,width:brushWidths[brushKind],points,reviewed:false};
 hidden.delete(ROAD);disabledKinds.delete(brushKind);$('show-'+brushKind).checked=true;
 if(!+$('networkOpacity').value)$('networkOpacity').value=90;
 change(()=>{(data[ROAD]??=[]).push(r);invalidateNetwork(r)});
 toast(r.name+' 已添加 · '+points.length+' 个控制点')
}

function eligible(k,o){
 if(hidden.has(k))return false;
 if(isNetwork(k)&&!+$('networkOpacity').value)return false;
 if(k===ROAD)return !disabledKinds.has(o.kind)&&['all','roads',o.kind].includes(batchScope);
 if(k==='masses')return showMass(o)&&(batchScope==='all'||batchScope===k);
 return k===WATER&&(batchScope==='all'||batchScope===k)
}
function batchItems(){
 const items=[];
 for(const k of [ROAD,'masses',WATER])for(const o of data[k]||[])
  if(eligible(k,o))items.push([k,o]);
 return items
}
function pruneBatch(){
 if(!selected.size)return;
 const allowed=new Set(batchItems().map(([,o])=>o));
 for(const o of selected)if(!allowed.has(o))selected.delete(o)
}
function batchRefresh(){
 pruneBatch();tree();panel();redraw()
}
function toggleBatch(k,o){
 if(!eligible(k,o))return toast('请检查多选范围及图层可见性');
 if(selected.has(o))selected.delete(o);else selected.add(o);
 batchRefresh()
}
function batchPanel(section,row,note){
 pruneBatch();
 const s=section('批量标定'),g=el('div',null,'fields');s.append(g);
 choice(g,'选择范围','batchScope',{roads:'全部路网',...routeKinds,masses:'建筑白模',waterAreas:'水域',all:'路网、白模和水域'},batchScope,v=>{batchScope=v;selected.clear();batchRefresh()});
 g.firstChild.className='full';
 const q=$('search').value.trim().toLowerCase();
 const options=batchItems().filter(([k,o])=>!q||(o.name+o.source+(routeKinds[o.kind]||massKinds[o.kind]||names[k])+(o.reviewed?'已复核':'待复核')).toLowerCase().includes(q));
 const count=selected.size,done=[...selected].filter(o=>o.reviewed).length;
 const status=el('p','已选 '+count+' 项 · 已复核 '+done+' 项','location');status.id='batchCount';s.append(status);
 const all=btn((q?'选中匹配项':'全选范围内')+' ('+options.length+')',()=>{selected.clear();for(const [,o] of options)selected.add(o);batchRefresh()});
 all.id='batchAll';all.disabled=!options.length;
 row(s,all,btn('清空选择',()=>{selected.clear();batchRefresh()}));
 const approve=btn('批量复核',()=>applyBatch(true),'primary'),reopen=btn('设为待复核',()=>applyBatch(false));
 approve.id='batchReview';approve.disabled=count===done;reopen.disabled=!done;
 row(s,approve,reopen);
 const del=btn('批量删除',()=>applyBatch(null),'danger');del.id='batchDelete';del.disabled=!count;
 row(s,del,btn('退出多选',()=>pick(null)));
 note(s,'点选可增减。向右拖框选完整对象，向左拖选相交对象。Shift 加选，Alt 减选。');
 note(s,'全选包含视野外的匹配项。隐藏图层和关闭的道路类型不参与批量操作。');
 if(count){
  const summary=section('选中明细');
  for(const o of [...selected].slice(0,10)){
   const item=btn('×  '+o.name,()=>{selected.delete(o);batchRefresh()},'item');
   summary.append(item)
  }
  if(count>10)note(summary,'另有 '+(count-10)+' 项')
 }
}
async function applyBatch(review){
 pruneBatch();if(!selected.size||drag)return;
 const items=new Set(selected);
 if(review===null){
  const counts={};
  for(const [k,o] of batchItems())if(items.has(o)){
   const name=k===ROAD?routeKinds[o.kind]:names[k];counts[name]=(counts[name]||0)+1
  }
  if(!await ask('删除所选 '+items.size+' 项？',Object.entries(counts).map(([k,n])=>k+' '+n).join('、')+'。可用 Ctrl+Z 整批撤销，保存后才会写入工程。'))return
 }
 change(()=>{
  if(review===null){
   for(const k of [ROAD,'masses',WATER])if(data[k])data[k]=data[k].filter(o=>!items.has(o));
   selected.clear();invalidateNetwork();roadPage=0
  }else for(const o of items)o.reviewed=review
 });
 toast((review===null?'已删除':review?'已复核':'已设为待复核')+' '+items.size+' 项')
}
function crossesBox(a,b,l,r,bottom,top){
 let lo=0,hi=1;
 for(const [i,min,max] of [[0,l,r],[1,bottom,top]]){
  const d=b[i]-a[i];
  if(!d){if(a[i]<min||a[i]>max)return false;continue}
  const u=(min-a[i])/d,v=(max-a[i])/d;
  lo=Math.max(lo,Math.min(u,v));hi=Math.min(hi,Math.max(u,v))
 }
 return lo<=hi
}
function batchShape(k,o){return k==='masses'?shape(o):routeShape(o)}
function commitBox(d){
 const [x,y]=d.p,[u,v]=d.end,click=dist(d.p,d.end)*zoom<4;
 const l=Math.min(x,u),r=Math.max(x,u),b=Math.min(y,v),t=Math.max(y,v);
 let best=Infinity,one=null;
 if(!click&&!d.add&&!d.minus)selected.clear();
 for(const [k,o] of batchItems()){
  const g=batchShape(k,o),pad=click?Math.max(5/zoom,(o.width||0)/2):0;
  if(g.l>r+pad||g.r<l-pad||g.b>t+pad||g.t<b-pad)continue;
  const rings=k==='masses'?g.rings:o.rings||[o.points];
  if(click){
   const score=k===ROAD?Math.min(...o.points.slice(1).map((p,i)=>distanceToLine(d.p,o.points[i],p))):
     ctx.isPointInPath(g.path,x,y,'evenodd')?0:Infinity;
   if(score<=pad&&score<best){best=score;one=o}
   continue
  }
  const inside=g.l>=l&&g.r<=r&&g.b>=b&&g.t<=t;
  if(!inside){
   if(x<=u)continue;
   const edge=rings.some(ps=>ps.some((p,i)=>(i||k!==ROAD)&&crossesBox(ps.at(i-1),p,l,r,b,t)));
   if(!edge&&(k===ROAD||!ctx.isPointInPath(g.path,x,y,'evenodd')))continue
  }
  if(d.minus)selected.delete(o);else selected.add(o)
 }
 if(one){if(d.minus||(!d.add&&selected.has(one)))selected.delete(one);else selected.add(one)}
 batchRefresh()
}
function drawSurveyTools(){
 ctx.save();
 if(mode==='brush'&&drag?.kind==='brush'){
  ctx.lineCap=ctx.lineJoin='round';
  line(drag.points,'#007c72bc',Math.max(3,brushWidths[brushKind]*zoom));
  line(drag.points,'#fff',1);dot(drag.points[0]);dot(strokeEnd(drag.points.at(-1)),5)
 }
 if(mode==='batch'){
  ctx.save();ctx.translate(ox,oy);ctx.scale(zoom,-zoom);ctx.strokeStyle='#bf285c';ctx.fillStyle='#ed458533';
  ctx.lineCap='round';ctx.lineJoin='round';
  for(const o of selected){
   const g=o.position?shape(o):routeShape(o);
   if(!visibleGeometry(g,40))continue;
   ctx.lineWidth=Math.max(3/zoom,(o.width||0)+1/zoom);
   if(o.rings)ctx.fill(g.path,'evenodd');
   ctx.stroke(g.path)
  }
  ctx.restore();
  if(drag?.kind==='batch'){
   const [x,y]=screen(drag.p),[a,b]=screen(drag.end);
   ctx.lineWidth=1.5;ctx.strokeStyle='#00685d';ctx.fillStyle='#0086751c';
   if(a<x)ctx.setLineDash([5,4]);ctx.fillRect(x,y,a-x,b-y);ctx.strokeRect(x,y,a-x,b-y)
  }
 }
 ctx.restore()
}
