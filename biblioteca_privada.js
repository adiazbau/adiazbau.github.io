'use strict';
const fs=require('fs');
const zlib=require('zlib');
const STOP=new Set(['derecho','romano','romana','como','para','sobre','cual','cuales','cuando','donde','porque','entre','desde','hasta','explica','explicar','diferencia','tema','puede','tiene','actor','parte','partes','quiero','saber','acerca','segun']);
const clean=t=>String(t||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const PRIMARY = 'Lecciones de Derecho Romano';
let items=[];
function load(file = '/etc/secrets/ulpiano_library.b64'){
 try{
  const raw=fs.readFileSync(file,'utf8').trim();
  const parsed=JSON.parse(zlib.gunzipSync(Buffer.from(raw,'base64')).toString('utf8'));
  const primary=parsed.items.filter(item => item.s === PRIMARY);
  const topics=new Set(primary.map(item => Number(item.t)));
  const complete=Array.from({length:23}, (_,i) => topics.has(i+1)).every(Boolean);
  if (!complete || primary.some(item => item.e !== '2027')) throw new Error('Edición incorrecta');
  items=parsed.items;
  console.log('[PRIVATE_LIBRARY]',JSON.stringify({fragments:items.length,public:false}));
 }catch(err){
  items=[];
  console.warn('[PRIVATE_LIBRARY] no disponible: cargar archivo secreto en Render antes de publicar esta versión');
 }
 return items.length;
}
function search(query){
 if(!items.length)return {context:'',sources:[],topic:null};
 const terms=[...new Set(clean(query).match(/[a-z]{4,}/g)||[])].filter(t=>!STOP.has(t)).slice(0,22);
 if(!terms.length)return {context:'',sources:[],topic:null};
 const matches=[];
 for(const item of items){
  const content=clean((item.h||'')+' '+(item.x||''));
  const found=terms.filter(t=>content.includes(t));
  if(!found.length)continue;
  const heading=clean(item.h);
  let score=found.length*6+found.length/terms.length*14;
  score+=found.filter(t=>heading.includes(t)).length*8;
  if(item.s==='Lecciones de Derecho Romano')score*=1.5;
  // Las preguntas sobre la pretensión del proceso formulario deben recuperar
  // antes que nada la sección doctrinal exacta de Lecciones (2027).
  const keys=['intentio','condemnatio','pretension','petitum','formula'];
  const formulaQuery=terms.some(t=>keys.includes(t) && t!=='formula') || terms.includes('formula') && terms.includes('partes');
  if(formulaQuery && item.s==='Lecciones de Derecho Romano' &&
     item.t==='7' && /partes principales|f[oó]rmula y sus partes/i.test(item.h)) score+=65;
  else if(item.s==='El Derecho Romano como introducción al Derecho')score*=1.15;
  matches.push({item,score});
 }
 matches.sort((a,b)=>b.score-a.score);
 const selected=[],seen=new Set();
 for(const {item} of matches){
  const key=[item.s,item.t,item.h].join('|');
  if(seen.has(key))continue;
  seen.add(key);selected.push(item);
  if(selected.length===4)break;
 }
 const sources=selected.map(it=>({
  obra:it.s,edicion:it.e,tema:it.t||null,epigrafe:it.s==='Lecciones de Derecho Romano'?(it.h||null):null,
  pagina:it.p||null
 }));
 const v=selected.find(x=>x.s==='Lecciones de Derecho Romano'&&/^\d+$/.test(x.t||''));
 return {
  context:selected.map((it,i)=>'FRAGMENTO '+(i+1)+' | '+it.s+' ('+it.e+')'+(it.t?' | tema '+it.t:'')+' | '+it.h+'\n'+it.x).join('\n\n').slice(0,6500),
  sources,
  topic:v?{titulo:v.h,pagina:v.p||null,tema:Number(v.t),notaPagina:null}:null
 };
}
module.exports={load,search,ready:()=>items.length>0};
