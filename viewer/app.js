"use strict";
const $ = id => document.getElementById(id);
const el = (tag, text) => Object.assign(document.createElement(tag), {textContent:text});
function svg(tag, attrs, parent) {
  const x = document.createElementNS("http://www.w3.org/2000/svg",tag);
  Object.entries(attrs).forEach(([k,v])=>x.setAttribute(k,v)); parent.append(x); return x;
}
let db, nodes, children, selected, report, zoom=1, folded=new Set();
const fields=["type","generation","model","session_id"];
const pct=x=>(100*x).toLocaleString("ru",{maximumFractionDigits:2})+"%";
const prob=x=>x==null?"Не определена":typeof x==="number"?pct(x):pct(x.low)+"–"+pct(x.high);
function load(data) {
  if(data.metadata?.schema_version!==1 || !Array.isArray(data.nodes) || !data.nodes.length) throw Error("Ожидается непустая база PKE версии 1");
  const idx=new Map(data.nodes.map(n=>[n.id,n]));
  for(const n of idx.values()) if(!Array.isArray(n.parents)||n.parents.some(k=>!idx.has(k))) throw Error("Ошибка происхождения "+n.id);
  for(const key of ["relations","sources","evidence","sessions","contradictions","history","recalculation_history","settings"]) if(!data[key]) throw Error("Нет поля "+key);
  db=data; nodes=idx; children=new Map([...nodes.keys()].map(k=>[k,[]]));
  for(const n of nodes.values()) for(const p of n.parents) children.get(p).push(n.id);
  report=db.recalculation_history.at(-1)||{cycles:[],changed:[],issues:[]};
  selected=nodes.has("BOTH")?"BOTH":db.nodes[0].id; folded.clear(); zoom=1;
  $("filters").reset();
  for(const f of fields) {
    $(f).replaceChildren(new Option("Все",""));
    for(const v of new Set(db.nodes.map(n=>n[f]))) $(f).add(new Option(v,v));
  }
  $("title").textContent=db.metadata.title; $("counts").textContent=db.nodes.length+" узлов · "+db.relations.length+" связей · версия "+db.metadata.version+(db.history.at(-1)?.actor==="engine"?"":" · ожидает пересчёта");
  $("error").textContent=""; render();
  const box=svgBox(selected); if(box) $("map").scrollTo(Math.max(0,box.x-100),Math.max(0,box.y-160));
}
function walk(id,up) {
  const seen=new Set(),stack=[id];
  while(stack.length){const k=stack.pop();if(seen.has(k))continue;seen.add(k);stack.push(...(up?nodes.get(k).parents:children.get(k)));}
  return seen;
}
function pick(k, navigate=false) {
  selected=k;
  if(navigate){$("filters").reset();folded.clear();}
  render(); if(navigate){const b=svgBox(k);if(b)$("map").scrollTo(b.x*zoom,b.y*zoom);}
}
let positions;
function svgBox(k){return positions?.get(k);}
function render() {
  const mode=$("mode").value, limit=180, hidden=new Set();
  for(const k of folded) for(const d of walk(k,false)) if(d!==k)hidden.add(d);
  const groups={anc:()=>walk(selected,true),desc:()=>walk(selected,false),cycle:()=>new Set(report.cycles.flatMap(c=>c.nodes)),conflict:()=>new Set(db.contradictions.flatMap(c=>c.nodes)),changed:()=>new Set(report.changed)};
  const scope=groups[mode]?.(), term=$("search").value.trim().toLowerCase();
  const rows=db.nodes.filter(n=>{
    const v=n.probability,lo=typeof v==="number"?v:v?.low,hi=typeof v==="number"?v:v?.high;
    return !hidden.has(n.id)&&(!scope||scope.has(n.id))&&fields.every(f=>!$(f).value||String(n[f])===$(f).value)&&
      (!$("min").value||(hi!=null&&hi*100>=+$("min").value))&&(!$("max").value||(lo!=null&&lo*100<=+$("max").value))&&(n.id+" "+n.statement).toLowerCase().includes(term);
  });
  const visible=rows.slice(0,limit);
  if(rows.some(n=>n.id===selected)&&!visible.some(n=>n.id===selected))visible[limit-1]=nodes.get(selected);
  $("visible").textContent=visible.length+" из "+rows.length;
  const graph=$("graph");graph.replaceChildren();
  const levels=[...new Set(visible.map(n=>n.generation))].sort((a,b)=>b-a),counts=new Map();
  positions=new Map();
  for(const n of visible){const col=counts.get(n.generation)||0;counts.set(n.generation,col+1);positions.set(n.id,{x:20+col*162,y:22+levels.indexOf(n.generation)*104});}
  const w=Math.max(340,...[...counts.values()].map(n=>n*162+32)),h=Math.max(260,levels.length*104+20);
  graph.setAttribute("viewBox","0 0 "+w+" "+h);graph.setAttribute("width",w*zoom);graph.setAttribute("height",h*zoom);
  const defs=svg("defs",{},graph);
  for(const [id,color] of [["ancestry","#90a59c"],["influence","#ae6c46"]]){
    const marker=svg("marker",{id,viewBox:"0 0 10 10",refX:9,refY:5,markerWidth:6,markerHeight:6,orient:"auto-start-reverse"},defs);
    svg("path",{d:"M0 0 L10 5 L0 10 z",fill:color},marker);
  }
  function edge(a,b,math){
    const p=positions.get(a),q=positions.get(b);if(!p||!q)return;
    const start=p.x+69,end=q.x+69,sy=p.y+(q.y>p.y?45:0),ey=q.y+(q.y>p.y?0:45);
    const bend=p.y===q.y?sy-32:(sy+ey)/2;
    const d=a===b?"M "+start+" "+p.y+" c 40 -35 80 20 64 28":"M "+start+" "+sy+" C "+start+" "+bend+" "+end+" "+bend+" "+end+" "+ey;
    svg("path",{d,fill:"none",stroke:math?"#ae6c46":"#90a59c","stroke-dasharray":math?"4 3":"none","marker-end":"url(#"+(math?"influence":"ancestry")+")"},graph);
  }
  if(mode!=="math")for(const n of visible)for(const p of n.parents)edge(p,n.id,false);
  if(!["parents","anc","desc"].includes(mode))for(const r of db.relations)for(const p of r.inputs)edge(p,r.target,true);
  for(const n of visible){
    const p=positions.get(n.id),g=svg("g",{class:"vertex",tabindex:0,role:"button","aria-label":n.id+" "+n.statement,transform:"translate("+p.x+" "+p.y+")"},graph);
    g.onclick=()=>pick(n.id);g.onkeydown=e=>{if(["Enter"," "].includes(e.key)){e.preventDefault();pick(n.id);}};
    const band=db.settings.scale.find(s=>typeof n.probability==="number"&&(s.inclusive?n.probability>=s.min:n.probability>s.min));
    svg("rect",{width:140,height:45,rx:5,fill:selected===n.id?"#e0efe0":"#fffefa",stroke:selected===n.id?"#183e35":"#c4cec4","stroke-width":selected===n.id?2:1},g);
    svg("rect",{x:1,y:5,width:4,height:35,fill:band?.color||"#757b8b"},g);
    svg("text",{x:10,y:18},g).textContent=n.id+" · "+prob(n.probability);
    svg("text",{x:10,y:35,class:"caption"},g).textContent="G"+n.generation+" · "+n.status+(report.cycles.some(c=>c.nodes.includes(n.id))?" · цикл":"")+(db.contradictions.some(c=>c.nodes.includes(n.id))?" · спор":"")+(folded.has(n.id)?" ▸":"");
    svg("title",{},g).textContent=n.statement;
  }
  if(!visible.length)svg("text",{x:20,y:44},graph).textContent="Нет подходящих узлов";
  detail();
}
function detail() {
  const n=nodes.get(selected),panel=$("detail");panel.replaceChildren(el("small",n.id+" / G"+n.generation+" / "+n.status),el("h2",n.statement));
  function section(title,content){panel.append(el("h3",title),el("p",content||"—"));}
  function links(title,ids){panel.append(el("h3",title));for(const id of ids){const b=el("button",id);b.onclick=()=>pick(id,true);panel.append(b);}if(!ids.length)panel.append("—");}
  section("Вероятность",prob(n.probability)+" · "+n.probability_method+" · оценка ИИ "+prob(n.ai_probability));
  section("Контекст",n.model+" / "+n.space+" · "+n.context);
  links("Родители",n.parents);links("Потомки",children.get(n.id));links("Первоисточники",n.source_refs);
  for(const s of db.sources.filter(s=>n.source_refs.includes(s.id))){const d=el("details","");d.append(el("summary",s.path),el("p",s.text));panel.append(d);}
  section("Основания",db.evidence.filter(e=>n.evidence_ids.includes(e.id)).map(e=>e.id+" «"+e.quote+"»").join(" · "));
  section("Вывод",n.derivation);section("Аргументы за",n.arguments_for.join(" · "));section("Аргументы против",n.arguments_against.join(" · "));section("Допущения",n.assumptions.join(" · "));
  for(const r of db.relations.filter(r=>r.target===n.id||r.inputs.includes(n.id))){
    section("Связь · "+r.kind,r.target+" = "+r.op+"("+r.inputs.join(", ")+(r.weight!=null?", w="+r.weight:"")+") · "+r.assumption);
    links("Связанные узлы",[...new Set([...r.inputs,r.target])].filter(k=>k!==n.id));
  }
  for(const c of [...db.contradictions,...report.cycles,...report.issues].filter(c=>c.nodes.includes(n.id)))section(c.status||"Противоречие",c.message||c.description);
  const s=db.sessions.find(s=>s.id===n.session_id);section("Сессия "+s.id,s.task+" · "+s.result);
  const pos=db.nodes.indexOf(n), past=[];
  let current=n;
  for(const e of [...db.history].reverse()){
    const delta=e.undo.nodes;if(!delta)continue;
    if(pos>=delta.length){past.push("v"+e.version+" "+e.actor+" · создан · "+prob(current.probability));break;}
    const old=delta.rows[pos];if(old){past.push("v"+e.version+" "+e.actor+" · "+prob(old.probability)+" → "+prob(current.probability));current=old;}
  }
  section("История вероятности",past.reverse().join(" | "));
  $("fold").textContent=folded.has(n.id)?"Раскрыть ветвь":"Свернуть ветвь";
}
$("filters").oninput=()=>db&&render();
$("plus").onclick=()=>{zoom=Math.min(3,zoom*1.25);if(db)render();};$("minus").onclick=()=>{zoom=Math.max(.35,zoom/1.25);if(db)render();};
$("fold").onclick=()=>{if(!db)return;folded.has(selected)?folded.delete(selected):folded.add(selected);render();};
const map=$("map");let drag;
map.onpointerdown=e=>{if(!e.target.closest(".vertex")){drag=[e.clientX,e.clientY,map.scrollLeft,map.scrollTop];map.setPointerCapture(e.pointerId);}};
map.onpointermove=e=>{if(drag)map.scrollTo(drag[2]+drag[0]-e.clientX,drag[3]+drag[1]-e.clientY);};
map.onpointerup=map.onpointercancel=()=>{drag=null;};
let request=0;
$("file").onchange=async e=>{const seq=++request;try{const data=JSON.parse(await e.target.files[0].text());if(seq===request)load(data);}catch(err){$("error").textContent="Ошибка загрузки: "+err.message;}};
if(location.protocol!=="file:") fetch("knowledge.json").then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(data=>{if(!request)load(data);}).catch(err=>{if(!request)$("error").textContent="Ошибка загрузки: "+err.message;});
else $("error").textContent="Выберите knowledge.json с помощью кнопки «Открыть JSON».";
