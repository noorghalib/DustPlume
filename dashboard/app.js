'use strict';
const $=id=>document.getElementById(id);
const words={
 atlas:['الأطلس','Atlas'],review:['مراجعة','Review'],archive:['أرشيف صور الأقمار الصناعية','Satellite imagery archive'],title:['أطلس الغبار في العراق','Iraq dust atlas'],original:['الأصل','Original'],overlay:['طبقة النموذج','Model overlay'],compare:['مقارنة','Compare'],locate:['تحديد بغداد','Locate Baghdad'],opacity:['شفافية الطبقة','Overlay opacity'],observations:['تفاصيل الرصد','Observation details'],city:['موقع الرصد','Observation site'],baghdad:['بغداد','Baghdad'],area:['التصنيف الأكثر تكراراً ضمن ٩ × ٩ بكسلات حول بغداد. المناطق المحجوبة قد تخفي الغبار.','Most frequent class in a 9 × 9 pixel window around Baghdad. Clouds may obscure dust.'],date:['تاريخ الرصد','Acquisition date'],sat:['القمر الصناعي','Satellite'],legend:['مفتاح الخريطة','Map legend'],dust:['غبار','Dust'],cloud:['سحب أو رؤية غير واضحة','Cloud or unclear'],missing:['لا توجد صورة','No imagery'],correction:['مسودة تصحيح محلية','Local correction draft'],brushClass:['فئة الفرشاة','Brush class'],clear:['خلفية واضحة','Clear background'],ignore:['غير واضح / تجاهل','Unclear / ignore'],erase:['ممحاة','Erase'],size:['حجم الفرشاة','Brush size'],undo:['تراجع','Undo'],redo:['إعادة','Redo'],reveal:['عرض الأصل','Reveal original'],pan:['تحريك الخريطة','Pan map'],save:['حفظ المسودة','Save draft'],timeline:['إعادة عرض العاصفة','Storm replay'],from:['من','From'],to:['إلى','To'],play:['تشغيل','Play'],pause:['إيقاف مؤقت','Pause'],found:['رُصد غبار','Dust detected'],absent:['لم يُرصد غبار','No dust detected'],failed:['التنبؤ غير متاح','Prediction unavailable'],loading:['جارٍ تحميل الصورة','Loading image'],predict:['جارٍ حساب التنبؤ','Computing prediction'],saved:['تم حفظ المسودة','Draft saved'],unsaved:['تغييرات غير محفوظة','Unsaved changes'],saveError:['تعذّر حفظ المسودة','Could not save draft'],draftError:['تعذّر فتح المسودة','Could not open draft'],warn:['هل تريد تجاهل التغييرات غير المحفوظة؟','Discard unsaved changes?'],archiveError:['تعذّر فتح الأرشيف','Archive unavailable'],zoomIn:['تكبير','Zoom in'],zoomOut:['تصغير','Zoom out'],divider:['فاصل المقارنة','Comparison divider'],speed:['سرعة التشغيل','Playback speed'],prev:['اليوم السابق','Previous day'],next:['اليوم التالي','Next day'],day:['يوم الرصد','Observation day'],map:['خريطة الرصد','Observation map'],imageError:['تعذّر فتح الصورة','Image unavailable'],rangeError:['تحقق من ترتيب التاريخين','Check the date range']};
