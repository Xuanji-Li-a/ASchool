// Survey layers use world XY metres. Runtime rendering never opens the Blender mesh.
const ROAD='surveyRoads',WATER='waterAreas';
const routeKinds={drive:'车行道',walk:'人行道',trail:'步径',bridge:'桥面'};
const routeColors={drive:'#526476',walk:'#b97841',trail:'#b99c53',bridge:'#cf7139',water:'#268ead'};
const isNetwork=k=>k===ROAD||k===WATER;
const routeCache=new WeakMap(),disabledKinds=new Set();
let indexRoads=null,roadGrid,linkEnds=true,roadPage=0;
const pageSize=45,cell=96;
function initNetwork(){
 if(!survey||groups.includes(ROAD))return;
 names[ROAD]='提取路网';names[WATER]='水域';inks[WATER]=routeColors.water;
 groups.unshift(ROAD,WATER);expanded.delete('masses');
 const filters=$('routeFilters');filters.hidden=false;
 for(const [k,label] of Object.entries(routeKinds)){
  const l=el('label'),input=el('input');input.type='checkbox';input.checked=true;
  input.id='show-'+k;input.style.accentColor=routeColors[k];l.append(input,label);filters.append(l);
  input.onchange=()=>{
   if(input.checked){disabledKinds.delete(k);hidden.delete(ROAD)}else disabledKinds.add(k);
   roadPage=0;
   if(mode==='batch')batchRefresh();else if(sel?.k===ROAD&&disabledKinds.has(obj().kind))pick(null);else{tree();draw()}
  }
 }
 const alpha=el('input');alpha.id='networkOpacity';alpha.type='range';alpha.min=0;alpha.max=100;
 alpha.value=100;alpha.title='路网和水系不透明度';alpha.setAttribute('aria-label',alpha.title);
 alpha.oninput=()=>mode==='batch'?batchRefresh():redraw();filters.append(alpha);
 $('search').placeholder='搜楼名、桥名、路段编号';
}
function routeShape(o){
 const cached=routeCache.get(o);if(cached)return cached;
 const path=new Path2D(),rings=o.rings||[o.points];
 let l=Infinity,r=-Infinity,b=Infinity,t=-Infinity;
 for(const ps of rings){
  ps.forEach(([x,y],i)=>{
   if(i)path.lineTo(x,y);else path.moveTo(x,y);
   l=Math.min(l,x);r=Math.max(r,x);b=Math.min(b,y);t=Math.max(t,y)
  });
  if(o.rings)path.closePath()
 }
 const box={path,l,b,r,t};routeCache.set(o,box);return box
}
function invalidateNetwork(o){
 if(o)routeCache.delete(o);
 indexRoads=null
}
function visibleGeometry(g,pad=4){
 return ox+g.r*zoom>=-pad&&ox+g.l*zoom<=W+pad&&oy-g.b*zoom>=-pad&&oy-g.t*zoom<=H+pad
}
function buildRoadGrid(roads){
 roadGrid=new Map();
 roads.forEach((o,i)=>{
  const {l,b,r,t}=routeShape(o),pad=o.width/2;
  for(let x=Math.floor((l-pad)/cell);x<=Math.floor((r+pad)/cell);x++)
   for(let y=Math.floor((b-pad)/cell);y<=Math.floor((t+pad)/cell);y++){
    const key=x*100+y;
    if(!roadGrid.has(key))roadGrid.set(key,[]);
    roadGrid.get(key).push(i)
   }
 });
 indexRoads=roads
}
function nearby([x,y],radius){
 const roads=data[ROAD]||[];
 if(indexRoads!==roads)buildRoadGrid(roads);
 const result=new Set();
 for(let i=Math.floor((x-radius)/cell);i<=Math.floor((x+radius)/cell);i++)
  for(let j=Math.floor((y-radius)/cell);j<=Math.floor((y+radius)/cell);j++)
   for(const n of roadGrid.get(100*i+j)||[])result.add(n);
 return result
}
function hitNetwork(p){
 if(!survey||$('networkOpacity').value==='0')return;
 let best=Infinity,found;
 if(!hidden.has(ROAD))for(const i of nearby(p,5/zoom)){
  const o=data[ROAD][i];if(disabledKinds.has(o.kind))continue;
  const ps=o.points,limit=Math.max(4/zoom,o.width/2);
  for(let j=1;j<ps.length;j++){
   const d=distanceToLine(p,ps[j-1],ps[j]);
   if(d<=limit&&d<best){
    best=d;found={k:ROAD,i,j:dist(p,ps[j])<dist(p,ps[j-1])?j:j-1}
   }
  }
 }
 if(found)return found;
 if(hidden.has(WATER))return;
 for(const [i,o] of (data[WATER]||[]).entries()){
  const g=routeShape(o),[x,y]=p;
  if(x<g.l||x>g.r||y<g.b||y>g.t)continue;
  ctx.save();ctx.resetTransform();const inside=ctx.isPointInPath(g.path,x,y,'evenodd');ctx.restore();
  if(!inside)continue;
  o.rings.forEach((ps,ring)=>ps.forEach((q,j)=>{
   const d=dist(q,p);
   if(d<best){best=d;found={k:WATER,i,j,ring}}
  }));return found
 }
}
function drawNetwork(){
 if(!survey)return;
 const opacity=Number($('networkOpacity').value)/100;
 if(!opacity)return;
 ctx.save();ctx.translate(ox,oy);ctx.scale(zoom,-zoom);ctx.globalAlpha=opacity;
 if(!hidden.has(WATER))for(const [i,o] of (data[WATER]||[]).entries()){
  const g=routeShape(o);if(!visibleGeometry(g))continue;
  const on=sel?.k===WATER&&sel.i===i;
  ctx.fillStyle=on?'#36cbe1ae':'#4ab9d5b8';ctx.strokeStyle=on?'#005884':o.reviewed?'#047d74':'#196b89';
  ctx.lineWidth=(on?2.5:1.25)/zoom;ctx.fill(g.path,'evenodd');ctx.stroke(g.path)
 }
 if(!hidden.has(ROAD)){
  // A road is sent to Canvas only if its world bounds intersect the viewport.
  const roads=data[ROAD]||[],visible={trail:[],walk:[],drive:[],bridge:[]};
  for(const o of roads){
   if(disabledKinds.has(o.kind))continue;
   const g=routeShape(o);if(visibleGeometry(g,o.width*zoom/2+3))visible[o.kind].push(o)
  }
  for(const [k,items] of Object.entries(visible)){
   const major=k==='drive'||k==='bridge';
   ctx.lineCap=k==='drive'?'round':'butt';
   if(major||zoom>1.4){
    ctx.strokeStyle=routeColors[k];
    for(const o of items){
     ctx.lineWidth=Math.max(1.2/zoom,o.width+1.6/zoom);ctx.stroke(routeShape(o).path)
    }
   }
   ctx.strokeStyle=k==='drive'?'#e3e7e8':k==='bridge'?'#ffc37b':k==='walk'?'#ffdb9c':'#fff1cd';
   for(const o of items){
    ctx.lineWidth=Math.max(.7/zoom,o.width);ctx.stroke(routeShape(o).path)
   }
  }
  if(sel?.k===ROAD){
   const o=obj();ctx.lineWidth=Math.max(5/zoom,o.width+2/zoom);
   ctx.strokeStyle='#008b7cd9';ctx.lineCap='round';ctx.stroke(routeShape(o).path);
   ctx.lineWidth=1.5/zoom;ctx.strokeStyle='white';ctx.setLineDash([5/zoom,4/zoom]);ctx.stroke(routeShape(o).path)
  }
 }
 ctx.restore()
}
function focusNetwork(k,i){
 const o=data[k][i],g=routeShape(o);
 if($('networkOpacity').value==='0')$('networkOpacity').value=100;
 if(k===ROAD){
  disabledKinds.delete(o.kind);$('show-'+o.kind).checked=true;
  roadPage=Math.floor(data[k].slice(0,i).filter(v=>!disabledKinds.has(v.kind)).length/pageSize)
 }
 focusSite=null;
 focusMap([(g.l+g.r)/2,(g.b+g.t)/2],Math.max(.05,Math.min(12,(W-90)/Math.max(24,g.r-g.l),(H-175)/Math.max(24,g.t-g.b))));
 pick(k,i,0)
}
function roadList(wrap,list,q){
 const filtered=[];
 list.forEach((o,i)=>{
  if(!disabledKinds.has(o.kind)&&(!q||(o.name+o.source+routeKinds[o.kind]+(o.reviewed?'已复核':'待复核')).toLowerCase().includes(q)))filtered.push(i)
 });
 if(!filtered.length){wrap.append(el('small','没有匹配的路段'));return}
 const max=Math.ceil(filtered.length/pageSize);
 roadPage=clamp(roadPage,0,max-1);
 if(max>1){
  const bar=el('div',null,'row pager');
  const step=n=>{roadPage+=n;tree();$('tree').scrollTop=0};
  const prev=btn('‹',()=>step(-1)),next=btn('›',()=>step(1));prev.disabled=!roadPage;next.disabled=roadPage===max-1;
  bar.append(prev,el('small',(roadPage+1)+' / '+max+' 页'),next);wrap.append(bar)
 }
 for(const i of filtered.slice(roadPage*pageSize,(roadPage+1)*pageSize)){
  const o=list[i],b=btn('',()=>mode==='batch'?toggleBatch(ROAD,o):focusNetwork(ROAD,i),'item'+(sel?.k===ROAD&&sel.i===i||selected.has(o)?' on':''));
  const dot=el('i');dot.style.setProperty('--ink',o.reviewed?'#007968':routeColors[o.kind]);
  b.append(dot,el('span',o.name,'massName'));b.title=o.name+' · '+o.width+' m';wrap.append(b)
 }
}
function networkSummary(section,row,note){
 const roads=data[ROAD]||[],water=data[WATER]||[];
 if(!roads.length&&!water.length)return;
 const s=section('路网与水系');
 const kinds=Object.keys(routeKinds);
 const table=el('div',null,'routeStats');
 for(const k of kinds){
  const count=roads.filter(o=>o.kind===k).length;
  const b=btn(routeKinds[k]+' '+count,()=>focusNetwork(ROAD,roads.findIndex(o=>o.kind===k&&!o.reviewed)));
  b.disabled=!roads.some(o=>o.kind===k&&!o.reviewed);b.title='定位下一段待复核的'+routeKinds[k];
  b.style.borderLeftColor=routeColors[k];table.append(b)
 }
 s.append(table);
 const picker=el('select');picker.id='waterPicker';picker.add(new Option('定位岸线 · '+water.length+' 片水域',''));
 water.forEach((o,i)=>picker.add(new Option(o.name,i)));picker.onchange=()=>{if(picker.value!=='')focusNetwork(WATER,+picker.value)};
 s.append(picker);
 note(s,'已复核 '+roads.filter(o=>o.reviewed).length+' / '+roads.length+' 段，'+water.filter(o=>o.reviewed).length+' / '+water.length+' 片水域。')
}
function setRouteNode(o,i,p){
 const ps=o.points,end=i===0||i===ps.length-1;
 // Resolve a drag's links against its starting geometry, even when crossing another node.
 const original=drag?.kind==='node'?drag.old.data[ROAD]:null;
 const initial=original?original[sel.i].points:ps,from=initial[i];
 if(end&&linkEnds&&o.kind!=='bridge'){
  for(const [index,other] of data[ROAD].entries()){
   if(other===o||other.kind!==o.kind)continue;
   const previous=original?original[index]:other;
   for(const j of [0,other.points.length-1]){
    if(dist(previous.points[j],from)<.001){
     other.reviewed=dist(previous.points[j],p)<.001&&previous.reviewed;
     other.points[j]=p.slice();invalidateNetwork(other)
    }
   }
  }
 }
 if(end&&ps.length>3&&dist(initial[0],initial.at(-1))<.001)ps[i?0:ps.length-1]=p.slice();
 ps[i]=p;invalidateNetwork(o)
}
function networkPanel(k,o,s,f,section,row,note){
 const water=k===WATER,idx=sel.ring??0;
 f(water?'水域名称':'路段名称',o.name,v=>o.name=v,{full:true,text:true});
 if(water){
  f('水面标高 · m',o.level,v=>o.level=v);
 }else{
  f('路段类别',o.kind,v=>{o.kind=v;disabledKinds.delete(v);$('show-'+v).checked=true},{choices:routeKinds});
  f('宽度 · m',o.width,v=>o.width=v)
 }
 f('人工复核',o.reviewed?'yes':'no',v=>o.reviewed=v==='yes',{choices:{no:'待复核',yes:'已复核'}}).id='netReview';
 const ps=water?o.rings[idx]:o.points,n=ps.length;
 if(!water){
  const label=el('label',null,'linkEnds'),check=el('input');check.type='checkbox';check.checked=linkEnds;
  check.onchange=()=>linkEnds=check.checked;label.append(check,' 联动同类道路的重合端点');s.append(label);
  note(s,'中心线和宽度由路面估算。可拖动整段或单个控制点。')
 }else note(s,'水位取自模型。拖动岸线控制点调整轮廓，水域内部拖动可平移视图。');
 const next=()=>{
  const list=data[k];
  for(let d=1;d<list.length;d++){
   const i=(sel.i+d)%list.length;
   if(!list[i].reviewed&&(water||list[i].kind===o.kind))return focusNetwork(k,i)
  }
  toast('本类没有其他待复核对象')
 };
 row(s,btn('居中查看',()=>focusNetwork(k,sel.i)),btn('下一处待复核',next));
 point=clamp(point,0,n-1);
 const box=section((water?'岸线点 ':'控制点 ')+(point+1)+' / '+n),g=fields(box);
 const go=i=>{point=(i+n)%n;const p=ps[point];focusMap(p,Math.max(zoom,3));panel();draw()};
 if(water&&o.rings.length>1)g('边界',String(idx),v=>{
  sel.ring=Number(v);point=0;focusMap(o.rings[sel.ring][0],Math.max(zoom,3));panel();draw()
 },{choices:Object.fromEntries(o.rings.map((_,i)=>[i,i?'岛屿 '+i:'外岸线'])),full:true});
 for(const j of [0,1])g('XY'[j]+' · m',ps[point][j],v=>{
  const p=ps[point].slice();p[j]=v;
  if(water)ps[point]=p;else setRouteNode(o,point,p)
 });
 row(box,btn('上一点',()=>go(point-1)),btn('下一点',()=>go(point+1)));
 const insert=btn('插入中点',()=>change(()=>{
  const i=water?point:Math.min(point,n-2);
  ps.splice(i+1,0,mid(ps[i],ps[(i+1)%n]).map(round));point=i+1
 }));
 const del=btn('删除点',()=>change(()=>ps.splice(point,1)));
 insert.disabled=n>=(water?4096:512);del.disabled=n<=(water?3:2);row(box,insert,del);
 note(box,'缩放到局部后逐点修正。关闭底部吸附可精细调整。');
 row(box,btn('删除'+(water?'整片水域':'路段'),async()=>{
  if(await ask('确认删除','删除“'+o.name+'”？可以撤销。'))remove()
 },'danger'))
}
