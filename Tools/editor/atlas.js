// Local model metres. One unit to the right is Blender +X, up is +Y.
let atlas=null,survey=false,focusSite=null,guideImage=null;
const tiles=new Map();
let pendingFrame=false;
function redraw(){
 if(pendingFrame)return;
 pendingFrame=true;
 requestAnimationFrame(()=>{pendingFrame=false;draw()})
}
function initAtlas(project){
 survey=project.survey;atlas=project.atlas;
 if(!survey||groups.includes('marks'))return;
 groups.unshift('marks');expanded.add('marks');
 $('build').hidden=!project.canBuild;$('build').lastChild.textContent='生成嘉定白模';
 surveyTools();
 document.querySelector('.name').textContent='嘉定校区 · 白模标定';
 $('settings').lastChild.textContent='定位与场地';
 $('check').querySelector('h2').firstChild.textContent='标定检查 ';
 const b=btn('标点',()=>setMode('marks'),'','marks');b.dataset.mode='marks';
 $('tools').querySelector('[data-mode=pan]').after(b);
 if(!atlas)return;
 $('atlas').hidden=false;
 for(const key of ['opacity','layer','labels','blend'])$(key).oninput=redraw;
 const guide=atlas.official;
 if(!guide)return;
 $('compare').hidden=false;
 $('residual').textContent='仅供对照 · '+guide.checkpoints+' 处核对点的偏差中位数为 '+guide.median+' m';
 $('guide').onchange=()=>{
  $('blend').disabled=!$('guide').checked;
  if($('guide').checked&&!guideImage){
   guideImage=new Image();guideImage.onload=redraw;
   guideImage.onerror=()=>toast('导览图读取失败，请检查 Saved/Jiading/official.jpg');
   guideImage.src='/atlas/'+atlas.version+'/official.jpg'
  }
  redraw()
 }
}
function focusMap(p,scale){
 zoom=scale;ox=W/2-zoom*p[0];oy=H/2+zoom*p[1]+15;draw()
}
function campusView(){
 focusSite=null;
 focusMap([-40,-245],Math.max(.05,Math.min((W-48)/1690,(H-124)/1610)))
}
function uePosition([x,y,z=0]){
 return 'UE  ('+[y,x,z].map(v=>Math.round(v*100)).join(', ')+') cm'
}
function surveyPanel(section,row,note){
 const s=section('嘉定校区');
 networkSummary(section,row,note);
 massSummary(section,row,note);
 const go=section('坐标定位'),help=section('标定指南');
 note(s,'2000 × 2400 m　·　模型原点 (0, 0)');
 if(atlas||data.masses?.length){
  const search=el('input'),list=el('datalist'),status=el('p',null,'location');
  search.type='search';search.placeholder='查找地标，如图书馆、栋梁桥';search.id='site';
  list.id='landmarks';search.setAttribute('list',list.id);
  const objects=data.masses||[],sources=new Set(objects.map(m=>m.source));
  const sites=[...objects.map((m,i)=>({name:m.name,center:m.position,source:m.source,index:i})),
   ...(atlas?.sites||[]).filter(o=>!sources.has(o.name)),
   ...(data[ROAD]||[]).map((o,i)=>({name:o.name,index:i,key:ROAD,kind:o.kind})).filter(o=>o.kind==='bridge'),
   ...(data[WATER]||[]).map((o,i)=>({name:o.name,index:i,key:WATER}))];
  for(const site of sites)list.append(new Option(site.name,site.name));
  const find=()=>{
   const q=search.value.trim().toLowerCase();
   const site=q&&(sites.find(o=>o.name.toLowerCase()===q)||
    sites.find(o=>(o.name+' '+(o.source||'')).toLowerCase().includes(q)));
   if(!site)return toast('未找到该地标，请尝试楼名或编号');
   if(site.key)return focusNetwork(site.key,site.index);
   if(site.index!=null)return focusMass(site.index);
   focusSite=site;focusMap(site.center,Math.max(1,Math.min(W,H)/180));
   status.textContent=site.name+' · '+site.center.slice(0,2).map(round).join(', ')+' m';
   inputs.forEach((e,i)=>e.value=round(site.center[i]))
  };
  search.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();find()}};
  s.append(search,list,status);
  row(s,btn('定位地标',find),btn('校区全览',()=>{campusView();status.textContent=''}))
 }else note(s,'未生成模型底图。请运行 Tools/Launchers/JiadingMap.bat 后重启编辑器。');
 const xy=el('div',null,'fields');go.append(xy);
 const inputs=['X · m','Y · m'].map((label,i)=>{
  const l=el('label',label),e=el('input');e.type='number';e.step='any';e.id='jump'+i;
  e.value=round(focusSite?.center[i]??0);l.append(e);xy.append(l);return e
 });
 const jump=()=>{
  const p=inputs.map(e=>e.valueAsNumber);
  if(p.some((v,i)=>!Number.isFinite(v)||Math.abs(v)>size()[i]/2))return toast('坐标超出场地范围');
  focusSite={center:p,name:'定位点'};focusMap(p,Math.max(zoom,4))
 };
 row(go,btn('前往坐标',jump),btn('全场地 F',fit));
 note(go,'向右 +X，向上 +Y。UE 坐标为 (Y, X, Z) × 100 cm。');
 note(help,'B 画笔描路，M 批量选择。点击「生成嘉定白模」后，用 PlayJiading.bat 进入校园。');
 note(help,'点击白模修改名称、高度和轮廓。橙色为外墙推断，蓝色为已修改，绿色为已复核。按 V 对照导览图，Esc 返回。');
 note(help,'保存到 Data/Jiading/campus.json，原示例工程请用 Tools/Launchers/LayoutDemo.bat 打开。');
 row(help,btn('新建空白',blank),btn('重载工程',reload))
}
function tileImage(key){
 let im=tiles.get(key);
 if(im)tiles.delete(key);
 else{
  im=new Image();im.decoding='async';im.onload=redraw;
  im.onerror=()=>{if(tiles.has(key))toast('底图瓦片缺失，请重新生成底图')};
  im.src='/atlas/'+atlas.version+'/'+key
 }
 tiles.set(key,im);
 return im.complete&&im.naturalWidth?im:null
}
function drawAtlas(){
 const layer=$('layer').value,[left,top]=screen([-atlas.size[0]/2,atlas.size[1]/2]);
 const [w,h]=atlas.size.map(v=>zoom*v);
 ctx.save();ctx.beginPath();ctx.rect(left,top,w,h);ctx.clip();
 if(layer&&+$('opacity').value){
  ctx.globalAlpha=+$('opacity').value/100;
  const level=clamp(Math.ceil(Math.log2(4*zoom*canvas.width/W)),0,atlas.levels-1);
  const span=atlas.tile*zoom*4/2**level;
  const visible=[];
  // Limit both downloads and decoded memory to visible tiles plus recent neighbours.
  for(let j=Math.max(0,Math.floor(-top/span));j<Math.ceil(Math.min(H-top,h)/span);j++)
   for(let i=Math.max(0,Math.floor(-left/span));i<Math.ceil(Math.min(W-left,w)/span);i++)
    visible.push([i,j,tileImage(layer+'/'+level+'-'+i+'-'+j+'.png')]);
  const px=v=>Math.round(v*canvas.width/W)*W/canvas.width;
  for(const [i,j,im] of visible){
   const x=left+i*span,y=top+j*span;
   const right=px(Math.min(left+w,x+span)),bottom=px(Math.min(top+h,y+span));
   if(im)ctx.drawImage(im,px(x),px(y),right-px(x),bottom-px(y));
   else if(level){
    // Fill only the missing rectangle. Loaded tiles stay sharp during pans.
    const row=Math.floor(j/2**level),fallback=tileImage(layer+'/0-0-'+row+'.png');
    if(!fallback)continue;
    const unit=zoom*4;
    ctx.drawImage(fallback,i*span/unit,(j*span-row*w)/unit,
     Math.min(span,left+w-x)/unit,Math.min(span,top+h-y)/unit,
     px(x),px(y),right-px(x),bottom-px(y))
   }
  }
  while(tiles.size>Math.max(64,visible.length+2)){
   const oldest=tiles.keys().next().value,im=tiles.get(oldest);
   tiles.delete(oldest);if(!im.complete)im.removeAttribute('src')
  }
 }
 if($('guide').checked&&guideImage?.complete&&guideImage.naturalWidth){
  const [[a,b,c],[d,e,f]]=atlas.official.matrix,im=guideImage;
  ctx.globalAlpha=+$('blend').value/100;
  ctx.transform(zoom*a/im.width,-zoom*d/im.width,zoom*b/im.height,-zoom*e/im.height,ox+zoom*c,oy-zoom*f);
  ctx.drawImage(im,0,0)
 }
 ctx.restore()
}
function inView(p,r=0){
 const x=ox+p[0]*zoom,y=oy-p[1]*zoom;
 return x>=-r&&x<=W+r&&y>=-r&&y<=H+r
}
// Only server-returned point arrays are immutable. Interactive handles edit data in place.
const projectedBounds=new WeakMap();
function offscreen(points,pad,immutable=false){
 if(!survey||!points.length)return false;
 let bounds=immutable&&projectedBounds.get(points);
 if(!bounds){
  let l=Infinity,r=-Infinity,b=Infinity,t=-Infinity;
  for(const p of points){
   l=Math.min(l,p[0]);r=Math.max(r,p[0]);b=Math.min(b,p[1]);t=Math.max(t,p[1])
  }
  bounds=[l,r,b,t];if(immutable)projectedBounds.set(points,bounds)
 }
 const [l,r,b,t]=bounds;
 return ox+r*zoom<-pad||ox+l*zoom>W+pad||oy-b*zoom<-pad||oy-t*zoom>H+pad
}
function badge(name,p,color){
 const [x,y]=screen(p);
 ctx.font='600 12px "Segoe UI","Microsoft YaHei"';
 const w=ctx.measureText(name).width+14;
 ctx.beginPath();ctx.roundRect(x-w/2,y-30,w,21,5);ctx.fillStyle=color;ctx.fill();
 text(name,x,y-20,'white')
}
function drawSites(){
 if(!atlas)return;
 const occupied=[];
 const objects=data.masses||[],sources=new Set(objects.map(m=>m.source));
 const sites=[...objects.filter(showMass).map(m=>({name:m.name,center:m.position})),
  ...atlas.sites.filter(o=>!sources.has(o.name))];
 if($('labels').checked)for(const s of hidden.has('masses')?atlas.sites:sites){
  if(sel?.k==='masses'&&s.center===obj().position)continue;
  if(s===focusSite||!inView(s.center))continue;
  const name=s.name.split(/[（(]/)[0].replace(/^同济大学嘉定校区/,'');
  if(zoom<.8&&!/^(图书馆|济事楼|同心楼|嘉定同济体育中心|友园7号楼|开物馆|同济地震工程馆|惟新馆|朋园2号公寓|济人楼)$/.test(name))continue;
  const [x,y]=screen(s.center),r=Math.min(name.length,12)*6+10;
  if(occupied.some(([u,v,t])=>Math.abs(x-u)<r+t&&Math.abs(y-v)<38))continue;
  occupied.push([x,y,r]);badge(name.slice(0,12),s.center,'#153f49d9');dot(s.center,3,'white','#174a52')
 }
 if(focusSite&&inView(focusSite.center)){
  badge(focusSite.name,focusSite.center,'#146354');dot(focusSite.center,7,'white','#008672')
 }
}
function drawMarks(){
 if(hidden.has('marks'))return;
 (data.marks||[]).forEach((o,i)=>{
  if(!inView(o.position,15))return;
  const on=sel?.k==='marks'&&sel.i===i;
  if(on||zoom>=1.3)badge(o.id,o.position,on?'#984024':'#553d37e8');
  dot(o.position,on?7:5,'white',inks.marks)
 })
}