let en=0,archive={},day='2022-05-16',mode='original',editing=false,playing=false,timer=0,version=0,controller,ready=false;
let img,layer,mask,flag='',finding='missing',draftFlag='',draftTime='',dirty=false,strokes=[],future=[],stroke=null,drag=null,showRaw=false,panning=false;
let zoom=1,dx=0,dy=0,mark=false,geom,frame=0;
const W=840,H=660,map=$('map'),ctx=map.getContext('2d'),art=document.createElement('canvas');art.width=W;art.height=H;
const tr=k=>words[k]?.[en]??k;
const locale=()=>en?'en-GB':'ar-IQ';
const dateText=d=>new Intl.DateTimeFormat(locale(),{dateStyle:'long',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z'));
const numeric=d=>Date.parse(d+'T00:00:00Z')/86400000;
const asDate=n=>new Date(n*86400000).toISOString().slice(0,10);
const key=()=> 'dustplume.draft.v1.'+archive[day]?.id;
function refresh(){
 document.documentElement.lang=en?'en':'ar';document.documentElement.dir=en?'ltr':'rtl';
 document.querySelectorAll('[data-t]').forEach(e=>e.textContent=tr(e.dataset.t));
 for(const [id,k] of Object.entries({zin:'zoomIn',zout:'zoomOut',divider:'divider',speed:'speed',prev:'prev',next:'next',time:'day',map:'map'})){
   $(id).setAttribute('aria-label',tr(k));$(id).title=tr(k);
 }
 for(const id of ['atlas','review','original','overlay','compare','pan','reveal']){
   const active=id==='atlas'?!editing:id==='review'?editing:id==='pan'?panning:id==='reveal'?showRaw:id===mode;
   $(id).classList.toggle('active',active);$(id).setAttribute('aria-pressed',active);
 }
 $('lang').textContent=en?'العربية':'English';$('play').textContent=tr(playing?'pause':'play');
 const satellite=archive[day]?.satellite||'—';
 $('topdate').textContent=dateText(day)+' · '+satellite;$('obsDate').textContent=dateText(day);$('satellite').textContent=satellite;
 $('finding').textContent=tr(finding);$('message').textContent=flag?tr(flag):'';
 $('editor').hidden=!editing;$('modes').hidden=editing;$('divider').hidden=editing||mode!=='compare'||!mask;
 $('opacityLabel').hidden=editing||mode==='original';$('draftStatus').textContent=draftFlag?tr(draftFlag)+(draftFlag==='saved'&&draftTime?' · '+new Date(draftTime).toLocaleString(locale()):''):'';
 $('undo').disabled=!strokes.length;$('redo').disabled=!future.length;$('save').disabled=!img||!dirty||draftFlag==='draftError';
 $('prev').disabled=editing||day<=$('start').value;$('next').disabled=editing||day>=$('end').value;
 for(const id of ['time','play','start','end','speed'])$(id).disabled=editing||!Object.keys(archive).length;
 $('time').setAttribute('aria-valuetext',dateText(day));$('locate').disabled=!img;draw();
}
function draw(){if(!frame)frame=requestAnimationFrame(render)}
function position(){
 const b=archive[day]?.bounds||[37,27,51,38];
 return [(44.366-b[0])/(b[2]-b[0])*W,(b[3]-33.315)/(b[3]-b[1])*H];
}
function render(){
 frame=0;const w=map.clientWidth,h=map.clientHeight,dpr=Math.min(devicePixelRatio,2);
 if(!w||!h)return;
 if(map.width!==Math.round(w*dpr)||map.height!==Math.round(h*dpr)){map.width=Math.round(w*dpr);map.height=Math.round(h*dpr)}
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
 const s=Math.min(w/W,h/H)*zoom,x=(w-W*s)/2+dx,y=(h-H*s)/2+dy;geom={s,x,y};
 if(!img)return;
 ctx.drawImage(img,x,y,W*s,H*s);
 if(!editing&&mode!=='original'&&layer){
   ctx.save();const boundary=w*Number($('divider').value)/100;
   if(mode==='compare'){ctx.beginPath();ctx.rect(boundary,0,w,h);ctx.clip()}
   ctx.globalAlpha=Number($('opacity').value)/100;ctx.drawImage(layer,x,y,W*s,H*s);ctx.restore();
   if(mode==='compare'){ctx.fillStyle='#f4ebdd';ctx.fillRect(boundary-1,0,2,h)}
 }
 if(editing&&!showRaw)ctx.drawImage(art,x,y,W*s,H*s);
 if(mark&&!(editing&&showRaw)){const [px,py]=position();ctx.beginPath();ctx.arc(x+px*s,y+py*s,6,0,2*Math.PI);ctx.fillStyle='#101c2b';ctx.fill();ctx.strokeStyle='#f4ebdd';ctx.lineWidth=2;ctx.stroke();ctx.font='bold 14px sans-serif';ctx.textAlign='left';ctx.lineWidth=3;ctx.strokeStyle='#101c2b';ctx.strokeText(tr('baghdad'),x+px*s+10,y+py*s+4);ctx.fillStyle='#f4ebdd';ctx.fillText(tr('baghdad'),x+px*s+10,y+py*s+4)}
}
function prepareLayer(bytes){
 const cv=document.createElement('canvas');cv.width=W;cv.height=H;
 const c=cv.getContext('2d'),pixels=c.createImageData(W,H);
 for(let i=0;i<bytes.length;i++){const n=bytes[i];if(!n)continue;const j=i*4,d=pixels.data;
   if(n===1){const edge=i%W===0||bytes[i-1]!==1||bytes[i-W]!==1||bytes[i+1]!==1||bytes[i+W]!==1;d[j]=230;d[j+1]=105;d[j+2]=71;d[j+3]=edge?255:170}
   if(n===2){d[j]=116;d[j+1]=181;d[j+2]=211;d[j+3]=200}
   if(n===255){const v=(i%W+Math.floor(i/W))%9<3?116:38;d[j]=d[j+1]=d[j+2]=v;d[j+3]=255}
 }c.putImageData(pixels,0,0);return cv;
}
function summarize(bytes){
 const [a,b]=position().map(Math.floor),counts={0:0,1:0,2:0,255:0};
 for(let y=b-4;y<=b+4;y++)for(let x=a-4;x<=a+4;x++)counts[bytes[y*W+x]]++;
 const top=[255,2,1,0].reduce((m,v)=>counts[v]>counts[m]?v:m,255);
 return {255:'missing',2:'cloud',1:'found',0:'absent'}[top];
}
async function load(d){
 controller?.abort();controller=new AbortController();const token=++version, opt={signal:controller.signal};
 day=d;img?.close?.();img=layer=mask=null;ready=false;mark=false;zoom=1;dx=dy=0;dirty=false;draftTime=draftFlag='';strokes=[];future=[];repaint();
 $('time').value=numeric(day)-numeric($('start').value);
 flag=archive[d]?'loading':'missing';finding=archive[d]?'loading':'missing';refresh();
 try{
  if(!archive[d])return;
  const r=await fetch('/image?date='+d,opt);if(!r.ok)throw Error();
  const bitmap=await createImageBitmap(await r.blob());if(token!==version){bitmap.close();return}
  img=bitmap;flag=finding='predict';if(editing)restore();refresh();
  const m=await fetch('/mask?date='+d,opt);if(!m.ok)throw Error();
  const bytes=new Uint8Array(await m.arrayBuffer());if(token!==version)return;if(bytes.length!==W*H)throw Error();
  mask=bytes;layer=prepareLayer(mask);finding=summarize(mask);flag='';
 }catch{if(token===version){finding=img?'failed':'imageError';flag=finding}}
 finally{if(token===version){ready=true;refresh();schedule()}}
}
function stop(){playing=false;clearTimeout(timer)}
function schedule(){clearTimeout(timer);if(playing&&ready){timer=setTimeout(()=>{if(day===$('end').value){stop();refresh()}else load(asDate(numeric(day)+1))},Number($('speed').value))}}
function bounds(){
 const a=$('start').value,b=$('end').value;
 if(!a||!b||a>b){$('start').value=previous[0];$('end').value=previous[1];flag='rangeError';refresh();return}
 previous=[a,b];stop();$('time').max=numeric(b)-numeric(a);load(day<a?a:day>b?b:day);
}
let previous=['2022-05-13','2022-05-20'];
function toggleReview(on){
 if(on===editing)return;if(dirty&&!confirm(tr('warn')))return;
 stop();editing=on;dirty=false;showRaw=panning=false;stroke=null;
 if(on){restore();$('details').open=false}else{$('details').open=innerWidth>720}
 refresh();
}
function restore(){
 strokes=[];future=[];draftTime=draftFlag='';
 try{const raw=localStorage.getItem(key());if(raw){const d=JSON.parse(raw);if(d.image!==archive[day].id||!Array.isArray(d.strokes))throw Error();strokes=d.strokes;draftTime=d.timestamp;draftFlag='saved'}}
 catch{draftFlag='draftError'}repaint();
}
function repaint(){
 const c=art.getContext('2d');c.clearRect(0,0,W,H);
 for(const op of strokes){const pts=op.points;if(!pts.length)continue;
   c.globalCompositeOperation=op.kind==='erase'?'destination-out':'source-over';
   c.strokeStyle=c.fillStyle={dust:'#e66947',clear:'#78b99b',ignore:'#74b5d3',erase:'#000'}[op.kind];c.lineWidth=op.size;c.lineCap=c.lineJoin='round';
   c.beginPath();c.moveTo(...pts[0]);for(const p of pts.slice(1))c.lineTo(...p);c.stroke();
   if(pts.length===1){c.beginPath();c.arc(...pts[0],op.size/2,0,Math.PI*2);c.fill()}
 }c.globalCompositeOperation='source-over';draw();
}
function modify(){dirty=true;draftFlag='unsaved';repaint();refresh()}
function point(ev){const r=map.getBoundingClientRect();return [(ev.clientX-r.left-geom.x)/geom.s,(ev.clientY-r.top-geom.y)/geom.s].map(Math.round)}
map.onpointerdown=e=>{
 if(!img||!geom)return;
 if(!editing&&mode==='compare'&&Math.abs(e.clientX-map.getBoundingClientRect().left-map.clientWidth*Number($('divider').value)/100)<16){drag='divider';map.setPointerCapture(e.pointerId);return}
 if(editing&&!showRaw&&!panning){const p=point(e);if(p[0]<0||p[0]>=W||p[1]<0||p[1]>=H||draftFlag==='draftError')return;
   stroke={kind:$('paint').value,size:+$('size').value,points:[p]};strokes.push(stroke);future=[];modify()
 }else drag=[e.clientX-dx,e.clientY-dy];map.setPointerCapture(e.pointerId)
};
map.onpointermove=e=>{if(drag==='divider'){$('divider').value=100*(e.clientX-map.getBoundingClientRect().left)/map.clientWidth;draw()}else if(stroke){stroke.points.push(point(e));repaint()}else if(drag){dx=e.clientX-drag[0];dy=e.clientY-drag[1];draw()}};
map.onpointerup=map.onpointercancel=()=>{stroke=drag=null};
$('undo').onclick=()=>{if(strokes.length){future.push(strokes.pop());modify()}};
$('redo').onclick=()=>{if(future.length){strokes.push(future.pop());modify()}};
$('save').onclick=()=>{try{const timestamp=new Date().toISOString();localStorage.setItem(key(),JSON.stringify({version:1,image:archive[day].id,date:day,timestamp,width:W,height:H,unpainted:'unlabeled',status:'draft',strokes}));dirty=false;draftTime=timestamp;draftFlag='saved'}catch{draftFlag='saveError'}refresh()};
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
$('reveal').onclick=()=>{showRaw=!showRaw;refresh()};$('pan').onclick=()=>{panning=!panning;refresh()};
$('atlas').onclick=()=>toggleReview(false);$('review').onclick=()=>toggleReview(true);
for(const id of ['original','overlay','compare'])$(id).onclick=()=>{mode=id;refresh()};
$('lang').onclick=()=>{en=1-en;refresh()};$('divider').oninput=$('opacity').oninput=draw;
$('locate').onclick=()=>{mark=true;const [x,y]=position();zoom=Math.max(zoom,1.6);const s=Math.min(map.clientWidth/W,map.clientHeight/H)*zoom;dx=(W/2-x)*s;dy=(H/2-y)*s;draw()};
function scaleBy(k){const z=Math.max(1,Math.min(8,zoom*k));dx*=z/zoom;dy*=z/zoom;zoom=z;if(z===1)dx=dy=0;draw()}
$('zin').onclick=()=>scaleBy(1.5);$('zout').onclick=()=>scaleBy(1/1.5);
$('prev').onclick=()=>{stop();load(asDate(numeric(day)-1))};$('next').onclick=()=>{stop();load(asDate(numeric(day)+1))};
$('play').onclick=()=>{if(playing)stop();else{playing=true;if(day===$('end').value)load($('start').value);else schedule()}refresh()};
$('time').oninput=()=>{stop();load(asDate(numeric($('start').value)+Number($('time').value)))};
$('speed').onchange=schedule;$('start').onchange=$('end').onchange=bounds;
new ResizeObserver(draw).observe(map);$('details').open=innerWidth>720;
words.waiting=['بانتظار أول صورة قمر صناعي','Waiting for the first satellite image'];
(async function openArchive(){try{const r=await fetch('/archive');if(!r.ok)throw Error();archive=await r.json();const dates=Object.keys(archive).sort();
 if(!dates.length){flag=finding='waiting';refresh();setTimeout(openArchive,15000);return}
 for(const id of ['start','end']){$(id).min=dates[0];$(id).max=dates.at(-1)}
 const liveDates=dates.filter(d=>archive[d].live);
 if(liveDates.length){day=liveDates.at(-1);mode='overlay';previous=[liveDates[Math.max(0,liveDates.length-7)],day]}
 else if(!archive[day]){day=dates[0];previous=[day,dates[Math.min(7,dates.length-1)]]}
 $('start').value=previous[0];$('end').value=previous[1];$('time').max=numeric(previous[1])-numeric(previous[0]);await load(day)
}catch{flag=finding='archiveError';refresh()}})();
