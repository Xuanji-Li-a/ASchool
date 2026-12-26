'use strict';
const $=id=>document.getElementById(id), canvas=$('map'), ctx=canvas.getContext('2d');
const paths={
 brush:'M4 17l12-13 4 4-12 13H3z M13 7l4 4 M5 17l3 3',
 batch:'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6 M7 12l4 4 6-8',
 marks:'M12 22S4 13 4 9a8 8 0 0 1 16 0c0 4-8 13-8 13z M15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 parking:'M3 3h18v18H3z M9 17V7h4a3 3 0 0 1 0 6H9',
 plaza:'M12 2 22 12 12 22 2 12z M12 7 17 12 12 17 7 12z',
 outlines:'M3 4h8v8h10v8H3z M3 4h2v2H3z M19 18h2v2h-2z',
 curve:'M3 20C3 2 21 22 21 4 M2 18h3v3H2z M19 2h3v3h-3z',
 file:'M3 5h7l2 3h9v12H3z M7 13h10',
 export:'M12 3v12m-5-5 5 5 5-5 M4 16v5h16v-5',
 save:'M4 3h13l4 4v14H4z M8 3v6h8V3 M8 21v-8h9v8',
 build:'M4 7l8-4 8 4v10l-8 4-8-4z M4 7l8 5 8-5 M12 12v9',
 image:'M3 4h18v16H3z M3 17l6-6 4 4 3-3 5 5 M16 8h.5',
 select:'M5 3l15 10-7 1-4 7z',pan:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3m14-6 3 3-3 3',
 teaching:'M2 8l10-5 10 5H2 M5 10v8m5-8v8m4-8v8m5-8v8M2 21h20',
 dorm:'M5 21V3h14v18M3 21h18 M9 7h1m4 0h1m-6 4h1m4 0h1m-5 10v-6h4v6',
 paths:'M7 3 3 21M17 3l4 18M12 3v3m0 4v3m0 4v4',
 rivers:'M2 6q3-3 6 0t6 0t7 0M2 12q3-3 6 0t6 0t7 0M2 18q3-3 6 0t6 0t7 0',
 lakes:'M3 15q-1-6 6-6Q9 2 16 5t4 11q-3 6-11 4-5 0-6-5z M8 15q4 2 8-1',
 spawn:'M12 22Q-3 8 8 4a8 8 0 0 1 8 0q10 5-4 18z M14 10a2 2 0 1 0-4 0 2 2 0 1 0 4 0',
 undo:'M4 5v6h6 M4 11Q9 4 16 7t3 12',redo:'M20 5v6h-6M20 11Q15 4 8 7T5 19',
 refresh:'M4 5v6h6 M4 11a8 8 0 1 1 1 6',fit:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5',
 settings:'M3 6h9m4 0h5M3 12h3m4 0h11M3 18h11m4 0h3M12 4v4M7 10v4m8 2v4',
 help:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M9 9q1-4 5-2t-2 6v1M12 17h.2',
 eye:'M2 12q10-14 20 0-10 14-20 0 M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',hide:'M3 3l18 18 M3 12q9 12 18 0M7 8q7-6 13 2',
 close:'M6 6l12 12M6 18 18 6'
};
function el(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e}
function icon(name){
 const e=document.createElementNS('http://www.w3.org/2000/svg','svg');
 for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':1.8,'stroke-linejoin':'round','stroke-linecap':'round','aria-hidden':true}))e.setAttribute(k,v);
 const p=document.createElementNS(e.namespaceURI,'path');p.setAttribute('d',paths[name]);e.append(p);return e
}
function btn(text,fn,cls='',ic){const b=el('button',text,cls);b.type='button';b.onclick=fn;if(ic)b.prepend(icon(ic));return b}
document.querySelectorAll('[data-icon]').forEach(b=>b.prepend(icon(b.dataset.icon)));
const clone=structuredClone, str=JSON.stringify, round=n=>Math.round(n*100)/100, clamp=(n,a,b)=>Math.max(a,Math.min(n,b));
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const inks={masses:'#48637a',marks:'#e46536',parking:'#637988',plaza:'#bc9055',outlines:'#8a698d',teaching:'#417f9e',dorm:'#c08050',rivers:'#3c9dc5',lakes:'#3c9dc5',paths:'#849298',spawn:'#197761'};
const names={masses:'白模',marks:'标记',parking:'停车场',plaza:'广场',spaces:'场坪',outlines:'轮廓楼',teaching:'教学楼',dorm:'宿舍楼',buildings:'建筑',rivers:'河流',paths:'道路',lakes:'湖泊',spawn:'出生点'};
const groups=['buildings','outlines','paths','rivers','lakes','spaces','spawn'], hidden=new Set(),expanded=new Set(['buildings']);
let features=true;
let data,models,revision,saved,cache=null,sel=null,point=-1,mode='select',ref=null,img=null,drag=null,draft=[],mouse=[0,0],space=false;
let W,H,zoom=1,ox=0,oy=0,undo=[],redo=[],timer,validation=0,busy=false,building=false,db,toastTimer,canBuild;
const size=()=>data.size||[360,340], obj=()=>sel&&(sel.k==='spawn'?data.spawn:data[sel.k][sel.i]);
const title=(k,i)=>k==='masses'||isNetwork(k)?data[k][i].name:k==='spawn'?names.spawn:k==='paths'?'道路 '+(i+1):data[k][i].id;
function toast(msg){$('toast').textContent=msg;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3500)}
async function api(action,payload={}){
 const token=document.querySelector('[name=editor-token]'),body=str(payload);
 const send=()=>fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Editor':token.content},body});
 let r;
 try{
  r=await send();
  // A restarted local server rejects the old page token before processing the request.
  // Keep the original revision so a stale draft can never overwrite a newer disk file.
  if(r.status===403&&survey&&['save','validate'].includes(action)){
   const page=await fetch('/',{cache:'no-store',redirect:'error'});
   const fresh=page.ok&&new DOMParser().parseFromString(await page.text(),'text/html').querySelector('[name=editor-token]');
   if(fresh?.content){token.content=fresh.content;r=await send()}
  }
 }catch{
  $('connection').textContent='● 本地服务断开';
  throw Error('无法连接本地编辑器。请先导出 JSON 保留修改，重新运行 '+(survey?'Layout.bat':'Tools/Launchers/LayoutDemo.bat')+'，保留命令行窗口。'+(survey?'回到本页重试保存。':'在新页面导入草稿。'))
 }
 if(!r.headers.get('content-type')?.includes('application/json'))throw Error('连接失效，请先导出 JSON，再重新打开编辑器并导入草稿。');
 $('connection').textContent='● 本地工程';
 const out=await r.json();if(!r.ok)throw Error(out.error);return out
}
function ask(t,msg,num){
 const d=$('dialog');$('title').textContent=t;$('message').textContent=msg;
 let input;
 if(num!=null){input=el('input');Object.assign(input,{type:'number',min:.01,step:'any',required:true,value:num});$('message').append(input)}
 d.returnValue='';d.showModal();if(input)input.select();else d.querySelector('[value=ok]').focus();
 return new Promise(resolve=>d.onclose=()=>resolve(d.returnValue==='ok'?(input?input.valueAsNumber:true):false))
}
function report(text,cls=''){$('report').className=cls;$('report').textContent=text}
function friendly(msg){
 msg=msg.replace('duplicate space id','场坪编号重复').replace('invalid space id','场坪编号须以字母开头，最多 20 个字符').replace('street furniture budget exceeded','设施过多，请增大间距或缩短道路');
 const conflict=msg.match(/^buildings (\S+) and (\S+) overlap$/);
 if(conflict)return '建筑 '+conflict[1]+' 与 '+conflict[2]+' 间距不足或重叠';
 msg=msg.replace('river overlaps ','河道与建筑重叠 · ').replace('lake overlaps ','湖泊与建筑重叠 · ').replace('spawn overlaps river','出生点位于河道内').replace('spawn overlaps lake','出生点位于湖泊内');
 for(const [a,b] of Object.entries({'buildings ':'建筑 ',' overlap':' 重叠','outside grounds':'超出场地边界','spawn too close':'离出生点过近','must cross both banks, move or extend it':'需要完整跨过两岸，请延长或移动道路','road at':'道路中心','river overlaps':'河道与该建筑重叠','lake overlaps':'湖泊与该建筑重叠','road enters lake':'道路进入湖泊','bend too tight, spread out control points':'弯道太急，请拉开控制点','invalid or duplicate building':'建筑编号无效或重复','outline self-intersection or narrow gap':'轮廓自交或边距不足 0.35 m','outline edge shorter than 0.6 m':'轮廓边长至少 0.6 m','entrance edge must be at least 3.6 m':'入口边长至少 3.6 m','road segment too short':'道路相邻点至少相距 0.3 m','outline area too small':'楼体面积应大于 6 平方米','expected 1 to 12 floors':'层数须为 1 至 12 的整数','must be in':'应在范围内','spawn overlaps':'出生点与水体重叠','expected 1–64 buildings':'需保留 1 至 64 栋建筑'}))msg=msg.replace(a,b);
 return msg
}
function validate(delay=240){
 clearTimeout(timer);const stamp=++validation;cache=null;report('正在核对布局…');
 timer=setTimeout(async()=>{
  try{
   const r=await api('validate',{data});if(stamp!==validation)return;
   cache=r;
   const status=r.warnings.length?'提示 · '+r.warnings.join('\n'):survey?'标定校验通过':'布局校验通过 · '+(r.bridges.length+r.decks.length)+' 座桥 · '+r.junctions.length+' 个路口';
   const summary=[];
   if(!survey&&data.environment)summary.push(r.lamps.length+' 盏路灯',r.trees.length+' 棵行道树');
   if(r.stalls.length)summary.push(r.stalls.reduce((a,b)=>a+b,0)+' 个车位');
   report([status,summary.join(' · ')].join('\n').trim(),r.warnings.length?'warn':'ok');
   draw()
  }catch(e){if(stamp===validation)report(friendly(e.message),'error')}
 },delay)
}
function snapshot(){return {data:clone(data),sel:clone(sel),point}}
function finish(before,keepPanel=false){
 if(isNetwork(sel?.k)){
  const prev=before.data[sel.k]?.[sel.i],current=obj();
  if(prev?.reviewed&&str(prev)!==str(current))current.reviewed=false;
  invalidateNetwork(current)
 }
 if(sel?.k==='masses'){
  const old=before.data.masses?.[sel.i],current=obj();
  if(old?.reviewed&&massSignature(old)!==massSignature(current))current.reviewed=false;
  massCache.delete(current)
 }
 if(str(before.data)===str(data)){draw();return}
 // Compact history keeps the many network vertices out of long-lived JS object graphs.
 undo.push(str(before));if(undo.length>80)undo.shift();redo=[];validate();refresh(keepPanel)
}
function change(fn){const old=snapshot();fn();finish(old)}
function history(from,to){
 if(draft.length){draft.pop();draw();return}
 if(!from.length||drag)return;
 to.push(str({data,sel,point}));({data,sel,point}=JSON.parse(from.pop()));cache=null;
 selected.clear();
 setMode(!sel&&['brush','batch'].includes(mode)?mode:'select');validate();refresh()
}
function refresh(keepPanel=false){
 $('dirty').textContent=str(data)===saved?'':'未保存';
 $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;
 $('counts').textContent=groups.slice(0,-1).filter(k=>!survey||data[k]?.length).map(k=>names[k]+' '+(data[k]?.length||0)).join('   ·   ');
 $('total').textContent=survey?(data.masses?.length||0)+' 个白模':(data.buildings.length+(data.outlines?.length||0))+' / 64 栋';
 $('save').disabled=busy||building;$('build').disabled=busy||building||!canBuild;
 tree();
 if(!keepPanel)panel();
 else if(sel){
  if(isNetwork(sel.k)&&$('netReview'))$('netReview').value=obj().reviewed?'yes':'no';
  if(sel.k==='masses')refreshMassPanel(obj());
  if($('uePos'))$('uePos').textContent=uePosition(obj().position);
  const head=$('panel').querySelector('h2');
  if(head?.firstChild?.nodeType===Node.TEXT_NODE)head.firstChild.nodeValue=title(sel.k,sel.i)
 }
 draw()
}
function pick(k,i=0,j=-1,ring=0){
 sel=k?{k,i,ring}:null;point=j;if(k){hidden.delete(k);expanded.add(k)}
 setMode('select');refresh();$('right').scrollTop=0
}
function tree(){
 const wrap=$('tree'),pos=wrap.scrollTop,q=$('search').value.trim().toLowerCase();wrap.replaceChildren();
 for(const k of groups){
  const list=k==='spawn'?[data.spawn]:data[k]||[],isOpen=expanded.has(k)||q;
  const row=el('div',null,'entry group');
  const toggle=btn((isOpen?'▾  ':'▸  ')+names[k]+'  '+list.length,()=>{expanded.has(k)?expanded.delete(k):expanded.add(k);tree()});
  const eye=btn('',()=>{hidden.has(k)?hidden.delete(k):hidden.add(k);if(mode==='batch')batchRefresh();else if(hidden.has(k)&&sel?.k===k)pick(null);else{tree();draw()}},'',hidden.has(k)?'hide':'eye');
  eye.title='显示或隐藏'+names[k];row.append(toggle,eye);wrap.append(row);
  if(isOpen&&k===ROAD){roadList(wrap,list,q);continue}
  if(isOpen)list.forEach((o,i)=>{
   const label=title(k,i),kind=o.type||k;
   if(k==='masses'&&!showMass(o))return;
   if(q&&!(label+names[k]+names[kind]+(o.source||'')).toLowerCase().includes(q))return;
   const b=btn(label,()=>{
    if(mode==='batch'&&(k==='masses'||k===WATER))return toggleBatch(k,o);
    if(k===WATER)return focusNetwork(k,i);
    if(k==='masses')return focusMass(i);
    const p=center(k,o),[x,y]=screen(p);
    if(x<24||x>W-24||y<84||y>H-48){ox=W/2-zoom*p[0];oy=H/2+zoom*p[1]}
    pick(k,i)
   },'item'+(sel?.k===k&&sel.i===i||selected.has(o)?' on':''));
   const dot=el('i');dot.style.setProperty('--ink',k==='masses'?massColor(o):inks[kind]);
   if(k==='masses'||k===WATER){
    b.title=k===WATER?o.name:o.name+' · '+massLabel(o);b.classList.add('massItem');
    b.firstChild.replaceWith(el('span',label,'massName'))
   }
   b.prepend(dot);b.append(el('div',null,'spacer'));
   if(k==='buildings'||k==='spaces')b.append(el('span',names[o.type],'sub'));
   wrap.append(b)
  })
 }
 wrap.scrollTop=pos
}
function idFor(k,type){
 const prefix={marks:'标记',parking:'Park',plaza:'Plaza',outlines:'B',teaching:'A',dorm:'D',rivers:'River',lakes:'Lake'}[type||k];
 const ids=[...(data.marks||[]),...(data.spaces||[]),...(data.outlines||[]),...(data.buildings||[]),...(data.rivers||[]),...(data.lakes||[])].map(v=>v.id.toLowerCase());
 let i=1;while(ids.includes((prefix+i).toLowerCase()))i++;return prefix+i
}
function remove(){if(!sel||sel.k==='spawn')return;change(()=>{data[sel.k].splice(sel.i,1);sel=null;point=-1})}
function fields(parent){
 const box=el('div',null,'fields');parent.append(box);
 return (label,val,write,opt={})=>{
  const l=el('label',label,opt.full?'full':'');let input;
  if(opt.choices){input=el('select');for(const [id,name] of Object.entries(opt.choices))input.add(new Option(name,id))}
  else{input=el('input');input.type=opt.text?'text':'number';if(!opt.text)input.step='any';input.placeholder=opt.empty||''}
  input.value=val??'';input.onchange=()=>{
   const v=opt.text||opt.choices?input.value.trim():input.value===''?null:input.valueAsNumber;
   if((v===null&&!opt.empty)||v===''||Number.isNaN(v)){input.value=val??'';return}
   if(opt.local){write(v);persist();draw();$('base').querySelector('small').textContent=ref.file.name+' · '+Number(ref.mpp.toPrecision(5))+' m/px'}
   else {
    const initial=snapshot();write(v);
    finish(initial,true)
   }
  };l.append(input);box.append(l);return input
 }
}
function panel(){
 const host=$('panel');host.replaceChildren();
 function section(text){
  const s=el('section'),h=el('h2',text);
  if(sel&&!host.children.length){const close=btn('',()=>pick(null),'','close');close.title='返回场地设置';h.append(close)}
  s.append(h);host.append(s);return s
 }
 function row(s,...items){const r=el('div',null,'row');r.append(...items);s.append(r)}
 function note(s,t){s.append(el('small',t))}
 if(mode==='brush')return brushPanel(section,row,note);
 if(mode==='batch')return batchPanel(section,row,note);
 if(!sel){
  if(survey)return surveyPanel(section,row,note);
  const s=section('场地设置'),field=fields(s);
  for(const [i,key] of ['东西宽度 · m','南北长度 · m'].entries())field(key,size()[i],v=>{(data.size??=[360,340])[i]=v});
  for(const [k,t,d] of [['load','加载距离 · m',48],['unload','卸载距离 · m',60]])field(t,data.streaming?.[k]??d,v=>{(data.streaming??={load:48,unload:60})[k]=v});
  note(s,'以场地中心为原点，向东为 +X，向北为 +Y。边长可设 100–5000 m。');
  const env=section('道路环境');
  if(data.environment){
   const cfg=data.environment,g=fields(env);
   g('灯距 · m',cfg.lamp_spacing??24,v=>cfg.lamp_spacing=v);
   g('树距 · m',cfg.tree_spacing??12,v=>cfg.tree_spacing=v);
   g('路缘石',cfg.curbs===false?'no':'yes',v=>cfg.curbs=v==='yes',{choices:{yes:'沿道路生成',no:'关闭'}});
   g('设施预览',features?'yes':'no',v=>{features=v==='yes';draw()},{choices:{yes:'显示',no:'隐藏'}});
   const legend=el('div',null,'legend');
   for(const [label,color] of [['路灯','#cf8e27'],['行道树','#59975e'],['路缘石','#788080']]){
    const symbol=el('i');symbol.style.background=color;legend.append(symbol,label)
   }
   env.append(legend);
   note(env,'灯距 10–100 m，树距 6–80 m。填 0 关闭对应设施。放大查看路缘石。')
  }else{
   note(env,'当前使用旧版布置。启用后沿手绘道路布置路灯、行道树和路缘石。');
   row(env,btn('启用沿路设施',()=>change(()=>data.environment={lamp_spacing:24,tree_spacing:12,curbs:true})))
  }
  const tools=section('快速开始');
  const ol=el('ol');for(const line of ['导入底图，选取两点定标','拖动建筑，用圆形手柄旋转','用工具栏绘制道路与水系','通过校验后保存或生成场景'])ol.append(el('li',line));tools.append(ol);
  row(tools,btn('新建空白',blank),btn('重载工程',reload));
  return
 }
 const k=sel.k,o=obj(),s=section(title(k,sel.i)),f=fields(s);
 const bind=(name,a,key,def,opt)=>f(name,a[key]??def,v=>a[key]=v,opt);
 const coords=(a,label='')=>{bind(label+'X · m',a,0);bind(label+'Y · m',a,1)};
 if(isNetwork(k))return networkPanel(k,o,s,f,section,row,note);
 if(k==='masses')return massPanel(o,s,f,section,row,note);
 if(o.id!=null)bind(k==='marks'?'标记名称':'唯一编号',o,'id',null,{full:true,text:true});
 if(k==='marks'){
  coords(o.position);bind('标高 · m',o.position,2);
  note(s,uePosition(o.position));s.lastChild.id='uePos'
 }else if(k==='buildings'){
  const m=models[o.type];coords(o.position);bind('旋转 · °',o,'rotation');bind('标高 · m',o.position,2);
  f('楼高 · m',o.height,v=>{if(v==null)delete o.height;else o.height=v},{empty:String(m.height)});
  f('建筑模板',o.type,v=>{o.type=v;delete o.height;panel()},{choices:{teaching:'教学楼',dorm:'宿舍楼'}});
  note(s,m.floors+' 层 · 入口朝向由白色三角标记。切换模板会恢复该模板的默认楼高。');
  row(s,btn('转 90°',()=>change(()=>o.rotation=(o.rotation+90)%360)),btn('复制',duplicate))
 }else if(k==='spaces'){
  coords(o.center);bind('长度 · m',o.size,0);bind('进深 · m',o.size,1);
  bind('旋转 · °',o,'rotation',0);
  const lot=o.type==='parking';
  f('用途',o.type,v=>{o.type=v;if(v==='parking'){o.size[0]=Math.max(8,o.size[0]);o.size[1]=Math.max(11,o.size[1])}panel()},{choices:{parking:'停车场',plaza:'广场'}});
  note(s,lot?'长度至少 8 m，进深至少 11 m。进深达到 16.5 m 自动布置双排。请将通道一端接到道路。':'两边均至少 4 m。广场自动生成拼花和石材边带。');
  note(s,'拖动圆形手柄改变尺寸和朝向，Shift 以 15° 为单位旋转。');
  row(s,btn('转 90°',()=>change(()=>o.rotation=((o.rotation||0)+90)%360)))
 }else if(k==='paths'||k==='outlines'){
  const block=k==='outlines',ps=nodes(o),n=ps.length;
  point=clamp(point,0,n-1);
  const road=()=>Array.isArray(o)?(data.paths[sel.i]={points:ps,width:5.6,surface:'pavers'}):o;
  if(block){
   bind('楼层数',o,'floors',3);bind('层高 · m',o,'floor_height',3.6);
   bind('外墙材质',o,'facade','Brick',{choices:{Brick:'红砖',Plaster:'灰泥',Quay:'石材'},full:true});
   note(s,'首层开放大厅 · 白色标记为入口。选择顶点后，可把它到下一点的边设为入口。')
  }else{
   f('道路宽 · m',roadWidth(o),v=>{road().width=v;panel()});
   f('线形',o.curve?'yes':'no',v=>{road().curve=v==='yes';panel()},{choices:{no:'直线 / 折线',yes:'平滑曲线'}});
   f('铺装',surface(o),v=>{road().surface=v;panel()},{choices:{asphalt:'沥青',pavers:'铺砖'},full:true});
   note(s,'拖动控制点改变线形。两点之间可插入中点，路口随中心线相交自动更新。')
  }
  const box=section('控制点 '+(point+1)+' / '+n),g=fields(box);
  for(const j of [0,1])g('XY'[j]+' · m',ps[point][j],v=>{
   if(Array.isArray(o))o[point*2+j]=v;else ps[point][j]=v
  });
  const nav=i=>{point=(point+i+n)%n;panel();draw()};
  row(box,btn('上一点',()=>nav(-1)),btn('下一点',()=>nav(1)));
  const del=btn('删点',()=>change(()=>{
   ps.splice(point,1);
   if(block&&o.entrance!=null){
    if(point===o.entrance)delete o.entrance;else if(point<o.entrance)o.entrance--
   }
  }));del.disabled=n<=(block?3:2);
  const ins=btn('插入中点',()=>change(()=>{
   const i=block?point:Math.min(point,n-2);
   if(!block)road();
   if(block&&o.entrance>i)o.entrance++;
   ps.splice(i+1,0,mid(ps[i],ps[(i+1)%n]).map(round));point=i+1
  }));ins.disabled=n>=128;
  row(box,ins,del);
  if(block){
   const door=btn('将此边设为入口',()=>change(()=>o.entrance=point));
   door.disabled=dist(ps[point],ps[(point+1)%n])<3.6;
   row(box,door);note(box,'入口边至少 3.6 m，门宽 2.7 m。')
  }
 }else if(k==='spawn'){coords(o);bind('朝向 · °',o,2);note(s,'0° 朝北，90° 朝东。')}
 else{
  if(k==='rivers'){
   bind('默认宽 · m',o,'width');bind('默认深 · m',o,'depth');
   bind('岸型',o,'bank','natural',{choices:{natural:'自然岸',stone:'石砌岸'}})
  }else{
   coords(o.center);bind('X 半轴 · m',o.radii,0);bind('Y 半轴 · m',o.radii,1);bind('湖深 · m',o,'depth');bind('旋转 · °',o,'rotation',0);bind('岸线起伏',o,'irregularity',.12)
  }
  bind('水面标高 · m',o,'water_level',k==='lakes'?-.55:-.7);bind('岸宽 · m',o,'bank_width',k==='lakes'?2:1.5);
  if(k==='rivers'){
   point=clamp(point,0,o.points.length-1);
   const p=o.points[point],box=section('控制点 '+(point+1)+' / '+o.points.length),g=fields(box);
   for(let j=0;j<4;j++)g(['X · m','Y · m','局部宽 · m','局部深 · m'][j],p[j],v=>{
    p[j]=v;while(p.length>2&&p.at(-1)==null)p.pop()
   },j<2?{}:{empty:String(j===2?o.width:o.depth)});
   const nav=n=>{point=(point+n+o.points.length)%o.points.length;panel();draw()};
   row(box,btn('上一点',()=>nav(-1)),btn('下一点',()=>nav(1)));
   const del=btn('删点',()=>change(()=>o.points.splice(point,1)));del.disabled=o.points.length<=2;
   row(box,btn('插入中点',()=>change(()=>{
    const i=Math.min(point,o.points.length-2),a=o.points[i],b=o.points[i+1];
    o.points.splice(i+1,0,[0,1,2,3].map(j=>round(((a[j]??(j===2?o.width:o.depth))+(b[j]??(j===2?o.width:o.depth)))/2)));point=i+1
   })),del);note(box,'点选或拖动河道节点。清空局部值可恢复默认宽深。')
  }
 }
 if(k!=='spawn')row(s,btn('删除'+names[k],remove,'danger'))
}
function duplicate(){
 if(sel?.k!=='buildings')return;
 const b=clone(obj());b.id=idFor('buildings',b.type);b.position[0]+=6;b.position[1]+=6;
 add('buildings',b);toast('已复制，请拖至空地')
}
function add(k,o){
 const old=snapshot();cache=null;(data[k]??=[]).push(o);pick(k,data[k].length-1);finish(old)
}

// Campus coordinates are east/north metres. Canvas y increases downwards.
const screen=([x,y])=>[ox+x*zoom,oy-y*zoom],world=([x,y])=>[(x-ox)/zoom,(oy-y)/zoom];
const snap=p=>p.map(v=>$('snap').checked?Math.round(v):round(v));
const rotate=([x,y],deg)=>{const t=deg*Math.PI/180;return [x*Math.cos(t)+y*Math.sin(t),-x*Math.sin(t)+y*Math.cos(t)]};
const plus=(p,d)=>[p[0]+d[0],p[1]+d[1]],minus=(p,d)=>[p[0]-d[0],p[1]-d[1]];
const nodes=o=>o.points||[o.slice(0,2),o.slice(2)];
const mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2];
const roadWidth=o=>o.width??(Array.isArray(o)?5.6:6);
const surface=o=>o.surface??(Array.isArray(o)?'pavers':'asphalt');
// Match streets.curve during a gesture. The validated centerline replaces this preview.
function spline(ps){
 if(ps.length<3)return ps;
 const tangents=ps.map((p,i)=>{
  const a=ps[Math.max(0,i-1)],b=ps[Math.min(ps.length-1,i+1)];
  const span=Math.min(dist(p,a)||Infinity,dist(p,b)||Infinity);
  return dist(a,b)?minus(b,a).map(x=>x*span/dist(a,b)):[0,0]
 });
 const result=[];
 for(let i=1;i<ps.length;i++){
  const a=ps[i-1],b=ps[i],count=Math.max(3,Math.ceil(dist(a,b)/2.5));
  for(let j=0;j<count;j++){
   const t=j/count,k=t*t*(3-2*t);
   result.push(a.map((x,v)=>x*(1-k)+b[v]*k+t*(1-t)*((1-t)*tangents[i-1][v]-t*tangents[i][v])))
  }
 }
 result.push(ps.at(-1));return result
}
function entrance(o){
 const p=o.points,lengths=p.map((a,i)=>dist(a,p[(i+1)%p.length]));
 return o.entrance??lengths.indexOf(Math.max(...lengths))
}
const center=(k,o)=>o.position||o.center||(o.points?o.points[Math.floor(o.points.length/2)]:k==='paths'?[(o[0]+o[2])/2,(o[1]+o[3])/2]:o);
function fit(){
 if(!data)return;const [w,h]=size();
 focusSite=null;
 zoom=Math.max(.05,Math.min((W-55)/Math.max(1,w),(H-145)/Math.max(1,h)));
 ox=W/2;oy=H/2+15;draw()
}
function resize(){
 const ratio=Math.min(devicePixelRatio,2),prev=W?[W,H]:null;
 W=canvas.clientWidth;H=canvas.clientHeight;canvas.width=W*ratio;canvas.height=H*ratio;ctx.setTransform(ratio,0,0,ratio,0,0);
 if(data&&prev){ox+=(W-prev[0])/2;oy+=(H-prev[1])/2;draw()}else fit()
}
function magnify(f,p=[W/2,H/2]){
 const anchor=world(p);zoom=clamp(zoom*f,.04,300);ox=p[0]-anchor[0]*zoom;oy=p[1]+anchor[1]*zoom;redraw()
}
function line(pts,color,width=1,fill,dash=[]){
 if(!pts.length||offscreen(pts,width))return;
 ctx.beginPath();pts.forEach((p,i)=>{const [x,y]=screen(p);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)});
 if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill()}
 ctx.strokeStyle=color;ctx.lineWidth=width;ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([])
}
function dot(p,r=5,col='#008878',fill='#fff'){
 ctx.beginPath();ctx.arc(...screen(p),r,0,2*Math.PI);ctx.fillStyle=fill;ctx.fill();ctx.lineWidth=2;ctx.strokeStyle=col;ctx.stroke()
}
function text(t,x,y,c='#26454a',sz=12){
 ctx.fillStyle=c;ctx.textBaseline='middle';ctx.textAlign='center';ctx.font='600 '+sz+'px "Segoe UI","Microsoft YaHei"';ctx.fillText(t,x,y)
}
function lakeShape(o){
 const pts=[];
 for(let i=0;i<96;i++){
  const t=i*Math.PI/48,f=1+(o.irregularity??.12)*(.62*Math.sin(3*t+.4)+.31*Math.cos(5*t+.8)+.14*Math.sin(9*t)+.07*Math.cos(15*t));
  pts.push(plus(o.center,rotate([o.radii[0]*Math.cos(t)*f,o.radii[1]*Math.sin(t)*f],-(o.rotation||0))))
 }
 return pts
}
function handles(){
 if(!sel)return [];
 const k=sel.k,o=obj();
 if(k===WATER)return o.rings[sel.ring??0];
 if(k==='masses')return shape(o).rings[sel.ring??0];
 if(k==='spaces'){
  const [x,y]=o.size.map(v=>v/2);
  return [[0,y+25/zoom],[x,0],[0,y]].map(p=>plus(o.center,rotate(p,o.rotation||0)))
 }
 if(k==='buildings'||k==='lakes'){
  const offset=(k==='buildings'?models[o.type].b:o.radii[1])+25/zoom;
  const p=center(k,o),a=(o.rotation||0)*(k==='buildings'?1:-1);
  return [plus(p,rotate([0,offset],a)),...k==='lakes'?[plus(p,rotate([o.radii[0],0],a)),plus(p,rotate([0,o.radii[1]],a))]:[]]
 }
 if(o.points||k==='paths')return nodes(o);
 return []
}
function draw(){
 if(!data||!W)return;
 ctx.clearRect(0,0,W,H);ctx.lineCap='round';ctx.lineJoin='round';
 const [w,h]=size(),x=ox-w*zoom/2,y=oy-h*zoom/2;
 ctx.fillStyle=img?'#fafbf8':'#eff3ec';ctx.fillRect(x,y,w*zoom,h*zoom);
 if(atlas)drawAtlas();
 if(img&&ref){
  ctx.save();ctx.translate(...screen(ref.pos));ctx.rotate(ref.rotation*Math.PI/180);ctx.globalAlpha=ref.alpha;
  const a=img.width*ref.mpp*zoom,b=img.height*ref.mpp*zoom;ctx.drawImage(img,-a/2,-b/2,a,b);ctx.restore()
 }
 const step=[.1,.2,.5,1,2,5,10,20,50,100,200,500,1000,2000].find(s=>s*zoom>=22)||2000;
 if($('grid').checked){
  ctx.beginPath();
  for(let i=ox%(step*zoom);i<W;i+=step*zoom){ctx.moveTo(i,0);ctx.lineTo(i,H)}
  for(let j=oy%(step*zoom);j<H;j+=step*zoom){ctx.moveTo(0,j);ctx.lineTo(W,j)}
  ctx.strokeStyle='#3b6f7917';ctx.lineWidth=1;ctx.stroke();
  line([[0,-h/2],[0,h/2]],'#4a87875e',1,null,[5,5]);line([[-w/2,0],[w/2,0]],'#4a87875e',1,null,[5,5])
 }
 ctx.strokeStyle='#77908f';ctx.lineWidth=1;ctx.setLineDash([5,4]);ctx.strokeRect(x,y,w*zoom,h*zoom);ctx.setLineDash([]);
 if(survey){drawNetwork();drawMasses()}
 if(atlas)drawSites();
 const active=(k,i)=>sel?.k===k&&sel.i===i;
 const ink='#007c69', accurate=cache&&(!drag||drag.kind==='pan'||drag.kind==='base');
 ctx.save();if(mode==='calibrate'||mode==='base')ctx.globalAlpha=.22;
 for(const k of ['rivers','lakes'])if(!hidden.has(k))(data[k]||[]).forEach((o,i)=>{
  const sample=accurate&&cache.water[k==='lakes'?i+(data.rivers?.length||0):i],act=active(k,i);
  if(sample){
   line(sample.rim,act?ink:'#92ad9b',act?2:.6,o.bank==='stone'?'#b9b7ac':'#bcd1b6');
   line(sample.surface,'#5299b5',.8,'#8dcbdf')
  }else if(k==='rivers'){
   for(let j=1;j<o.points.length;j++){
    const a=o.points[j-1],b=o.points[j];line([a,b],act?ink:'#6eb7d0',Math.max(1,zoom*((a[2]??o.width)+(b[2]??o.width))/2))
   }
  }else line(lakeShape(o),act?ink:'#4b97af',1.5,'#8dcbdf');
  if(k==='lakes'&&o.radii[0]*zoom>18)text(o.id,...screen(o.center),'#1a586e',11)
 });
 if(!hidden.has('paths')){
  if(accurate){
   ctx.fillStyle='#d5d9d4';
   for(const [u,v,a,b] of cache.roads){const [l,t]=screen([u-a/2,v+b/2]);ctx.fillRect(l,t,a*zoom,b*zoom)}
  }
  if(accurate)for(const link of cache.links)line(link,'#d5d9d4',3*zoom);
  const roads=(data.paths||[]).map((r,i)=>({
   ps:accurate?cache.routes[i]:r.curve?spline(nodes(r)):nodes(r),width:roadWidth(r)*zoom,act:active('paths',i),asphalt:surface(r)==='asphalt'
  })).filter(r=>!offscreen(r.ps,r.width+4,!!accurate));
  ctx.lineCap='butt';
  for(const r of roads)line(r.ps,r.act?ink:'#a2aeae',Math.max(3,r.width+1.4));
  for(const r of roads){
   line(r.ps,r.act?'#87dcc0':r.asphalt?'#85949b':'#e0e4df',Math.max(1,r.width));
   if(r.asphalt&&r.width>7)line(r.ps,'#ffffffbe',1,null,[4,5])
  }
  ctx.lineCap='round';
  if(accurate){
   for(const span of cache.decks)for(const quad of span)line(quad,'#d4b781',.7,'#fcf1d6');
   for(const [x,y,r] of cache.junctions)dot([x,y],clamp(r*zoom*.48,2,5),'#677c82','#ffedb9')
  }
  if(accurate)for(const [axis,u,v,a,b] of cache.bridges){
   const p=axis?[v,u]:[u,v];ctx.save();ctx.translate(...screen(p));ctx.rotate(axis*Math.PI/2);
   ctx.fillStyle='#fcf1d6';ctx.fillRect(-a*zoom/2,-b*zoom/2,a*zoom,b*zoom);
   ctx.fillStyle='#927853';for(const t of [-1,1])ctx.fillRect(-a*zoom/2,t*b*zoom/2-1,a*zoom,2);ctx.restore()
  }
 }
 if(features&&accurate&&!hidden.has('paths')){
  if(zoom>3){
   ctx.beginPath();
   for(const [a,b] of cache.curbs){ctx.moveTo(...screen(a));ctx.lineTo(...screen(b))}
   ctx.lineWidth=Math.max(1,.19*zoom);ctx.strokeStyle='#788080';ctx.stroke()
  }
  for(const [pts,c,r] of [[cache.trees,'#59975e',1.42],[cache.lamps,'#cf8e27',.5]]){
   ctx.beginPath();
   for(const p of pts){
    const [x,y]=screen(p),radius=clamp(r*zoom,1.6,10);
    ctx.moveTo(x+radius,y);ctx.arc(x,y,radius,0,Math.PI*2)
   }
   ctx.fillStyle=c;ctx.fill();
   if(zoom>2){ctx.lineWidth=1;ctx.strokeStyle='#fff';ctx.stroke()}
  }
 }
 if(!hidden.has('spaces'))(data.spaces||[]).forEach((o,i)=>{
  const [w,h]=o.size,lot=o.type==='parking',a=w*zoom/2,b=h*zoom/2;
  ctx.save();ctx.translate(...screen(o.center));ctx.rotate((o.rotation||0)*Math.PI/180);
  ctx.fillStyle=lot?'#687b8c':'#e1caa0';ctx.fillRect(-a,-b,2*a,2*b);
  ctx.strokeStyle=active('spaces',i)?ink:lot?'#405563':'#ae8655';ctx.lineWidth=2;ctx.strokeRect(-a,-b,2*a,2*b);
  if(lot){
   const count=Math.floor((w-1)/2.6);
   ctx.lineWidth=Math.max(.7,.1*zoom);ctx.strokeStyle='#ffffffb0';ctx.beginPath();
   for(const sign of h>=16.5?[-1,1]:[-1])for(let j=0;j<=count;j++){
    const x=(-w/2+.5+j*(w-1)/count)*zoom;
    ctx.moveTo(x,-sign*(b-.35*zoom));ctx.lineTo(x,-sign*(b-5.35*zoom))
   }
   ctx.stroke();
   if(a>12&&b>7)text(a>45?'P · '+count*(h>=16.5?2:1):'P',0,h>=16.5?0:-2.65*zoom,'#fff',13)
  }else{
   ctx.rotate(Math.PI/4);const r=Math.min(a,b)*.35;
   ctx.fillStyle='#ba965e';ctx.fillRect(-r,-r,2*r,2*r)
  }
  ctx.restore()
 });
 if(!hidden.has('outlines'))(data.outlines||[]).forEach((o,i)=>{
  const ps=o.points,n=ps.length,act=active('outlines',i);
  if(offscreen(ps,40))return;
  line(ps,act?ink:'#654568',act?3:1.5,act?'#358f82':inks.outlines);
  if(act)line([ps[point],ps[(point+1)%n]],'#ffc65a',4);
  const j=entrance(o),a=ps[j],b=ps[(j+1)%n],p=mid(a,b),len=dist(a,b);
  if(len){
   const t=Math.min(.45,1.35/len),d=minus(b,a).map(v=>v*t);
   line([minus(p,d),plus(p,d)],'#fff',4)
  }
  if(len*zoom>45){
   const [x,y]=screen(p);text(o.id,x,y-11,'#36263e',11)
  }
 });
 if(!hidden.has('buildings'))data.buildings.forEach((o,i)=>{
  const m=models[o.type],a=(m.a+4.2)*zoom,b=m.b*zoom,act=active('buildings',i),c=inks[o.type];
  if(!inView(o.position,a+b+8))return;
  ctx.save();ctx.translate(...screen(o.position));ctx.rotate(o.rotation*Math.PI/180);
  ctx.fillStyle='#20343921';ctx.fillRect(2-a,3-b,2*a,2*b);
  ctx.fillStyle=act?ink:c;ctx.fillRect(-a,-b,2*a,2*b);
  ctx.fillStyle='#ffffff25';ctx.fillRect(-a,-b,2*a,b*.84);
  if(a>15){
   ctx.fillStyle='#102f4129';for(const t of [-1,1])ctx.fillRect(t*(a-2.3*zoom)-1.6*zoom,-b*.63,3.2*zoom,b*1.26);
   ctx.fillStyle='#fff';ctx.beginPath();ctx.moveTo(-4,b-.4);ctx.lineTo(4,b-.4);ctx.lineTo(0,b-4.8);ctx.fill()
  }
  if(act){ctx.strokeStyle=ink;ctx.lineWidth=2;ctx.strokeRect(-a-3,-b-3,2*a+6,2*b+6)}
  if(b>8){const len=Math.min(8,Math.floor(a/4));text(o.id.slice(0,len),0,0,'#fff',clamp(b*.58,10,15))}
  ctx.restore()
 });
 if(!hidden.has('spawn')){
  const [a,b]=screen(data.spawn);ctx.save();ctx.translate(a,b);ctx.rotate(data.spawn[2]*Math.PI/180);
  ctx.beginPath();ctx.moveTo(0,-13);ctx.lineTo(9,9);ctx.lineTo(0,6);ctx.lineTo(-9,9);ctx.closePath();ctx.strokeStyle='#fff';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='#075749';ctx.fill();ctx.restore()
 }
 if(survey)drawMarks();
 ctx.restore();
 if(sel&&mode==='select'){
  const ps=handles();
  if(sel.k==='buildings'||sel.k==='lakes'||sel.k==='spaces'){line([center(sel.k,obj()),ps[0]],ink,1.5);dot(ps[0],8);text('↻',...screen(ps[0]),ink,14)}
  if(sel.k==='rivers'||sel.k==='paths')line(ps,ink,1,null,[4,4]);
  let last=null;
  ps.forEach((p,i)=>{
   if(i===0&&['buildings','lakes','spaces'].includes(sel.k))return;
   if(!inView(p,9)||(sel.k===WATER&&i!==point&&last&&dist(p,last)*zoom<11))return;
   dot(p,i===point?6:4,ink,i===point?ink:'#fff');last=p
  })
 }
 if(draft.length){
  const end=nextPoint(mouse);
  if(mode==='lakes')line(lakeShape({center:draft[0],radii:minus(end,draft[0]).map(Math.abs)}),ink,1.8,'#5aadd751');
  else if(mode==='curve')line(spline([...draft,end]),ink,2,null,[5,4]);
  else line([...draft,end],ink,2,mode==='outlines'?'#8a698d44':null,[5,4]);
  draft.forEach(p=>dot(p));dot(end,4)
 }
 if(survey)drawSurveyTools();
 if(drag?.kind==='rotate')text(round(obj().rotation)+'°',...screen(plus(mouse,[0,16/zoom])),ink);
 text(survey?'+Y':'N',W-22,100,'#476569',11);
 ctx.fillStyle='#365a62';ctx.beginPath();ctx.moveTo(W-22,110);ctx.lineTo(W-16,128);ctx.lineTo(W-22,125);ctx.lineTo(W-28,128);ctx.fill();
 $('fit').textContent=Math.round(100*zoom/Math.min((W-55)/w,(H-145)/h))+'%';
 $('scale').style.width=step*zoom*2+'px';$('scale').textContent=step*2+' m'
}
function distanceToLine(p,a,b){
 const d=minus(b,a),q=minus(p,a),t=clamp((q[0]*d[0]+q[1]*d[1])/(d[0]**2+d[1]**2||1),0,1);
 return dist(p,plus(a,[t*d[0],t*d[1]]))
}
function hit(p){
 for(const k of ['marks','spawn','buildings','outlines','spaces','masses','paths','lakes','rivers']){
  if(k==='masses'){const m=hitMass(p);if(m)return m;continue}
  if(hidden.has(k))continue;
  const list=k==='spawn'?[data.spawn]:data[k]||[];
  for(let i=list.length-1;i>=0;i--){
   const o=list[i];let match=false;
   if(k==='marks')match=dist(o.position,p)*zoom<10;
   if(k==='spawn')match=dist(o,p)*zoom<12;
   if(k==='buildings'){const [u,v]=rotate(minus(p,o.position),-o.rotation),m=models[o.type];match=Math.abs(u)<m.a+4.2&&Math.abs(v)<m.b}
   if(k==='paths'){
    const ps=cache?.routes[i]||(o.curve?spline(nodes(o)):nodes(o));
    if(offscreen(ps,roadWidth(o)*zoom+6,!!cache))continue;
    match=ps.some((a,j)=>j&&distanceToLine(p,ps[j-1],a)<Math.max(5/zoom,roadWidth(o)/2))
   }
   if(k==='outlines'){
    const [x,y]=p;
    o.points.forEach(([a,b],j)=>{
     const [c,d]=o.points[(j+1)%o.points.length];
     if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)match=!match
    })
   }
   if(k==='rivers')match=o.points.some((a,j)=>j&&distanceToLine(p,o.points[j-1],a)<Math.max(6/zoom,(a[2]??o.width)/2));
   if(k==='spaces'){const [u,v]=rotate(minus(p,o.center),-(o.rotation||0));match=Math.abs(u)<=o.size[0]/2&&Math.abs(v)<=o.size[1]/2}
   if(k==='lakes'){const [u,v]=rotate(minus(p,o.center),o.rotation||0);match=Math.hypot(u/o.radii[0],v/o.radii[1])<=1}
   if(match)return {k,i}
  }
 }
 return hitNetwork(p)
}

// Pointer gestures are committed as one undo step.
const tips={marks:'点击地图标记位置 · 选中后可改名或拖动',parking:'单击放置停车场 · 选中后拖动手柄改变尺寸和朝向',plaza:'单击放置广场 · 选中后可调整尺寸和旋转',select:'',pan:'拖动平移 · 滚轮缩放',teaching:'单击放置教学楼 · Esc 取消',dorm:'单击放置宿舍楼 · Esc 取消',
 paths:'点击起点和终点 · 按住 Shift 水平或垂直绘制',curve:'逐点绘制曲线 · 双击或 Enter 完成 · 退格撤点',outlines:'沿外墙描点 · 点击首点或 Enter 闭合',rivers:'逐点绘制河流 · 双击或 Enter 完成 · 退格撤点',
 lakes:'先点湖心，再点外接矩形的一角',spawn:'单击设置出生点',base:'拖动调整底图位置 · Esc 退出',calibrate:'在底图上依次点击已知距离的两端'};
tips.brush='左键连续描线 · 松开完成一笔 · Esc 退出';
tips.batch='点击增减 · 右框全含 · 左框相交 · Shift 加选 · Alt 减选';
function setMode(m){
 if(m!=='batch')selected.clear();
 mode=m;draft=[];if(m!=='select'){sel=null;point=-1}
 for(const b of $('tools').querySelectorAll('[data-mode]'))b.classList.toggle('on',b.dataset.mode===m);
 $('hint').textContent=tips[m];canvas.style.cursor=m==='select'?'default':['base','pan'].includes(m)?'grab':'crosshair';
 if(data){tree();panel();draw()}
}
function toolbar(){
 for(const [key,label] of Object.entries({select:'选择',pan:'平移',teaching:'教学楼',dorm:'宿舍',outlines:'轮廓楼',paths:'道路',curve:'弯道',parking:'停车场',plaza:'广场',rivers:'河流',lakes:'湖泊',spawn:'出生点',undo:'撤销',redo:'重做'})){
  if(['teaching','undo'].includes(key))$('tools').append(el('div',null,'sep'));
  const b=btn(label,()=>key==='undo'?history(undo,redo):key==='redo'?history(redo,undo):setMode(key),'',key);
  if(key==='undo'||key==='redo')b.id=key;else b.dataset.mode=key;
  $('tools').append(b)
 }
}
function orthogonal(a,b){return Math.abs(a[0]-b[0])>=Math.abs(a[1]-b[1])?[b[0],a[1]]:[a[0],b[1]]}
let axisLock=false;
function nextPoint(p){
 if(mode==='calibrate')return p;
 const q=snap(p);
 if(axisLock&&draft.length&&['paths','curve','outlines'].includes(mode))return orthogonal(draft.at(-1),q);
 return ['paths','curve'].includes(mode)?roadSnap(q):q
}
function roadSnap(q,skip=-1){
 if(cache&&!hidden.has('paths')){
  let closest=q,best=Math.min(3,6/zoom);
  for(const [index,ps] of cache.routes.entries()){
   if(index===skip)continue;
   for(let i=1;i<ps.length;i++){
    const a=ps[i-1],b=ps[i],d=minus(b,a),v=minus(q,a);
    const t=clamp((d[0]*v[0]+d[1]*v[1])/(d[0]**2+d[1]**2||1),0,1);
    const pt=plus(a,d.map(x=>t*x)),gap=dist(pt,q);
    if(gap<best){closest=pt;best=gap}
   }
  }
  return closest
 }
 return q
}
function endRiver(){
 if(draft.length<2)return toast('河流至少需要两个控制点');
 add('rivers',{id:idFor('rivers'),points:draft,width:6,depth:2,bank:'natural',bank_width:1.5,water_level:-.7})
}
function complete(){
 if(mode==='rivers')return endRiver();
 if(mode==='curve'){
  if(draft.length<2)return toast('道路至少需要两个点');
  add('paths',{points:draft,width:6,curve:true,surface:'asphalt'})
 }else if(mode==='outlines'){
  if(draft.length<3)return toast('轮廓至少需要三个点');
  add('outlines',{id:idFor('outlines'),points:draft,floors:3,floor_height:3.6,facade:'Brick'})
 }
}
function place(p){
 const target=nextPoint(p);
 if(mode==='calibrate'){
  const [x,y]=rotate(minus(p,ref.pos),ref.rotation);
  if(Math.abs(x)>img.width*ref.mpp/2||Math.abs(y)>img.height*ref.mpp/2)return toast('请点击底图范围内的点');
  if(!draft.length){draft.push(p);draw();return}
  calibrate(draft[0],p);return
 }
 if(mode==='marks'){
  if(target.some((v,i)=>Math.abs(v)>size()[i]/2))return toast('请在场地内标点');
  add('marks',{id:idFor('marks'),position:[...target,0]});return
 }
 if(mode==='spawn'){change(()=>data.spawn=[...target,data.spawn[2]]);pick('spawn');return}
 if(mode==='parking'||mode==='plaza'){
  add('spaces',{id:idFor('spaces',mode),type:mode,center:target,size:mode==='parking'?[28,17]:[20,16],rotation:0});return
 }
 if(mode==='teaching'||mode==='dorm'){
  add('buildings',{id:idFor('buildings',mode),type:mode,position:[...target,0],rotation:0});return
 }
 if(mode==='curve'||mode==='outlines'){
  if(mode==='outlines'&&draft.length>=3&&dist(p,draft[0])*zoom<8)return complete();
  if(draft.length>=128)return toast('最多 128 个点');
  if(!draft.length||dist(target,draft.at(-1))>=(mode==='curve' ? .3 : .6))draft.push(target);
  draw();return
 }
 if(mode==='rivers'){
  if(!draft.length||dist(target,draft.at(-1))>=2)draft.push(target);else if(dist(target,draft.at(-1))>0)toast('相邻控制点至少间隔 2 m');
  draw();return
 }
 if(!draft.length){draft.push(target);draw();return}
 if(mode==='paths'){
  if(dist(draft[0],target)<.1)return toast('终点不能与起点重合');
  add('paths',{points:[draft[0],target],width:6,curve:false,surface:'asphalt'})
 }else if(mode==='lakes'){
  const radii=minus(target,draft[0]).map(v=>round(Math.abs(v)));
  if(radii.some(n=>n<4||n>75))return toast('请沿两个方向各拉开 4 至 75 m');
  add('lakes',{id:idFor('lakes'),center:draft[0],radii,depth:3,bank_width:2,irregularity:.12,rotation:0,water_level:-.55})
 }
}
function pixel(e){const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
canvas.onpointerdown=e=>{
 if(e.button===2||drag)return;
 canvas.focus();canvas.setPointerCapture(e.pointerId);
 const at=pixel(e),p=world(at);mouse=p;
 if(space||e.button===1||mode==='pan'){drag={kind:'pan',at,x:ox,y:oy};return}
 if(survey&&mode==='select'&&(e.ctrlKey||e.metaKey||e.shiftKey)){
  batchScope='all';
  if(sel&&['masses',ROAD,WATER].includes(sel.k))selected.add(obj());
  setMode('batch')
 }
 if(mode==='brush'){
  if(p.some((v,i)=>Math.abs(v)>size()[i]/2))return toast('从场地内开始绘制');
  drag={kind:mode,points:[brushPoint(p)],travel:0};draw();return
 }
 if(mode==='batch'){drag={kind:mode,p,end:p,add:e.shiftKey||e.ctrlKey||e.metaKey,minus:e.altKey};return}
 if(mode==='base'){drag={kind:'base',p,origin:ref.pos};return}
 if(mode!=='select'){
  axisLock=e.shiftKey;if(e.detail>1&&['curve','outlines','rivers'].includes(mode))return;
  place(p);return
 }
 let j=-1,best=10;
 handles().forEach((a,i)=>{const d=dist(p,a)*zoom;if(d<best){best=d;j=i}});
 if(j>=0){
  const kind=['buildings','lakes','spaces'].includes(sel.k)?j===0?'rotate':'radius':'node';
  point=j;drag={kind,p,j,old:snapshot()};panel();draw();return
 }
 const found=hit(p);
 if(!found){pick(null);drag={kind:'pan',at,x:ox,y:oy};return}
 pick(found.k,found.i,found.j,found.ring);
 if(found.k===WATER){drag={kind:'pan',at,x:ox,y:oy};return}
 drag={kind:'move',p,at,old:snapshot()}
};
canvas.onpointermove=e=>{
 axisLock=e.shiftKey;
 const at=pixel(e),p=world(at);mouse=p;
 $('coords').textContent='X '+p[0].toFixed(2)+'   Y '+p[1].toFixed(2)+' m';
 if(!drag){
  if(draft.length)draw();
  if(mode==='select')canvas.style.cursor=handles().some(a=>dist(a,p)*zoom<10)?'crosshair':hit(p)?'move':'default';
  return
 }
 const d=drag;
 if(d.kind==='brush'){
  const q=brushPoint(p),gap=dist(d.points.at(-1),q);
  if(gap>=Math.max(.12,1.5/zoom)){d.travel+=gap*zoom;d.points.push(q);redraw()}
  return
 }
 if(d.kind==='batch'){d.end=p;redraw();return}
 if(d.kind==='pan'){ox=d.x+at[0]-d.at[0];oy=d.y+at[1]-d.at[1];redraw();return}
 if(d.kind==='base'){ref.pos=plus(d.origin,minus(p,d.p)).map(round);draw();return}
 const o=obj(),k=sel.k,old=k==='spawn'?d.old.data.spawn:d.old.data[k][sel.i];
 if(d.kind==='rotate'){
  const [x,y]=minus(p,center(k,o)),angle=Math.atan2(x,y)*180/Math.PI*(k==='lakes'?-1:1);
  o.rotation=e.shiftKey?Math.round(angle/15)*15:round(angle)
 }else if(d.kind==='radius'){
  if(k==='spaces'){
   const q=rotate(minus(p,o.center),-(o.rotation||0));
   o.size[d.j-1]=clamp(round(2*Math.abs(q[d.j-1])),o.type==='parking'?[8,11][d.j-1]:4,120);draw();return
  }
  const q=rotate(minus(p,o.center),o.rotation||0);o.radii[d.j-1]=clamp(round(Math.abs(q[d.j-1])),4,75)
 }else if(d.kind==='node'){
  let q=snap(p);
  if(k==='paths'&&axisLock)q=orthogonal(nodes(old)[d.j?d.j-1:1],q);
  else if(k==='paths'&&(d.j===0||d.j===nodes(old).length-1))q=roadSnap(q,sel.i);
  if(k===WATER)o.rings[sel.ring??0][d.j]=q;
  else if(k===ROAD)setRouteNode(o,d.j,q);
  else if(k==='masses')o.rings[sel.ring??0][d.j]=mapToLocal(o,q);
  else if(o.points)o.points[d.j].splice(0,2,...q);
  else o.splice(d.j*2,2,...q)
 }else{
  if(dist(at,d.at)<3&&!d.moved)return;d.moved=true;
  const delta=snap(minus(p,d.p));
  const move=a=>[...plus(a,delta).map(round),...a.slice(2)];
  if(k==='spawn')data.spawn=move(old);
  if(k==='buildings'||k==='marks')o.position=move(old.position);
  if(k==='masses')o.position=[...plus(old.position,delta).map(v=>Math.round(v*1000)/1000),old.position[2]];
  if(o.points)o.points=old.points.map(move);
  else if(k==='paths')data.paths[sel.i]=[...move(old.slice(0,2)),...move(old.slice(2))];
  if(k==='lakes'||k==='spaces')o.center=move(old.center)
 }
 if(isNetwork(k)){invalidateNetwork(o);redraw()}
 else if(k==='masses'){massCache.delete(o);redraw()}else draw()
};
function stop(cancel=false){
 if(!drag)return;
 const d=drag;drag=null;
 if(!cancel&&d.kind==='brush')commitStroke(d);
 if(!cancel&&d.kind==='batch'){
  ctx.save();ctx.resetTransform();commitBox(d);ctx.restore()
 }
 if(d.kind==='base'){if(cancel)ref.pos=d.origin;persist();basePanel()}
 if(d.old){if(cancel){data=d.old.data;refresh()}else finish(d.old)}
 draw()
}
canvas.onpointerup=e=>{
 if(drag?.kind==='brush'||drag?.kind==='batch'){
  const p=world(pixel(e));
  if(drag.kind==='batch')drag.end=p;
  else{const q=brushPoint(p);drag.travel+=dist(q,drag.points.at(-1))*zoom;drag.points.push(q)}
 }
 stop()
};
canvas.onpointercancel=()=>stop(true);
canvas.ondblclick=complete;
canvas.oncontextmenu=e=>{e.preventDefault();stop(true);setMode('select')};
canvas.onwheel=e=>{e.preventDefault();if(!drag)magnify(Math.exp(clamp(-e.deltaY*.0015,-.5,.5)),pixel(e))};
window.onkeydown=e=>{
 if($('dialog').open||e.isComposing)return;
 const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey;
 if(ctrl&&k==='s'){e.preventDefault();e.target.blur();if(!drag)save(false);return}
 if(['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)){
  if(k==='enter')e.target.blur();
  return
 }
 if(k==='escape'){stop(true);pick(null);return}
 if(drag)return;
 if(k===' '){space=true;e.preventDefault()}
 if(k==='enter'&&draft.length){e.preventDefault();complete()}
 if(k==='backspace'&&draft.length){e.preventDefault();draft.pop();draw()}
 if(survey&&!ctrl&&!e.repeat&&['b','m'].includes(k))setMode(k==='b'?'brush':'batch');
 if(k==='delete'){if(mode==='batch')applyBatch(null);else remove()}
 if(ctrl&&k==='a'&&mode==='batch'){e.preventDefault();$('batchAll').click()}
 if(ctrl&&['d','z','y'].includes(k)){
  e.preventDefault();
  if(k==='d')duplicate();else if(k==='y'||e.shiftKey)history(redo,undo);else history(undo,redo)
 }
 if(!ctrl&&k==='f'){focusSite=null;fit()}
 if(!ctrl&&k==='v'&&atlas?.official&&!e.repeat)$('guide').click()
};
window.onkeyup=e=>{if(e.key===' ')space=false};
window.onblur=()=>{space=false;stop()};
$('out').onclick=()=>magnify(.8);$('in').onclick=()=>magnify(1.25);
$('frame').onclick=$('fit').onclick=fit;$('grid').onchange=draw;$('search').oninput=()=>{roadPage=0;tree();if(mode==='batch')panel();$('tree').scrollTop=0};
$('settings').onclick=()=>pick(null);$('retry').onclick=()=>validate(0);

// Reference and alignment stay in IndexedDB, separate from the game's strict JSON.
function persist(){
 if(!db)return;
 const request=db.transaction('layers','readwrite').objectStore('layers').put(ref,survey?'jiading':'reference');
 request.onerror=()=>toast('底图无法持久保存，请检查浏览器存储空间')
}
async function loadRef(r){
 const url=URL.createObjectURL(r.file),pic=new Image();pic.src=url;
 try{await pic.decode()}finally{URL.revokeObjectURL(url)}
 if(!r.mpp)r.mpp=Math.min(size()[0]/pic.width,size()[1]/pic.height);
 img=pic;ref=r;basePanel();draw()
}
function initBase(){
 const request=indexedDB.open('aschool-map',1);
 request.onupgradeneeded=()=>request.result.createObjectStore('layers');
 request.onsuccess=()=>{
  db=request.result;const get=db.transaction('layers').objectStore('layers').get(survey?'jiading':'reference');
  get.onsuccess=()=>{if(get.result&&!ref)loadRef(get.result).catch(()=>toast('请重新导入底图'))}
 };
 request.onerror=()=>toast('当前浏览器无法保留底图')
}
function basePanel(){
 const wrap=$('base');wrap.replaceChildren();if(!ref)return;
 wrap.append(el('small',ref.file.name+' · '+Number(ref.mpp.toPrecision(5))+' m/px'));
 const range=el('input');Object.assign(range,{type:'range',min:0,max:100,value:ref.alpha*100});range.title='底图不透明度';
 range.oninput=()=>{ref.alpha=range.value/100;draw()};range.onchange=persist;wrap.append(range);
 const box=el('div',null,'row');
 box.append(btn('两点定标',()=>setMode('calibrate')),btn('移动',()=>setMode('base')),
 btn('',()=>{ref=null;img=null;setMode('select');persist();basePanel()},'','close'));box.lastChild.title='移除底图';wrap.append(box);
 const details=el('details'),sum=el('summary','配准参数','note');details.append(sum);sum.style.cursor='pointer';
 const f=fields(details);
 for(let i=0;i<2;i++)f('中心 '+(i?'Y':'X'),ref.pos[i],v=>ref.pos[i]=v,{local:true});
 f('顺时针 °',ref.rotation,v=>ref.rotation=v,{local:true});f('米 / 像素',Number(ref.mpp.toPrecision(7)),v=>{if(v>0)ref.mpp=v},{local:true});wrap.append(details)
}
async function calibrate(a,b){
 const length=dist(a,b);if(length*zoom<5)return toast('请拉开两个参考点');
 const actual=await ask('校准底图比例','两点间的实际水平距离（米）\n第一个点固定，缩放仅作用于底图。',round(length));
 if(actual){
  const f=actual/length;
  ref.pos=plus(a,minus(ref.pos,a).map(n=>n*f));ref.mpp*=f;persist();basePanel();toast('底图已校准，场景坐标保持不变')
 }
 setMode('select')
}
$('image').onclick=()=>$('ref').click();
$('ref').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 if(!['image/png','image/jpeg','image/webp'].includes(file.type))return toast('仅支持 PNG、JPEG 和 WebP 图片');
 try{await loadRef({file,pos:[0,0],rotation:0,alpha:.7});persist();fit();setMode('calibrate')}
 catch{toast('无法读取底图，请选择有效的图片文件')}
};

function reset(d){
 roadPage=0;data=d;undo=[];redo=[];sel=null;point=-1;cache=null;hidden.clear();focusSite=null;$('massFilter').value='all';if(survey)hidden.add('spawn');$('search').value='';
 setMode('select');if(atlas)campusView();else fit();validate(0);refresh()
}
async function blank(){
 if(!await ask('新建布局','清空画布上的对象，保留底图与场地尺寸。保存前不会修改磁盘工程。'))return;
 if(survey)return reset({size:[2000,2400],spawn:[0,0,0],marks:[],masses:[],surveyRoads:[],waterAreas:[],spaces:[],buildings:[],outlines:[],paths:[],rivers:[],lakes:[]});
 const [w,h]=size();reset({size:[w,h],spawn:[0,0,0],environment:{lamp_spacing:24,tree_spacing:12,curbs:true},spaces:[],buildings:[],outlines:[],paths:[],rivers:[],lakes:[]})
}
async function reload(){
 if(data&&!await ask('重新载入','将丢弃尚未保存的修改，恢复磁盘上的当前工程。'))return;
 try{
  const project=await api('project');
  initAtlas(project);initMasses(project);initNetwork();
  ({models,revision,canBuild}=project);saved=str(project.data);reset(project.data);
  $('connection').textContent='● 本地工程';if(project.job.state!=='idle')showJob(project.job)
 }catch(e){report(e.message,'error');$('connection').textContent='未连接'}
}
$('open').onclick=()=>$('json').click();
$('json').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 try{
  const next=JSON.parse(await file.text());
  if(survey&&next&&Array.isArray(next[ROAD])&&Array.isArray(next[WATER])&&Object.keys(next).length===2){
   await api('validate',{data:{...data,[ROAD]:next[ROAD],[WATER]:next[WATER]}});
   if(!await ask('替换提取路网和水域','将用 '+next[ROAD].length+' 段道路及桥面和 '+next[WATER].length+' 片水域替换这两个图层，丢弃其中的人工调整。建筑、标记和手绘内容保持不变。可撤销，保存后才写入工程。'))return;
   change(()=>{
    data[ROAD]=next[ROAD];data[WATER]=next[WATER];sel=null;point=-1;roadPage=0;
    hidden.delete(ROAD);hidden.delete(WATER);setMode('select')
   });
   toast('已替换路网和水域，建筑标定保持不变');return
  }
  await api('validate',{data:next});
  if(str(data)!==saved&&!await ask('导入布局','导入将替换当前未保存的布局。'))return;
  reset(next);toast('已载入 '+file.name+'，工程文件尚未修改')
 }catch(err){toast('导入失败 · '+friendly(err.message))}
};
$('export').onclick=()=>{
 const blob=new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'});
 const a=el('a');a.href=URL.createObjectURL(blob);a.download='campus.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
};
function showJob(job){
 building=job.state==='running';
 $('job').className=job.state==='failed'?'error':'';
 $('job').textContent={running:'正在生成模型并导入 UE，请保持服务窗口开启。',done:survey?'白模已生成，双击 PlayJiading.bat 进入校园。':'已生成 UE 场景，可运行 PlayUE5.bat。',failed:'生成失败，配置已保存。请查看 Build/Logs/LayoutCampus.log。',idle:''}[job.state];
 if(building)setTimeout(async()=>{try{showJob(await api('status'))}catch{$('job').textContent='连接断开，请查看本地生成日志。'}},2000);
 $('save').disabled=busy||building;$('build').disabled=busy||building||!canBuild
}
async function save(build){
 if(busy||building||!data)return;
 const text=survey?(build?'先关闭本工程的 UE 窗口。将备份并保存当前标定，用白模、提取路网（含画笔）、水域和出生点重建嘉定关卡。其他示例图层只保存到 JSON。':'更新 Data/Jiading/campus.json，并备份至 Saved/LayoutBackups/Jiading。示例校园和 UE 关卡保持不变。'):build?'将保存当前布局，运行 UE5.bat Campus，重建模型并替换生成的关卡和资产。请先关闭此工程的 UE 窗口。':'将更新 Data/campus.json。旧配置会备份至 Saved/LayoutBackups。此操作不会重建 UE 场景。';
 if(!await ask(build?'保存并生成场景':'保存到当前工程',text))return;
 busy=true;const content=str(data);$('save').disabled=$('build').disabled=true;
 try{
  const r=await api(build?'build':'save',{data,revision});
  saved=content;revision=r.revision;showJob(r.job);
  if($('report').classList.contains('error'))validate(0);
  toast(build?'已开始生成 UE 场景':r.backup?'已保存并备份旧版配置':'配置已同步')
 }catch(e){report(friendly(e.message),'error');toast('未能保存，请查看检查结果')}
 finally{busy=false;refresh()}
}
$('save').onclick=()=>save(false);$('build').onclick=()=>save(true);
$('help').onclick=()=>ask('操作指南','滚轮缩放 · 中键或空格拖动平移 · F 全览\n建筑可拖动，顶部手柄旋转，Shift 吸附 15°\nCtrl+D 复制建筑 · Delete 删除所选\n道路点两端，Shift 锁定正交，靠近中心线自动吸附\n轮廓楼、弯道和河流逐点绘制，双击或 Enter 收尾，退格撤点\nEsc 取消 · Ctrl+Z 撤销 · Ctrl+Y 重做\n\n导出 JSON 可保留无效草稿。写入工程前须通过生成器校验。自定义底图保存在本机浏览器。');
window.onbeforeunload=e=>{if(data&&str(data)!==saved){e.preventDefault();e.returnValue=true}};
toolbar();new ResizeObserver(resize).observe(canvas);resize();reload().then(()=>{if(data)initBase()});
