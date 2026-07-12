let allLics=[];let filtro='todas';
let ROL='readonly';let NOMBRE_USER='';
let _dashPeriod='hoy';let _dashTab='lp';

async function api(url){const r=await fetch(url);if(r.status===401){location.href='/';return null;}return r.json();}
function _postulacionesVistas(){try{return JSON.parse(localStorage.getItem('postulaciones_vistas')||'[]');}catch(e){return[];}}
function _marcarPostulacionesVistas(codes){var v=_postulacionesVistas();codes.forEach(function(c){if(!v.includes(c))v.push(c);});localStorage.setItem('postulaciones_vistas',JSON.stringify(v));}
async function setMiEstado(codigo,estado){
  try{
    var r=await fetch('/api/mi-estado',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({codigo:codigo,estado:estado})});
    var d=await r.json();
    if(d.ok){
      var l=allLics.find(function(x){return x.codigo===codigo;});
      if(l){l.mi_estado=estado;l.mi_estado_auto=false;}
      return true;
    }
    return false;
  }catch(e){return false;}
}
async function cargarTodo(){
  document.getElementById('last-update').textContent='Actualizando...';
  const[lics,stats]=await Promise.all([api('/api/licitaciones'),api('/api/stats')]);
  if(!lics||!stats)return;
  allLics=lics;
  const ahora=new Date();const en3d=new Date(ahora);en3d.setDate(en3d.getDate()+3);
  const cierran=lics.filter(l=>l.cierre&&new Date(l.cierre)>ahora&&new Date(l.cierre)<=en3d).length;
  var _sd=function(id,v,c){var e=document.getElementById(id);if(e){e.className='sb-dot'+(c?' '+c:'');if(!v)e.className+=' hidden';}};_sd('nb-lics-dot',lics.length,'');_sd('nb-nuevas-dot',stats.nuevas_hoy,'red');_sd('nb-cierres-dot',cierran,'orange');_sd('nb-alertas-dot',stats.alertas,'');
  var vistos=_postulacionesVistas();var nuevosResultados=lics.filter(function(l){return l.mi_estado_auto&&(l.mi_estado==='adjudicado'||l.mi_estado==='no_adj')&&!vistos.includes(l.codigo);});_sd('nb-gestion-dot',nuevosResultados.length,'red');
  renderDashMetrics();renderDashLics();renderLics();renderNuevas();renderCierres();renderAlertas();
  document.getElementById('last-update').textContent='↻ '+new Date().toLocaleTimeString('es-CL');
  var eTotal=document.getElementById('e-total');if(eTotal)eTotal.textContent=stats.total;
  var eUlt=document.getElementById('e-ultima');if(eUlt&&stats.ultima)eUlt.textContent=new Date(stats.ultima).toLocaleString('es-CL');
  var dUlt=document.getElementById('d-ultima');if(dUlt&&stats.ultima)dUlt.textContent='Última detección: '+new Date(stats.ultima).toLocaleTimeString('es-CL');
  var dkw=document.getElementById('dash-kw-count');if(dkw){var kn=(_kwIncluir||[]).length;dkw.textContent=kn+' keyword'+(kn!==1?'s':'')+' activa'+(kn!==1?'s':'');}
}
function lic(l){
  const tc=(l.tipo||'').includes('agil')?'agil':'lp';
  const tl=(l.tipo||'').includes('agil')?'Ágil 1°':'LP';
  const est=l.mi_estado||'';
  const estMap={postulado:'Postulado',adjudicado:'Adjudicado',no_adj:'No adj.',revisando:'Revisando'};
  const estTag=est?'<span class="estado-badge '+est+'">'+(estMap[est]||est)+'</span>':'';
  let cierreDate='—',cierreCount='',countClass='';
  if(l.cierre){
    const dt=new Date(l.cierre);
    const dMs=dt-new Date();const d=dMs/(1000*60*60*24);
    cierreDate=dt.toLocaleDateString('es-CL',{day:'2-digit',month:'2-digit'})+' '+dt.toLocaleTimeString('es-CL',{hour:'2-digit',minute:'2-digit'});
    if(d<0){cierreCount='Cerrada';}
    else if(d<1){const h=Math.floor(dMs/(1000*60*60));const m=Math.floor((dMs%(1000*60*60))/(1000*60));cierreCount=h+'h '+m+'m';countClass='urgent';}
    else if(d<3){cierreCount=Math.ceil(d)+'d';countClass='soon';}
    else{cierreCount=Math.ceil(d)+'d';}
  }
  const lnk=l.codigo?'https://compra-agil.mercadopublico.cl/'+encodeURIComponent(l.codigo):(l.link||'#');
  return '<div class="li" onclick="abrirDetalle(\''+l.codigo+'\')">'
    +'<div class="li-left">'
      +'<div class="li-name">'+(l.nombre||'Sin nombre')+'</div>'
      +'<div class="li-meta"><span class="li-id">'+(l.codigo||'—')+'</span><span class="tag '+tc+'">'+tl+'</span>'+estTag+'</div>'
      +'<div class="li-row-acts">'
        +'<button class="lra-btn" title="Ver en MP" onclick="event.stopPropagation();window.open(\''+lnk+'\',\'_blank\')"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg></button>'
        +'<button class="lra-detalle" onclick="event.stopPropagation();abrirDetalle(\''+l.codigo+'\')">Detalle</button>'
      +'</div>'
    +'</div>'
    +'<div class="li-org-wrap"><div class="li-org2">'+(l.organismo||'—')+'</div><div class="li-region">'+(l.region||'')+'</div></div>'
    +'<div class="li-monto">'+(l.monto||'N/E')+'</div>'
    +'<div class="li-cierre-wrap"><div class="li-cierre-date">'+cierreDate+'</div>'+(cierreCount?'<div class="li-countdown '+countClass+'">'+cierreCount+'</div>':'')+'</div>'
  +'</div>';
}
function empty(txt){return '<div class="empty"><div style="font-size:2rem;opacity:0.3">◎</div><div style="font-family:var(--mono);font-size:0.75rem;color:var(--text3)">'+txt+'</div></div>';}
function filterByPeriod(lics,p){
  if(p==='todo')return lics;
  var ahora=new Date();var dias=p==='hoy'?1:p==='7d'?7:30;
  var desde=new Date(ahora);desde.setDate(desde.getDate()-dias);
  return lics.filter(function(l){return l.fecha_scraping&&new Date(l.fecha_scraping)>=desde;});
}
function renderDashMetrics(){
  var lics=filterByPeriod(allLics,_dashPeriod);
  var ahora=new Date();var hoy=new Date();hoy.setHours(0,0,0,0);
  var en3d=new Date(ahora);en3d.setDate(en3d.getDate()+3);
  var tot=document.getElementById('d-total');if(tot)tot.textContent=lics.length||'0';
  var hoyEl=document.getElementById('d-hoy');if(hoyEl)hoyEl.textContent=lics.filter(function(l){return new Date(l.fecha_scraping)>=hoy;}).length||'0';
  var agilEl=document.getElementById('d-agil');if(agilEl)agilEl.textContent=lics.filter(function(l){return (l.tipo||'').includes('agil');}).length||'0';
  var cEl=document.getElementById('d-cierran');if(cEl)cEl.textContent=lics.filter(function(l){return l.cierre&&new Date(l.cierre)>ahora&&new Date(l.cierre)<=en3d;}).length||'0';
}
function renderDashLics(){
  var lics=filterByPeriod(allLics,_dashPeriod).filter(function(l){return !esCerrada(l);});
  if(_dashTab==='agil')lics=lics.filter(function(l){return (l.tipo||'').includes('agil');});
  else lics=lics.filter(function(l){return !(l.tipo||'').includes('agil');});
  var el=document.getElementById('dash-lics');
  if(el)el.innerHTML=lics.slice(0,6).length?lics.slice(0,6).map(lic).join(''):empty('Sin resultados para este período');
}
function setDashPeriod(p,el){
  _dashPeriod=p;
  document.querySelectorAll('.dash-tab').forEach(function(t){t.classList.remove('active');});
  if(el)el.classList.add('active');
  renderDashMetrics();renderDashLics();
}
function setDashTab(t,el){
  _dashTab=t;
  document.querySelectorAll('.dash-ttab').forEach(function(x){x.classList.remove('active');});
  if(el)el.classList.add('active');
  renderDashLics();
}
function topSearch(val){
  var si=document.getElementById('search-input');
  if(si)si.value=val;
  if(!val)return;
  ir('licitaciones',document.getElementById('nav-licitaciones'));
  renderLics();
}
function esCerrada(l){return !!(l.cierre&&new Date(l.cierre)<new Date());}
function toggleFDiaRango(){
  const esRango=document.getElementById('f-dia').value==='custom';
  ['f-dia-desde','f-dia-sep','f-dia-hasta'].forEach(function(id){
    const el=document.getElementById(id);if(el)el.style.display=esRango?(id==='f-dia-sep'?'inline':'inline-block'):'none';
  });
}
function renderLics(){
  const q=document.getElementById('search-input').value.toLowerCase();
  const dia=document.getElementById('f-dia').value;
  let lics=[...allLics];
  if(q)lics=lics.filter(l=>(l.nombre||'').toLowerCase().includes(q)||(l.organismo||'').toLowerCase().includes(q)||(l.codigo||'').toLowerCase().includes(q));
  if(filtro==='archivadas'){lics=lics.filter(esCerrada);}
  else if(filtro==='adjudicadas'){lics=lics.filter(l=>l.mi_estado==='adjudicado');}
  else{
    lics=lics.filter(l=>!esCerrada(l));
    if(filtro==='relevantes')lics=lics.filter(l=>l.es_relevante);
    if(filtro==='agil')lics=lics.filter(l=>(l.tipo||'').includes('agil'));
  }
  if(dia==='custom'){
    const desdeV=document.getElementById('f-dia-desde').value;
    const hastaV=document.getElementById('f-dia-hasta').value;
    const desde=desdeV?new Date(desdeV+'T00:00:00'):null;
    const hasta=hastaV?new Date(hastaV+'T23:59:59'):null;
    lics=lics.filter(l=>{if(!l.fecha_scraping)return false;const fs=new Date(l.fecha_scraping);if(desde&&fs<desde)return false;if(hasta&&fs>hasta)return false;return true;});
  }else if(dia!==''){const ahora=new Date();const dNum=parseInt(dia);lics=lics.filter(l=>{if(!l.fecha_scraping)return false;const fs=new Date(l.fecha_scraping);const diffDias=(ahora-fs)/(864e5);if(dNum===0)return diffDias<1;if(dNum===1)return diffDias>=1&&diffDias<2;return diffDias<dNum;});}
  document.getElementById('lista-lics').innerHTML=lics.length?lics.map(lic).join(''):empty('Sin resultados');
}
function renderNuevas(){const hoy=new Date();hoy.setHours(0,0,0,0);const lics=allLics.filter(l=>new Date(l.fecha_scraping)>=hoy);document.getElementById('lista-nuevas').innerHTML=lics.length?lics.map(lic).join(''):empty('Sin licitaciones nuevas hoy');}
function renderCierres(){const ahora=new Date();const lics=allLics.filter(l=>l.cierre&&new Date(l.cierre)>ahora).sort((a,b)=>new Date(a.cierre)-new Date(b.cierre)).slice(0,15);if(!lics.length){document.getElementById('lista-cierres').innerHTML=empty('Sin licitaciones próximas a cerrar');return;}document.getElementById('lista-cierres').innerHTML=lics.map(l=>{const d=Math.ceil((new Date(l.cierre)-ahora)/(1000*60*60*24));const c=d<=1?'u':d<=3?'p':'n';const lb=d<=0?'HOY':d+'d';return '<div class="ci"><div class="cd '+c+'">'+lb+'</div><div style="flex:1;min-width:0"><div style="font-size:0.78rem;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'+(l.nombre||'Sin nombre')+'</div><div style="font-size:0.65rem;color:var(--text2);margin-top:1px">'+(l.organismo||'—')+'</div><div style="font-family:var(--mono);font-size:0.65rem;color:var(--green);margin-top:2px">'+(l.monto||'N/E')+'</div></div><a href="'+(l.link||'#')+'" target="_blank" class="btn p" style="font-size:0.68rem;text-decoration:none">Ver →</a></div>';}).join('');}
function renderAlertas(){const lics=allLics.filter(l=>l.alerta_enviada);document.getElementById('lista-alertas').innerHTML=lics.length?lics.map(l=>'<div style="padding:0.85rem 1.3rem;border-bottom:1px solid var(--border);display:flex;align-items:flex-start;gap:0.7rem"><div style="width:30px;height:30px;border-radius:7px;background:rgba(16,185,129,0.1);display:flex;align-items:center;justify-content:center;flex-shrink:0">✅</div><div><div style="font-size:0.78rem;font-weight:500">'+(l.nombre||'Sin nombre')+'<span style="font-size:0.58rem;padding:0.1rem 0.38rem;border-radius:4px;background:rgba(37,211,102,0.1);color:#25d366;margin-left:0.4rem">📱 WhatsApp</span></div><div style="font-size:0.65rem;color:var(--text2);margin-top:2px;font-family:var(--mono)">'+new Date(l.fecha_scraping).toLocaleString('es-CL')+' · '+(l.organismo||'—')+'</div></div></div>').join(''):empty('Aún no se han enviado alertas');}
function setF(f,el){filtro=f;['todas','rel','agil','arch','adj-lic'].forEach(x=>{const b=document.getElementById('f-'+x);if(b)b.className='btn';});el.className='btn p';renderLics();}

const T={dashboard:['Dashboard','Datos en tiempo real'],detalle:['Detalle licitación','Información completa y seguimiento'],calendario:['Calendario','Cierres por mes'],gestion:['Mis postulaciones','Seguimiento y resultados'],inteligencia:['Inteligencia','Análisis del mercado'],keywords:['Keywords','Gestiona las palabras clave'],licitaciones:['Licitaciones','Todas las detectadas por el scraper'],nuevas:['Nuevas hoy','Últimas 24 horas'],cierres:['Próximos cierres','Ordenados por urgencia'],alertas:['Alertas WhatsApp','Historial de mensajes'],estado:['Estado sistema','Conexiones y estadísticas'],admin:['Panel Admin','Gestión de usuarios y roles']};

const SECCION_ROLES={alertas:['admin','socio'],inteligencia:['admin','socio'],precios:['admin','socio'],keywords:['admin'],estado:['admin'],admin:['admin'],gestion:['admin','socio','operaciones']};

function ir(sec,btn){
  const req=SECCION_ROLES[sec];
  if(req&&!req.includes(ROL)){toast('Sin acceso a esta sección','red');return;}
  document.querySelectorAll('.sec').forEach(s=>s.classList.remove('active'));
  document.querySelectorAll('.sb-btn').forEach(n=>n.classList.remove('active'));
  const s=document.getElementById('s-'+sec);if(s)s.classList.add('active');
  if(btn)btn.classList.add('active');
  if(T[sec]){document.getElementById('PT').innerHTML='<div class="pt">'+T[sec][0]+'</div><div class="ps">'+T[sec][1]+'</div>';}
  if(sec==='gestion'){renderGestion();var resueltas=allLics.filter(function(l){return l.mi_estado_auto&&(l.mi_estado==='adjudicado'||l.mi_estado==='no_adj');}).map(function(l){return l.codigo;});_marcarPostulacionesVistas(resueltas);var gd=document.getElementById('nb-gestion-dot');if(gd)gd.className='sb-dot hidden';}
  if(sec==='precios')renderPrecios();
  if(sec==='inteligencia')renderInteligencia();
  if(sec==='calendario')renderCalendario();
  if(sec==='admin')renderAdmin();
  if(sec!=='detalle')location.hash=sec;
}

async function logout(){await fetch('/api/logout',{method:'POST'});location.href='/';}
const C={green:'var(--green)',blue:'var(--blue)',orange:'var(--orange)',red:'var(--red)'};
function toast(msg,color){color=color||'green';const w=document.getElementById('TW');const t=document.createElement('div');t.className='toast';t.innerHTML='<div class="tdot" style="background:'+C[color]+'"></div><div class="tmsg">'+msg+'</div>';w.appendChild(t);setTimeout(function(){t.remove();},3200);}

var _secPrev='licitaciones';var _licNow=null;var _licDetDesc='';
var _kwIncluir=[];var _kwExcluir=[];

function abrirDetalle(cod){
  var l=allLics.find(function(x){return x.codigo===cod;});
  if(!l)return;
  _licNow=l;
  var activa=document.querySelector('.sec.active');
  if(activa&&activa.id!=='s-detalle')_secPrev=activa.id.replace('s-','');
  document.getElementById('d-nombre').textContent=l.nombre||'Sin nombre';
  document.getElementById('d-org').textContent=(l.codigo||'—')+' · '+(l.organismo||'—');
  document.getElementById('d-monto').textContent=l.monto||'N/E';
  document.getElementById('d-region').textContent=l.region||'Sin región';
  document.getElementById('d-tipo').textContent=(l.tipo||'').includes('agil')?'Compra Ágil':'Licitación';
  document.getElementById('d-fecha').textContent=new Date(l.fecha_scraping).toLocaleString('es-CL');
  document.getElementById('d-link').href=l.codigo?'https://compra-agil.mercadopublico.cl/'+encodeURIComponent(l.codigo):(l.link||'#');
  document.getElementById('dtag-alerta').style.display=l.alerta_enviada?'inline-flex':'none';
  var cEl=document.getElementById('d-cierre');
  if(l.cierre){var dv=(new Date(l.cierre)-new Date())/(864e5);cEl.textContent=new Date(l.cierre).toLocaleString('es-CL',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})+(dv<1?' ⚠️ HOY':dv<3?' ('+Math.ceil(dv)+'d)':'');cEl.style.color=dv<1?'var(--red)':dv<3?'var(--orange)':'var(--text)';}
  else{cEl.textContent='—';}
  document.getElementById('d-estado').value=l.mi_estado||'';
  document.getElementById('d-notas').value=localStorage.getItem('n_'+l.codigo)||'';
  var raEl=document.getElementById('d-resultado-auto');
  if(raEl){
    if(l.mi_estado_auto&&l.mi_estado==='adjudicado'){
      raEl.style.display='block';raEl.style.background='var(--green-bg)';raEl.style.color='var(--green)';
      raEl.textContent='🏆 Detectado automáticamente: ganaste esta licitación.';
    }else if(l.mi_estado_auto&&l.mi_estado==='no_adj'){
      raEl.style.display='block';raEl.style.background='rgba(220,38,38,0.08)';raEl.style.color='var(--red)';
      raEl.textContent='Detectado automáticamente — Ganador: '+(l.ganador||'No informado')+(l.precio_ganador?' ($'+Number(l.precio_ganador).toLocaleString('es-CL')+')':'');
    }else{
      raEl.style.display='none';
    }
  }
  ir('detalle',null);
  location.hash='detalle-'+cod;
  cargarDet(l.codigo);
}
async function cargarDet(cod){
  document.getElementById('d-desc').textContent='Cargando...';
  document.getElementById('d-items').innerHTML='<div style="padding:1rem 0;text-align:center"><div class="spinner"></div></div>';
  document.getElementById('d-adj').innerHTML='<div style="padding:1rem 0;text-align:center"><div class="spinner"></div></div>';
  var cardCotizReset=document.getElementById('card-cotizaciones');if(cardCotizReset)cardCotizReset.style.display='none';
  var cfEl=document.getElementById('d-cierre-f');if(cfEl&&_licNow&&_licNow.cierre)cfEl.textContent=new Date(_licNow.cierre).toLocaleString('es-CL');
  var ffEl=document.getElementById('d-fecha-f');if(ffEl&&_licNow&&_licNow.fecha_scraping)ffEl.textContent=new Date(_licNow.fecha_scraping).toLocaleString('es-CL');
  try{
    var r=await fetch('/api/detalle/'+cod);
    if(!r.ok)throw new Error(r.status);
    var d=await r.json();
    _licDetDesc=d.descripcion||'';
    document.getElementById('d-desc').textContent=_licDetDesc||'Sin descripción disponible.';
    var tot=d.total_ofertas||0;
    var cb=document.getElementById('d-cotizaciones');
    if(cb){cb.textContent=tot+' cotizacion'+(tot!==1?'es':'');cb.style.color=tot>5?'var(--red)':tot>2?'var(--orange)':'var(--green)';}
    var cbd=document.getElementById('d-cotizaciones-detail');
    if(cbd){cbd.textContent=tot+' cotizacion'+(tot!==1?'es':'');cbd.style.color=tot>5?'var(--red)':tot>2?'var(--orange)':'var(--green)';cbd.style.fontWeight='700';}
    if(d.direccion_entrega){var el=document.getElementById('d-dir');if(el)el.textContent=d.direccion_entrega;}
    if(d.plazo_entrega){var el=document.getElementById('d-plazo');if(el)el.textContent=d.plazo_entrega+' días hábiles';}
    if(d.fecha_cierre_2do){var el=document.getElementById('d-cierre2');if(el)el.textContent=d.fecha_cierre_2do;}
    if(d.criterio_seleccion){var el=document.getElementById('d-criterio');if(el)el.textContent=d.criterio_seleccion;}
    if(d.organismo_rut){var el=document.getElementById('d-rut');if(el)el.textContent=d.organismo_rut;}
    var items=d.items||[];
    document.getElementById('d-items-n').textContent=items.length+' item'+(items.length!==1?'s':'');
    document.getElementById('d-items').innerHTML=items.length?items.map(function(it){return '<div class="item-card"><div style="font-size:0.62rem;color:var(--text3);font-family:var(--mono);margin-bottom:0.25rem">'+(it.nombre?'<b style=\'color:var(--text2)\'>'+it.nombre+'</b> · ':'')+' Cant: '+it.cantidad+' '+it.unidad+(it.codigo?' · Cód: '+it.codigo:'')+'</div><div style="font-size:0.77rem;line-height:1.5">'+it.descripcion+'</div></div>';}).join(''):'<div style="color:var(--text3);font-size:0.75rem">Sin items</div>';
    var adjs=d.adjuntos||[];
    document.getElementById('d-adj-n').textContent=adjs.length+' archivo'+(adjs.length!==1?'s':'');
    _adjsList=adjs;document.getElementById('d-adj').innerHTML=adjs.length?adjs.map(function(a,i){return '<div class="adj-row"><span style="font-size:0.85rem;color:var(--text3)">📄</span><span class="adj-name" title="'+a.nombre+'">'+a.nombre+'</span><div style="display:flex;gap:0.3rem;flex-shrink:0">'+(ROL==='admin'||ROL==='socio'?'<button class="ab adj-bia-btn" onclick="abrirBiaIdx('+i+',event)" style="background:var(--green-bg);border-color:#a7f3d0;color:var(--green)">IA</button>':'')+'<a href="'+a.url+'" target="_blank" class="ab p">Ver</a><a href="'+a.url+'" download class="ab">↓</a></div></div>';}).join(''):'<div style="color:var(--text3);font-size:0.75rem;padding:0.5rem 0">Sin adjuntos disponibles</div>';
    var cotiz=d.cotizaciones||[];
    var cardCotiz=document.getElementById('card-cotizaciones');
    if(cardCotiz){
      if(cotiz.length){
        cardCotiz.style.display='';
        document.getElementById('d-cotiz-n').textContent=cotiz.length+' proveedor'+(cotiz.length!==1?'es':'');
        document.getElementById('d-cotiz').innerHTML=cotiz.map(function(c){
          var sel=c.seleccionado;
          return '<div style="display:flex;justify-content:space-between;align-items:center;gap:.6rem;padding:.5rem 0;border-bottom:1px solid var(--border)'+(sel?';background:var(--green-bg);margin:0 -1.3rem;padding-left:1.3rem;padding-right:1.3rem':'')+'">'
            +'<div style="min-width:0;flex:1">'
              +'<div style="font-size:.75rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:'+(sel?'var(--green)':'var(--text)')+'">'+(sel?'🏆 ':'')+(c.razon_social||'—')+'</div>'
              +'<div style="font-size:.62rem;color:var(--text3);font-family:var(--mono)">'+(c.rut_proveedor||'')+'</div>'
            +'</div>'
            +'<div style="text-align:right;flex-shrink:0">'
              +'<div style="font-size:.78rem;font-weight:700;font-family:var(--mono)">$'+Number(c.monto_total||0).toLocaleString('es-CL')+'</div>'
              +'<div style="font-size:.6rem;color:var(--text3)">neto $'+Number(c.valor_neto||0).toLocaleString('es-CL')+'</div>'
            +'</div>'
          +'</div>';
        }).join('');
      }else{
        cardCotiz.style.display='none';
      }
    }
  }catch(e){
    document.getElementById('d-desc').textContent='No se pudo cargar el detalle.';
    document.getElementById('d-items').innerHTML='<div style="color:var(--text3);font-size:0.75rem">Error</div>';
    document.getElementById('d-adj').innerHTML='<div style="color:var(--text3);font-size:0.75rem">Error</div>';
  }
  renderAnalisisTab();
  renderHistTab();
}
function volverDetalle(){ir(_secPrev,document.getElementById('nav-'+_secPrev));}
async function guardarDet(){
  if(!_licNow)return;
  localStorage.setItem('n_'+_licNow.codigo,document.getElementById('d-notas').value);
  var estado=document.getElementById('d-estado').value;
  var ok=await setMiEstado(_licNow.codigo,estado);
  if(ok){renderLics();renderDashLics();toast('Guardado ✓','green');}
  else toast('Guardado localmente, pero falló al sincronizar','orange');
}
function renderKW(){document.getElementById('kw-incluir').innerHTML=_kwIncluir.map(function(w,i){return '<span class="kw-tag">'+w+'<button onclick="_kwIncluir.splice('+i+',1);renderKW()">×</button></span>';}).join('');document.getElementById('kw-excluir').innerHTML=_kwExcluir.map(function(w,i){return '<span class="kw-tag" style="border-color:rgba(239,68,68,0.3);color:var(--red)">'+w+'<button onclick="_kwExcluir.splice('+i+',1);renderKW()">×</button></span>';}).join('');}
function addKW(){var v=document.getElementById('kw-nueva').value.trim().toLowerCase();if(v&&!_kwIncluir.includes(v)){_kwIncluir.push(v);renderKW();document.getElementById('kw-nueva').value='';}}
function addKWExc(){var v=document.getElementById('kw-exc-nueva').value.trim().toLowerCase();if(v&&!_kwExcluir.includes(v)){_kwExcluir.push(v);renderKW();document.getElementById('kw-exc-nueva').value='';}}
async function guardarKW(){try{var r=await fetch('/api/keywords',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({palabras_clave:_kwIncluir,palabras_excluir:_kwExcluir})});var d=await r.json();if(d.ok)toast('Keywords guardadas ✓ Se aplican en el próximo ciclo del scraper (unos minutos).','green');else toast('Error','red');}catch(e){toast('Error','red');}}

// CALENDARIO
var _calMes=new Date().getMonth();var _calAnio=new Date().getFullYear();
function calMes(dir){_calMes+=dir;if(_calMes>11){_calMes=0;_calAnio++;}if(_calMes<0){_calMes=11;_calAnio--;}renderCalendario();}
function renderCalendario(){
  var meses=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'];
  document.getElementById('cal-titulo').textContent='📅 Calendario de cierres — '+meses[_calMes]+' '+_calAnio;
  var ultimoDia=new Date(_calAnio,_calMes+1,0).getDate();
  var hoy=new Date();
  var licsXDia={};
  allLics.forEach(function(l){if(!l.cierre)return;var d=new Date(l.cierre);if(d.getFullYear()===_calAnio&&d.getMonth()===_calMes){var k=d.getDate();if(!licsXDia[k])licsXDia[k]=[];licsXDia[k].push(l);}});
  var startDow=(new Date(_calAnio,_calMes,1).getDay()+6)%7;
  var html='';
  for(var i=0;i<startDow;i++)html+='<div class="cal-empty"></div>';
  for(var d=1;d<=ultimoDia;d++){
    var esHoy=hoy.getDate()===d&&hoy.getMonth()===_calMes&&hoy.getFullYear()===_calAnio;
    var lics=licsXDia[d]||[];
    var cls='cal-day'+(esHoy?' today':'');
    var dStr=String(d);
    html+='<div class="'+cls+'" onclick="verDia('+d+')">';
    html+='<div class="cal-num'+(esHoy?' today':'')+'">'+d+'</div>';
    lics.slice(0,3).forEach(function(l){var dv=(new Date(l.cierre)-hoy)/864e5;var cl=dv<1?'red':dv<7?'orange':'blue';html+='<div class="cal-event '+cl+'">'+l.nombre.substring(0,22)+'</div>';});
    if(lics.length>3)html+='<div style="font-size:0.48rem;color:var(--text3);font-family:var(--mono)">+' +(lics.length-3)+' más</div>';
    html+='</div>';
  }
  document.getElementById('cal-grid').innerHTML=html;
}
function verDia(dia){
  var lics=allLics.filter(function(l){if(!l.cierre)return false;var d=new Date(l.cierre);return d.getDate()===dia&&d.getMonth()===_calMes&&d.getFullYear()===_calAnio;});
  var meses=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'];
  var card=document.getElementById('cal-dia-card');
  document.getElementById('cal-dia-tit').textContent=dia+' de '+meses[_calMes]+' '+_calAnio;
  document.getElementById('cal-dia-sub').textContent=lics.length+' licitacion'+(lics.length!==1?'es':'')+' cierran este día';
  document.getElementById('cal-dia-lista').innerHTML=lics.length?lics.map(lic).join(''):empty('Sin licitaciones este día');
  card.style.display=lics.length?'block':'none';
  if(lics.length)card.scrollIntoView({behavior:'smooth'});
}

// GESTIÓN
function parseMonto(m){if(!m)return 0;return parseInt((m+'').replace(/[^0-9]/g,''))||0;}
function fmtMonto(n){if(!n)return '—';return '$'+n.toLocaleString('es-CL');}
function getMisLics(){return allLics.filter(function(l){return l.mi_estado;});}
function renderGestion(){
  var fEst=document.getElementById('g-filtro').value;
  var fDia=document.getElementById('g-dia').value;
  var all=getMisLics();
  var lics=fEst?all.filter(function(l){return l.mi_estado===fEst;}):all;
  if(fDia!==''){var ahora=new Date();var dNum=parseInt(fDia);lics=lics.filter(function(l){if(!l.fecha_scraping)return false;var fs=new Date(l.fecha_scraping);var diff=(ahora-fs)/864e5;if(dNum===0)return diff<1;if(dNum===1)return diff>=1&&diff<2;return diff<dNum;});}
  document.getElementById('g-post').textContent=all.filter(function(l){return l.mi_estado==='postulado';}).length;
  document.getElementById('g-gan').textContent=all.filter(function(l){return l.mi_estado==='adjudicado';}).length;
  document.getElementById('g-noadj').textContent=all.filter(function(l){return l.mi_estado==='no_adj';}).length;
  document.getElementById('g-rev').textContent=all.filter(function(l){return l.mi_estado==='revisando';}).length;
  var postuladas=all.filter(function(l){return ['postulado','adjudicado','no_adj'].includes(l.mi_estado);});
  var ganadas=all.filter(function(l){return l.mi_estado==='adjudicado';});
  var mPost=postuladas.reduce(function(s,l){return s+parseMonto(l.monto);},0);
  var mGan=ganadas.reduce(function(s,l){return s+parseMonto(l.monto);},0);
  var tasa=postuladas.length?Math.round(ganadas.length/postuladas.length*100):0;
  var prom=ganadas.length?Math.round(mGan/ganadas.length):0;
  document.getElementById('g-total-post').textContent=fmtMonto(mPost);
  document.getElementById('g-total-gan').textContent=fmtMonto(mGan);
  document.getElementById('g-tasa').textContent=tasa+'%';
  document.getElementById('g-prom').textContent=fmtMonto(prom);
  var estMap={postulado:'✅ Postulado',adjudicado:'🏆 Adjudicado',no_adj:'❌ No adjudicado',revisando:'👁 Revisando'};
  var vistos=_postulacionesVistas();
  lics=lics.slice().sort(function(a,b){
    var aNuevo=a.mi_estado_auto&&(a.mi_estado==='adjudicado'||a.mi_estado==='no_adj')&&!vistos.includes(a.codigo);
    var bNuevo=b.mi_estado_auto&&(b.mi_estado==='adjudicado'||b.mi_estado==='no_adj')&&!vistos.includes(b.codigo);
    return (bNuevo?1:0)-(aNuevo?1:0);
  });
  document.getElementById('g-lista').innerHTML=lics.length?lics.map(function(l){
    var est=l.mi_estado||'';
    var nota=localStorage.getItem('n_'+l.codigo)||'';
    var esNuevo=l.mi_estado_auto&&(est==='adjudicado'||est==='no_adj')&&!vistos.includes(l.codigo);
    var cs='';if(l.cierre){var dv=(new Date(l.cierre)-new Date())/864e5;cs=dv<1?'lcl u':dv<3?'lcl p':'lcl';}
    var ganadorInfo=(est==='no_adj'&&l.mi_estado_auto&&l.ganador)?'<div style="font-size:0.7rem;color:var(--red);margin-top:0.2rem">Ganador: '+l.ganador+(l.precio_ganador?' ($'+Number(l.precio_ganador).toLocaleString('es-CL')+')':'')+'</div>':'';
    return '<div class="li" onclick="abrirDetalle(\''+l.codigo+'\')"'+(esNuevo?' style="border-left:3px solid var(--red)"':'')+'><div class="prio '+(est==='adjudicado'?'b':est==='postulado'?'m':'a')+'"></div><div><div class="lc">'+l.codigo+'</div><div class="ln">'+(esNuevo?'🆕 ':'')+l.nombre+'</div><div class="lo">🏛 '+l.organismo+'</div><div class="ltags"><span class="estado-badge '+est+'">'+(estMap[est]||est)+'</span>'+(nota?'<span class="tag pb">📝 Notas</span>':'')+'</div>'+ganadorInfo+(nota?'<div style="font-size:0.7rem;color:var(--text2);margin-top:0.2rem;font-style:italic">'+nota.substring(0,70)+(nota.length>70?'...':'')+'</div>':'')+'</div><div class="lr"><div class="lm">'+l.monto+'</div>'+(l.cierre?'<div class="'+cs+'">'+new Date(l.cierre).toLocaleDateString('es-CL')+'</div>':'')+'</div></div>';
  }).join(''):'<div style="padding:2rem;text-align:center;color:var(--text3);font-size:0.75rem">Sin licitaciones con ese filtro</div>';
  var ahora=new Date();
  var prox=all.filter(function(l){return l.mi_estado==='postulado'&&l.cierre&&new Date(l.cierre)>ahora;}).sort(function(a,b){return new Date(a.cierre)-new Date(b.cierre);}).slice(0,5);
  document.getElementById('g-proximas').innerHTML=prox.length?prox.map(function(l){var dv=Math.ceil((new Date(l.cierre)-ahora)/864e5);var c=dv<=1?'u':dv<=3?'p':'n';return '<div class="ci" onclick="abrirDetalle(\''+l.codigo+'\')"><div class="cd '+c+'">'+(dv<=0?'HOY':dv+'d')+'</div><div style="flex:1;min-width:0"><div style="font-size:0.75rem;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'+l.nombre+'</div><div style="font-size:0.65rem;color:var(--green);font-family:var(--mono)">'+l.monto+'</div></div></div>';}).join(''):'<div style="padding:1rem 1.3rem;color:var(--text3);font-size:0.75rem">Sin postulaciones activas próximas a cerrar</div>';
}

// INTELIGENCIA
function renderInteligencia(){
  if(!allLics.length)return;
  var orgs={};allLics.forEach(function(l){var o=l.organismo||'—';orgs[o]=(orgs[o]||0)+1;});
  var orgsSorted=Object.entries(orgs).sort(function(a,b){return b[1]-a[1];});
  document.getElementById('i-orgs').textContent=orgsSorted.length;
  document.getElementById('i-total').textContent=allLics.length;
  var montos=allLics.map(function(l){return parseMonto(l.monto);}).filter(function(m){return m>0;});
  var prom=montos.length?Math.round(montos.reduce(function(a,b){return a+b;},0)/montos.length):0;
  document.getElementById('i-prom').textContent=prom?fmtMonto(prom):'—';
  var maxOrg=orgsSorted[0]?orgsSorted[0][1]:1;
  document.getElementById('i-orgs-lista').innerHTML=orgsSorted.slice(0,10).map(function(e){
    var pct=Math.round(e[1]/allLics.length*100);
    var barW=Math.round(e[1]/maxOrg*100);
    return '<div class="comp-row"><div style="flex:1;min-width:0">'
      +'<div style="font-size:.78rem;font-weight:500;margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'+e[0]+'</div>'
      +'<div style="height:3px;background:var(--border);border-radius:2px"><div style="height:3px;background:var(--blue);border-radius:2px;width:'+barW+'%"></div></div>'
      +'</div><div style="font-family:var(--mono);font-size:.72rem;color:var(--blue);margin-left:.75rem;white-space:nowrap">'+e[1]+' lic.</div></div>';
  }).join('');
  var hoy=new Date();var dias={};
  for(var i=13;i>=0;i--){var d=new Date(hoy);d.setDate(d.getDate()-i);dias[d.toISOString().split('T')[0]]=0;}
  allLics.forEach(function(l){if(!l.fecha_scraping)return;var dk=l.fecha_scraping.split('T')[0];if(dias.hasOwnProperty(dk))dias[dk]++;});
  var vals=Object.values(dias);var keys=Object.keys(dias);var maxV=Math.max.apply(null,vals)||1;
  document.getElementById('i-bars').innerHTML=vals.map(function(v,idx){
    var h=Math.max(Math.round(v/maxV*100),2);
    var color=v>3?'var(--blue)':v>0?'var(--cyan)':'var(--border)';
    return '<div title="'+keys[idx]+': '+v+' lic." style="flex:1;height:'+h+'%;background:'+color+';border-radius:2px 2px 0 0"></div>';
  }).join('');
  document.getElementById('i-bar-labels').innerHTML=keys.filter(function(_,idx){return idx%2===0;}).map(function(k){
    var dObj=new Date(k);return '<span>'+(dObj.getDate())+'/'+(dObj.getMonth()+1)+'</span>';
  }).join('');
}

// COTIZACIÓN
var _cotItems=[];var _cotDocs=[];
function abrirCotizacion(lic,items){
  _licNow=lic;_cotItems=items||[];
  document.getElementById('cot-id').textContent='ID '+lic.codigo+' · Ágil 1°';
  document.getElementById('cot-nombre').textContent=lic.nombre;
  document.getElementById('cot-org').textContent=lic.organismo;
  document.getElementById('cot-fcierre').value=lic.cierre?new Date(lic.cierre).toLocaleDateString('es-CL'):'—';
  var fv=new Date();fv.setDate(fv.getDate()+30);document.getElementById('cot-fvigencia').value=fv.toISOString().split('T')[0];
  var fl=new Date();fl.setDate(fl.getDate()+7);document.getElementById('cot-flimite').value=fl.toISOString().split('T')[0];
  var borrador=localStorage.getItem('cot_'+lic.codigo);
  if(borrador){var b=JSON.parse(borrador);document.getElementById('cot-nombre-cot').value=b.nombre_cot||'';document.getElementById('cot-detalle').value=b.detalle||'';document.getElementById('cot-responsable').value=b.responsable||NOMBRE_USER||'';document.getElementById('cot-cotizador').value=b.cotizador||NOMBRE_USER||'';}
  renderCotItems();document.getElementById('cot-docs-list').innerHTML='';_cotDocs=[];
  document.getElementById('modal-cot').style.display='flex';
}
function cerrarCot(){document.getElementById('modal-cot').style.display='none';}
function renderCotItems(){
  if(!_cotItems.length){document.getElementById('cot-items-list').innerHTML='<div style="color:#6b7280;font-size:0.82rem;padding:1rem;text-align:center">Sin items — ingresa tu precio en despacho</div>';return;}
  document.getElementById('cot-items-list').innerHTML=_cotItems.map(function(it,i){var saved=localStorage.getItem('cot_item_'+(_licNow?_licNow.codigo:'')+'_'+i);var sv=saved?JSON.parse(saved):{};return '<div class="cot-item-card"><div style="display:flex;gap:0.5rem;align-items:center;margin-bottom:0.5rem">'+(it.codigo?'<span class="cot-item-code">Cód.: '+it.codigo+'</span>':'')+'<span class="cot-item-cant">Cant.: '+it.cantidad+'</span></div><div class="cot-item-name" style="margin-bottom:0.75rem">'+(it.nombre||'')+' '+it.descripcion+'</div><div class="cot-item-fields"><div><label style="font-size:0.72rem;color:#374151;font-weight:600;display:block;margin-bottom:0.25rem">Valor unitario</label><div class="cot-price-prefix"><span class="cot-price-sym">$</span><input class="cot-price-input" type="number" id="cot-precio-'+i+'" value="'+(sv.precio||0)+'" oninput="calcTotales()" style="flex:1"></div></div><div><label style="font-size:0.72rem;color:#374151;font-weight:600;display:block;margin-bottom:0.25rem">Especificaciones</label><textarea class="cot-textarea" id="cot-spec-'+i+'" style="min-height:50px">'+(sv.spec||'')+'</textarea></div><div><label style="font-size:0.72rem;color:#374151;font-weight:600;display:block;margin-bottom:0.25rem">Comentarios</label><textarea class="cot-textarea" id="cot-com-'+i+'" style="min-height:50px">'+(sv.com||'')+'</textarea></div></div></div>';}).join('');
  calcTotales();
}
function calcTotales(){var neto=0;_cotItems.forEach(function(it,i){var p=parseFloat(document.getElementById('cot-precio-'+i)?.value||0)||0;neto+=p*(parseFloat(it.cantidad)||1);});var desp=parseFloat(document.getElementById('cot-despacho')?.value||0)||0;neto+=desp;var iva=Math.round(neto*0.19);var total=neto+iva;var fmt=function(n){return '$ '+n.toLocaleString('es-CL');};document.getElementById('cot-neto').textContent=fmt(neto);document.getElementById('cot-iva').textContent=fmt(iva);document.getElementById('cot-total').textContent=fmt(total);}
function guardarCot(){if(!_licNow)return;localStorage.setItem('cot_'+_licNow.codigo,JSON.stringify({nombre_cot:document.getElementById('cot-nombre-cot').value,detalle:document.getElementById('cot-detalle').value,responsable:document.getElementById('cot-responsable').value,cotizador:document.getElementById('cot-cotizador').value}));_cotItems.forEach(function(it,i){localStorage.setItem('cot_item_'+_licNow.codigo+'_'+i,JSON.stringify({precio:document.getElementById('cot-precio-'+i)?.value||0,spec:document.getElementById('cot-spec-'+i)?.value||'',com:document.getElementById('cot-com-'+i)?.value||''}));});toast('Borrador guardado ✓','green');}
function _extMsg(sendType,recvType,extra,timeout){
  return new Promise(function(resolve){
    var done=false;
    function handler(ev){
      if(ev.data&&ev.data.type===recvType){done=true;window.removeEventListener('message',handler);resolve(ev.data);}
    }
    window.addEventListener('message',handler);
    window.postMessage(Object.assign({type:sendType},extra||{}),'*');
    setTimeout(function(){if(!done){window.removeEventListener('message',handler);resolve(null);}},timeout||3000);
  });
}
function getMpCookiesFromExtension(){
  return _extMsg('LICITANDO_GET_MP_COOKIES','LICITANDO_MP_COOKIES',null,3000).then(function(d){
    return d?{sqlAuthCookie:d.sqlAuthCookie||null,aspSession:d.aspSession||null}:null;
  });
}
function getRecaptchaToken(url){
  return _extMsg('LICITANDO_GET_RECAPTCHA','LICITANDO_RECAPTCHA_READY',{url:url},32000).then(function(d){
    return d?d.token||null:null;
  });
}
async function irAPostular(){
  guardarCot();
  if(!_licNow||!_licNow.codigo)return;
  var items=[];
  _cotItems.forEach(function(it,i){
    var pu=parseInt(document.getElementById('cot-precio-'+i)?.value||0)||0;
    items.push({nombre:it.nombre||it.descripcion||'',cantidad:parseInt(it.cantidad)||1,precio_unitario:pu,codigo_mp:it.codigo||''});
  });
  var sinPrecio=items.filter(function(it){return !it.precio_unitario;});
  if(sinPrecio.length){toast('Ingresa precios para todos los ítems antes de postular','orange');return;}
  var btn=document.querySelector('#modal-cot .btn-postular');
  function setBtn(txt){if(btn){btn.disabled=!!txt;btn.textContent=txt||'+ Postular en Mercado Público';}}
  setBtn('Verificando sesión MP...');
  var cookies=await getMpCookiesFromExtension();
  if(!cookies||!cookies.sqlAuthCookie||!cookies.aspSession){
    toast('Sin sesión en Mercado Público. Inicia sesión en MP con la extensión activa.','red');
    setBtn('');return;
  }
  setBtn('Obteniendo token de seguridad...');
  var mpUrl='https://www.mercadopublico.cl/Portal/Modules/Menu/Menu.aspx';
  var recaptchaToken=await getRecaptchaToken(mpUrl);
  if(!recaptchaToken){
    toast('No se pudo obtener el token reCAPTCHA. Intenta nuevamente.','red');
    setBtn('');return;
  }
  setBtn('Enviando cotización...');
  var cotizacion={
    codigo:_licNow.codigo,
    municipalidad:_licNow.organismo||'',
    items:items,
    sql_auth_cookie:cookies.sqlAuthCookie,
    asp_session:cookies.aspSession,
    recaptcha_token:recaptchaToken
  };
  try{
    var r=await fetch('/api/extension/postular',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cotizacion)});
    var d=await r.json();
    if(d.ok){
      toast('✓ Cotización enviada a Mercado Público','green');
    }else{
      if(d.detalle)console.error('MP response:',d.detalle);
      toast(d.error||'Mercado Público rechazó la cotización','red');
    }
  }catch(e){
    toast('Error de conexión: '+e.message,'red');
  }finally{
    setBtn('');
  }
}
function agregarDocs(input){var files=Array.from(input.files);_cotDocs=_cotDocs.concat(files);document.getElementById('cot-docs-list').innerHTML=_cotDocs.map(function(f,i){return '<div style="display:flex;align-items:center;gap:0.5rem;padding:0.5rem 0;border-bottom:1px solid #e5e7eb"><span>📄</span><span style="flex:1;font-size:0.78rem">'+f.name+'</span><button onclick="_cotDocs.splice('+i+',1);agregarDocs({files:[]})" style="background:none;border:none;color:#dc2626;cursor:pointer">✕</button></div>';}).join('');}
function abrirCotizacionDesdeDetalle(){if(_licNow)abrirPostPanel(_licNow);}

// ── PANEL POSTULACIÓN UNIFICADO ──────────────────────────────────────────
var _postItems=[];
var _postDescuento=0;
function setPostDescuento(pct,btn){
  _postDescuento=pct;
  document.querySelectorAll('.post-desc-btn').forEach(function(b){b.style.background='var(--bg2)';b.style.color='var(--text3)';b.style.borderColor='var(--border)';});
  if(btn){btn.style.background='var(--blue)';btn.style.color='#fff';btn.style.borderColor='var(--blue)';}
  var ci=document.getElementById('post-desc-custom');if(ci)ci.value='';
  calcPostTotales();
  sugerirPreciosPost();
}
function setPostDescuentoCustom(inp){
  var v=parseInt(inp.value);
  if(v>0&&v<100){
    _postDescuento=v;
    document.querySelectorAll('.post-desc-btn').forEach(function(b){b.style.background='var(--bg2)';b.style.color='var(--text3)';b.style.borderColor='var(--border)';});
    inp.style.borderColor='var(--blue)';
    calcPostTotales();
    sugerirPreciosPost();
  }
}

var _postDocs=[];

async function abrirPostPanel(lic, itemsOverride){
  if(!lic)return;
  _licNow=lic;
  _postItems=[];
  _postDocs=[];
  document.getElementById('post-nombre').textContent=lic.nombre||'—';
  var meta=[lic.organismo||'—',lic.codigo||''];
  if(lic.cierre){var d=(new Date(lic.cierre)-new Date())/864e5;meta.push(d<0?'Cerrada':d<1?'Cierra hoy':'Cierra en '+Math.ceil(d)+'d');}
  document.getElementById('post-meta').textContent=meta.join(' · ');
  document.getElementById('post-ai-title').textContent='Cargando ítems...';
  document.getElementById('post-ai-sub').textContent='Consultando API de Mercado Público';
  document.getElementById('post-ai-btn').style.display='none';
  document.getElementById('post-panel').style.display='flex';
  document.getElementById('post-overlay').style.display='block';
  document.getElementById('post-items-list').innerHTML='';
  document.getElementById('post-docs-list').innerHTML='';
  var postPl=document.getElementById('post-plantilla-pdf');if(postPl)postPl.value=localStorage.getItem('pdf_plantilla')||'clasica';

  // Restaurar campos generales desde localStorage
  var saved=JSON.parse(localStorage.getItem('post_meta_'+lic.codigo)||'{}');
  var el=function(id){return document.getElementById(id);};
  if(el('post-nombre-cot'))el('post-nombre-cot').value=saved.nombre_cot||'';
  if(el('post-detalle'))el('post-detalle').value=saved.detalle||'';
  if(el('post-responsable'))el('post-responsable').value=saved.responsable||'Young';
  if(el('post-cotizador'))el('post-cotizador').value=saved.cotizador||'Young';
  if(el('post-despacho'))el('post-despacho').value=saved.despacho||0;
  // Fecha vigencia: default 30 días desde hoy si no hay guardado
  if(el('post-fvigencia')){
    if(saved.fvigencia){el('post-fvigencia').value=saved.fvigencia;}
    else{var fv=new Date();fv.setDate(fv.getDate()+30);el('post-fvigencia').value=fv.toISOString().split('T')[0];}
  }
  if(el('post-flimite'))el('post-flimite').value=saved.flimite||'';

  if(itemsOverride&&itemsOverride.length){
    _postItems=itemsOverride;
  }else{
    var baseItems=[];
    try{var rd=await fetch('/api/detalle/'+lic.codigo);var dd=await rd.json();baseItems=dd.items||[];}catch(e){}
    _postItems=baseItems.map(function(it,i){
      var stored=localStorage.getItem('post_item_'+lic.codigo+'_'+i);
      var pu=stored?parseInt(JSON.parse(stored).pu||0)||0:0;
      return{nombre:limpiarDescItem(it.descripcion||it.nombre||''),cantidad:parseInt(it.cantidad)||1,precio_unitario:pu,codigo_mp:it.codigo||''};
    });
    if(!_postItems.length)_postItems=[{nombre:'',cantidad:1,precio_unitario:0,codigo_mp:''}];
  }
  renderPostItems();
  var sinPrecio=_postItems.filter(function(it){return !it.precio_unitario;});
  if(sinPrecio.length===_postItems.length){
    document.getElementById('post-ai-title').textContent='Selecciona un % de descuento para sugerir precios';
    document.getElementById('post-ai-sub').textContent='Elige 30%, 35%, 40% o ingresa tu % personalizado';
    document.getElementById('post-ai-btn').style.display='none';
  }else{
    document.getElementById('post-ai-title').textContent='Precios cargados desde borrador';
    document.getElementById('post-ai-sub').textContent='Elige un % y presiona "↺ Regenerar" para nuevas sugerencias';
    document.getElementById('post-ai-btn').style.display='';
  }
}

function cerrarPostPanel(){
  document.getElementById('post-panel').style.display='none';
  document.getElementById('post-overlay').style.display='none';
}

function renderPostItems(){
  var list=document.getElementById('post-items-list');
  list.innerHTML='';
  var hdr=document.createElement('div');
  hdr.style.cssText='display:grid;grid-template-columns:1fr 52px 120px 24px;gap:.4rem;padding-bottom:.4rem;margin-bottom:.2rem;border-bottom:2px solid var(--border)';
  hdr.innerHTML='<span style="font-size:.6rem;font-weight:700;color:var(--text3);text-transform:uppercase;font-family:var(--mono)">Descripción</span><span style="font-size:.6rem;font-weight:700;color:var(--text3);text-transform:uppercase;font-family:var(--mono)">Cant.</span><span style="font-size:.6rem;font-weight:700;color:var(--text3);text-transform:uppercase;font-family:var(--mono)">Precio unit. ($)</span><span></span>';
  list.appendChild(hdr);
  _postItems.forEach(function(it,i){
    var row=document.createElement('div');
    row.style.cssText='display:grid;grid-template-columns:1fr 52px 120px 24px;gap:.4rem;align-items:center;padding:.38rem 0;border-bottom:1px solid var(--border)';
    var inp=function(type,val,ph,onin,extra){return'<input type="'+type+'" value="'+escHtml(String(val||''))+'" placeholder="'+(ph||'')+'" oninput="'+onin+'" style="padding:.32rem .45rem;border:1px solid var(--border);border-radius:6px;font-size:.73rem;font-family:inherit;background:var(--bg3);color:var(--text);width:100%;box-sizing:border-box'+(extra?';'+extra:'')+'">';};
    row.innerHTML=
      inp('text',it.nombre,'Descripción','_postItems['+i+'].nombre=this.value')+
      inp('number',it.cantidad||1,'','_postItems['+i+'].cantidad=parseInt(this.value)||1;calcPostTotales()')+
      inp('number',it.precio_unitario||'','0','_postItems['+i+'].precio_unitario=parseInt(this.value)||0;calcPostTotales();_autoGuardarPost()','text-align:right')+
      '<button onclick="_postItems.splice('+i+',1);renderPostItems()" style="background:none;border:none;color:var(--text3);cursor:pointer;font-size:.85rem;padding:0;line-height:1">✕</button>';
    list.appendChild(row);
  });
  calcPostTotales();
}

function _parseMonto(m){
  if(!m||m==='N/E'||m==='—')return 0;
  return parseInt(String(m).replace(/[^0-9]/g,''))||0;
}
function calcPostTotales(){
  var despachoEl=document.getElementById('post-despacho');
  var despacho=despachoEl?parseInt(despachoEl.value)||0:0;
  var neto=_postItems.reduce(function(s,it){return s+(it.cantidad||0)*(it.precio_unitario||0);},0)+despacho;
  var iva=Math.round(neto*.19);
  var total=neto+iva;
  document.getElementById('post-neto').textContent=fmtClp(neto);
  document.getElementById('post-iva').textContent=fmtClp(iva);
  document.getElementById('post-total').textContent=fmtClp(total);
  var warn=document.getElementById('post-budget-warn');
  var ok=document.getElementById('post-budget-ok');
  var monto=_parseMonto(_licNow?_licNow.monto:0);
  // El presupuesto (monto) ya incluye IVA → neto máximo = monto/1.19
  var topeTotal=_postDescuento>0?Math.round(monto*(1-_postDescuento/100)):monto;
  var topeNeto=Math.round(topeTotal/1.19);
  var topeEl=document.getElementById('post-desc-tope');
  if(topeEl)topeEl.textContent=monto>0&&_postDescuento>0?'→ neto máx. '+fmtClp(topeNeto)+' (total '+fmtClp(topeTotal)+')':'';
  if(monto>0){
    var netoMax=Math.round(monto/1.19);
    if(neto>netoMax){warn.style.display='block';warn.textContent='⚠ Neto '+fmtClp(neto)+' supera el neto máximo del presupuesto ('+fmtClp(netoMax)+'). Total con IVA superaría los '+fmtClp(monto)+'.';ok.style.display='none';}
    else if(_postDescuento>0&&neto>topeNeto){warn.style.display='block';warn.textContent='↑ Neto '+fmtClp(neto)+' sobre tope objetivo '+_postDescuento+'% desc. (neto '+fmtClp(topeNeto)+' / total '+fmtClp(topeTotal)+').';ok.style.display='none';}
    else if(_postDescuento>0){ok.style.display='block';ok.textContent='✓ Neto '+fmtClp(neto)+' dentro del tope. Total '+fmtClp(total)+' ≤ '+fmtClp(topeTotal)+' ('+_postDescuento+'% desc. sobre presupuesto '+fmtClp(monto)+').';warn.style.display='none';}
    else{warn.style.display='none';ok.style.display='none';}
  }else{warn.style.display='none';ok.style.display='none';}
}

function agregarItemPost(){_postItems.push({nombre:'',cantidad:1,precio_unitario:0,codigo_mp:''});renderPostItems();}

function _getPostMeta(){
  var g=function(id){var e=document.getElementById(id);return e?e.value:'';};
  return{nombre_cot:g('post-nombre-cot'),detalle:g('post-detalle'),intro:g('post-intro'),responsable:g('post-responsable'),cotizador:g('post-cotizador'),fvigencia:g('post-fvigencia'),flimite:g('post-flimite'),despacho:g('post-despacho')};
}

function _autoGuardarPost(){
  if(!_licNow)return;
  _postItems.forEach(function(it,i){localStorage.setItem('post_item_'+_licNow.codigo+'_'+i,JSON.stringify({pu:it.precio_unitario}));});
  localStorage.setItem('post_meta_'+_licNow.codigo,JSON.stringify(_getPostMeta()));
}

function guardarBorradorPost(){_autoGuardarPost();toast('Borrador guardado ✓','green');}

function agregarDocsPost(input){
  var files=Array.from(input.files||[]);
  _postDocs=_postDocs.concat(files);
  var list=document.getElementById('post-docs-list');
  if(!list)return;
  list.innerHTML=_postDocs.map(function(f,i){
    return '<div style="display:flex;align-items:center;justify-content:space-between;padding:.3rem .5rem;background:var(--bg3);border:1px solid var(--border);border-radius:6px;font-size:.68rem">'
      +'<span style="color:var(--text2)">📎 '+escHtml(f.name)+'</span>'
      +'<button onclick="_postDocs.splice('+i+',1);document.getElementById(\'post-file-input\').value=\'\';agregarDocsPost({files:[]});renderDocsList()" style="background:none;border:none;color:var(--text3);cursor:pointer;font-size:.8rem">✕</button>'
      +'</div>';
  }).join('');
  input.value='';
}

async function sugerirPreciosPost(){
  if(!_licNow||!_postItems.length)return;
  document.getElementById('post-ai-title').textContent='Analizando con IA...';
  document.getElementById('post-ai-sub').textContent='Buscando precios en el catálogo y licitaciones anteriores';
  var btn=document.getElementById('post-ai-btn');
  btn.disabled=true;btn.style.display='';
  try{
    var payload={codigo:_licNow.codigo,items:_postItems.map(function(it){return{nombre:it.nombre,cantidad:it.cantidad};}),licitacion:{nombre:_licNow.nombre,organismo:_licNow.organismo,descripcion:''},monto:_licNow.monto||'',descuento:_postDescuento};
    var r=await fetch('/api/precios/sugerir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    var d=await r.json();
    var sug=d.sugerencias||[];var aplicados=0;
    sug.forEach(function(s){if(s.precio_unitario>0&&s.item_idx>=0&&s.item_idx<_postItems.length){_postItems[s.item_idx].precio_unitario=s.precio_unitario;aplicados++;}});
    renderPostItems();_autoGuardarPost();
    document.getElementById('post-ai-title').textContent=aplicados+' precio'+(aplicados!==1?'s':'')+' sugerido'+(aplicados!==1?'s':'')+' por IA';
    document.getElementById('post-ai-sub').textContent='Basado en el catálogo. Ajústalos si lo necesitas.';
  }catch(e){
    document.getElementById('post-ai-title').textContent='No se pudieron obtener sugerencias';
    document.getElementById('post-ai-sub').textContent='Ingresa los precios manualmente';
  }finally{btn.disabled=false;}
}

async function generarPDFPost(){
  if(!_licNow)return;
  _autoGuardarPost();
  var meta=_getPostMeta();
  var despacho=parseInt(meta.despacho)||0;
  try{
    var payload={
      codigo:_licNow.codigo,
      municipalidad:_licNow.organismo||'',
      descripcion:'',
      intro:meta.intro||'',
      items:_postItems.filter(function(it){return it.nombre.trim();}),
      ubicacion:_licNow.region||'',
      nombre_cotizacion:meta.nombre_cot,
      detalle:meta.detalle,
      responsable:meta.responsable,
      cotizador:meta.cotizador,
      fecha_vigencia:meta.fvigencia,
      fecha_limite:meta.flimite,
      despacho:despacho,
      plantilla:localStorage.getItem('pdf_plantilla')||'clasica'
    };
    var r=await fetch('/api/cotizacion-pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!r.ok){toast('Error generando PDF','red');return;}
    var blob=await r.blob();var url=URL.createObjectURL(blob);
    var a=document.createElement('a');a.href=url;a.download='cotizacion-'+_licNow.codigo+'.pdf';a.click();URL.revokeObjectURL(url);
    toast('PDF descargado ✓','green');
  }catch(e){toast('Error generando PDF: '+e.message,'red');}
}

async function postularEnMP(){
  if(!_licNow)return;
  var sinPrecio=_postItems.filter(function(it){return !it.precio_unitario;});
  if(sinPrecio.length){toast('Ingresa precios para todos los ítems','orange');return;}
  var meta=_getPostMeta();
  if(!meta.detalle.trim()){toast('El detalle de cotización es obligatorio','orange');document.getElementById('post-detalle').focus();return;}
  if(!meta.fvigencia){toast('La fecha de vigencia es obligatoria','orange');document.getElementById('post-fvigencia').focus();return;}
  _autoGuardarPost();
  var b1=document.getElementById('post-btn-mp'),b2=document.getElementById('post-btn-all');
  function setBtn(txt){if(b1){b1.disabled=!!txt;b1.textContent=txt||'⚡ Solo MP';}if(b2)b2.disabled=!!txt;}
  setBtn('Verificando sesión...');
  var cookies=await getMpCookiesFromExtension();
  if(!cookies||!cookies.sqlAuthCookie||!cookies.aspSession){toast('Sin sesión en Mercado Público. Inicia sesión en MP con la extensión activa.','red');setBtn('');return;}
  setBtn('Obteniendo reCAPTCHA...');
  var recaptcha=await getRecaptchaToken('https://www.mercadopublico.cl/Portal/Modules/Menu/Menu.aspx');
  if(!recaptcha){toast('No se pudo obtener el token de seguridad. Intenta nuevamente.','red');setBtn('');return;}
  setBtn('Enviando a MP...');
  try{
    var r=await fetch('/api/extension/postular',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({codigo:_licNow.codigo,municipalidad:_licNow.organismo||'',items:_postItems,sql_auth_cookie:cookies.sqlAuthCookie,asp_session:cookies.aspSession,recaptcha_token:recaptcha})});
    var d=await r.json();
    if(d.ok){
      toast('✓ Cotización enviada a Mercado Público','green');
      await setMiEstado(_licNow.codigo,'postulado');
      renderLics();renderDashLics();
    }else{
      if(d.detalle)console.error('MP response:',d.detalle);
      toast(d.error||'MP rechazó la cotización','red');
    }
  }catch(e){toast('Error de conexión: '+e.message,'red');}
  finally{setBtn('');}
}

async function postularCompleto(){
  await postularEnMP();
  await generarPDFPost();
}

// ── MODAL PDF ────────────────────────────────────────────────────────────
var _pdfItems=[];

async function descargarPDF(){
  if(!_licNow){toast('Abre una licitación primero','orange');return;}
  // Cargar ítems base desde la API
  var baseItems=_cotItems||[];
  if(!baseItems.length){
    try{var rd=await fetch('/api/detalle/'+_licNow.codigo);var dd=await rd.json();baseItems=dd.items||[];}catch(e){}
  }
  // Pre-llenar con precios guardados en localStorage
  _pdfItems=baseItems.map(function(it,i){
    var stored=localStorage.getItem('cot_item_'+_licNow.codigo+'_'+i);
    var pu=stored?parseInt(JSON.parse(stored).precio||0)||0:0;
    var nom=limpiarDescItem(it.descripcion||it.nombre||'');
    return{nombre:nom,cantidad:parseInt(it.cantidad)||1,precio_unitario:pu};
  });
  if(!_pdfItems.length) _pdfItems=[{nombre:'',cantidad:1,precio_unitario:0}];
  // Rellenar campos generales (base desde API)
  document.getElementById('pdf-titulo').textContent=_licNow.nombre||'';
  document.getElementById('pdf-municipalidad').value=_licNow.organismo||'';
  document.getElementById('pdf-descripcion').value=_licDetDesc||_licNow.nombre||'';
  document.getElementById('pdf-ubicacion').value=_licNow.region||'';
  renderPdfItems();
  // Si hay borrador guardado, sobreescribir con esos datos
  cargarBorradorPDF();
  var pdfPl=document.getElementById('pdf-modal-plantilla');if(pdfPl)pdfPl.value=localStorage.getItem('pdf_plantilla')||'clasica';
  document.getElementById('modal-pdf').style.display='flex';
}

function cerrarModalPDF(){document.getElementById('modal-pdf').style.display='none';}

function _pdfDraftKey(){return _licNow?'pdf_draft_'+_licNow.codigo:null;}

function guardarBorradorPDF(){
  var key=_pdfDraftKey();if(!key)return;
  var draft={
    municipalidad:document.getElementById('pdf-municipalidad').value,
    descripcion:document.getElementById('pdf-descripcion').value,
    ubicacion:document.getElementById('pdf-ubicacion').value,
    items:_pdfItems
  };
  localStorage.setItem(key,JSON.stringify(draft));
  toast('Borrador guardado ✓','green');
}

function cargarBorradorPDF(){
  var key=_pdfDraftKey();if(!key)return false;
  var raw=localStorage.getItem(key);if(!raw)return false;
  try{
    var draft=JSON.parse(raw);
    document.getElementById('pdf-municipalidad').value=draft.municipalidad||'';
    document.getElementById('pdf-descripcion').value=draft.descripcion||'';
    document.getElementById('pdf-ubicacion').value=draft.ubicacion||'';
    if(draft.items&&draft.items.length){_pdfItems=draft.items;renderPdfItems();}
    return true;
  }catch(e){return false;}
}

function renderPdfItems(){
  var list=document.getElementById('pdf-items-list');
  list.innerHTML='';
  _pdfItems.forEach(function(it,i){
    var row=document.createElement('div');
    row.className='pdf-item-row';
    var total=it.cantidad*it.precio_unitario;
    row.innerHTML='<input type="text" class="pdf-item-nombre" placeholder="Descripción del producto" value="'+escHtml(it.nombre||'')+'" oninput="_pdfItems['+i+'].nombre=this.value;buscarAutocompletePrecio(this,'+i+')">'+
      '<input type="number" class="pdf-item-cant" min="1" value="'+(it.cantidad||1)+'" oninput="_pdfItems['+i+'].cantidad=parseInt(this.value)||1;calcPdfTotales()">'+
      '<input type="number" class="pdf-item-pu" min="0" value="'+(it.precio_unitario||0)+'" oninput="_pdfItems['+i+'].precio_unitario=parseInt(this.value)||0;calcPdfTotales()">'+
      '<div class="pdf-item-total">'+fmtClp(total)+'</div>'+
      '<button class="pdf-item-del" onclick="eliminarItemPDF('+i+')">✕</button>';
    list.appendChild(row);
  });
  calcPdfTotales();
}

function agregarItemPDF(){
  _pdfItems.push({nombre:'',cantidad:1,precio_unitario:0});
  renderPdfItems();
  var rows=document.querySelectorAll('.pdf-item-nombre');
  if(rows.length) rows[rows.length-1].focus();
}

function eliminarItemPDF(i){
  _pdfItems.splice(i,1);
  renderPdfItems();
}

function calcPdfTotales(){
  var neto=_pdfItems.reduce(function(s,it){return s+(it.cantidad||0)*(it.precio_unitario||0);},0);
  var iva=Math.round(neto*0.19);
  document.getElementById('pdf-neto').textContent=fmtClp(neto);
  document.getElementById('pdf-iva').textContent=fmtClp(iva);
  document.getElementById('pdf-total').textContent=fmtClp(neto+iva);
  // Actualizar totales de cada fila
  var totals=document.querySelectorAll('.pdf-item-total');
  _pdfItems.forEach(function(it,i){if(totals[i])totals[i].textContent=fmtClp((it.cantidad||0)*(it.precio_unitario||0));});
}

function fmtClp(n){return'$ '+Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.');}
function escHtml(s){return s.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;');}

function limpiarDescItem(desc){
  if(!desc)return'';
  // Quitar texto en asteriscos tipo ***IMPORTANTE***
  var s=desc.replace(/\*{1,3}[^*]+\*{1,3}/g,'').trim();
  // Cortar en frases administrativas (todo lo que sigue no es el producto)
  var cortes=[
    /\s+seg[uú]n\s+(el\s+)?detalle/i,
    /\s+de\s+acuerdo\s+(al|a\s+lo\s+solicitado)/i,
    /\s+ver\s+(el\s+)?(detalle|archivo|doc)/i,
    /\s+leer\s+(el\s+)?archivo/i,
    /\s+segun\s+(el\s+)?archivo/i,
    /[.,\s]+adjunto[.,\s]/i,
    /[,.\s]+\bimportante\b/i,
    /[,.\s]+nota:/i,
    /[,.\s]+se\s+adjunta\b/i,
    /[,.\s]+dise[ñn]o\s+y\s+caracter/i,
    /[,.\s]+archivo\s+adjunto/i,
  ];
  for(var i=0;i<cortes.length;i++){
    var m=s.search(cortes[i]);
    if(m>5)s=s.substring(0,m);
  }
  // Limpiar puntuación al final
  return s.replace(/[.,;:\s*]+$/,'').trim();
}

async function generarPDFDesdeModal(){
  var municipalidad=document.getElementById('pdf-municipalidad').value.trim();
  var descripcion=document.getElementById('pdf-descripcion').value.trim();
  var ubicacion=document.getElementById('pdf-ubicacion').value.trim();
  if(!municipalidad){toast('Ingresa el destinatario','orange');return;}
  toast('Generando PDF...','blue');
  var payload={
    codigo:_licNow?_licNow.codigo||'':'',
    municipalidad:municipalidad,
    descripcion:descripcion,
    items:_pdfItems.filter(function(it){return it.nombre.trim();}),
    ubicacion:ubicacion,
    plantilla:localStorage.getItem('pdf_plantilla')||'clasica'
  };
  try{
    var r=await fetch('/api/cotizacion-pdf',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!r.ok){var errData=await r.json().catch(function(){return{};});toast('Error PDF: '+(errData.error||r.status),'red');return;}
    var blob=await r.blob();
    var url=URL.createObjectURL(blob);
    var a=document.createElement('a');a.href=url;a.download='Cotizacion.pdf';a.click();
    URL.revokeObjectURL(url);
    cerrarModalPDF();
    toast('PDF descargado ✓','green');
  }catch(e){toast('Error: '+e.message,'red');}
}
async function checkRedirect(){try{var r=await fetch('/api/redirect-codigo');var d=await r.json();if(d.codigo){setTimeout(function(){var l=allLics.find(function(x){return x.codigo===d.codigo;});if(l)abrirDetalle(d.codigo);else toast('Licitación no encontrada','orange');},2000);}}catch(e){}}

var _adjsList=[];var _biaPanelSelectedAdjs=[];var _biaPanelDetalle={};
var _plantillas={competencia:'Actúa como analista de inteligencia de negocios en mercado público. Analiza el documento y responde: 1. Perfil del Ganador: ¿Quién ganó y por qué? 2. Criterios Determinantes: ¿Dónde hubo mayor diferencia de puntaje? 3. Brechas: ¿Cuáles fueron los errores de los que perdieron? 4. Lección Aprendida: principal lección estratégica para ganar licitaciones similares.',estrategia:'Actúa como consultor experto en licitaciones públicas. Analiza las bases y entrega: 1. Tabla de Criterios de Evaluación con ponderación exacta (%). 2. Exigencias Críticas técnicas y comerciales. 3. Al menos 3 estrategias específicas para obtener el máximo puntaje.',checklist:'Actúa como auditor de cumplimiento en compras públicas. Elabora: 1. Checklist de documentos por categoría (Administrativos, Técnicos, Económicos). 2. Certificaciones y requisitos especiales. 3. Causales de inadmisibilidad exactas.'};

function abrirBiaIdx(i,ev){if(ev)ev.stopPropagation();toggleBiaAdj(_adjsList[i]||{},i);}
function toggleBiaAdj(adj,i){
  var idx=_biaPanelSelectedAdjs.findIndex(function(a){return a.url===adj.url;});
  if(idx>=0){
    _biaPanelSelectedAdjs.splice(idx,1);
  }else{
    _biaPanelSelectedAdjs.push(adj);
    _biaPreviewIdx=_biaPanelSelectedAdjs.length-1;
    mostrarBiaPreview(_biaPreviewIdx);
  }
  // Actualizar botones en lista de adjuntos
  document.querySelectorAll('.adj-bia-btn').forEach(function(btn,bi){
    var sel=_biaPanelSelectedAdjs.some(function(a){return a.url===(_adjsList[bi]||{}).url;});
    btn.style.background=sel?'var(--blue)':'var(--green-bg)';
    btn.style.color=sel?'#fff':'var(--green)';
    btn.style.borderColor=sel?'var(--blue)':'#a7f3d0';
    btn.textContent=sel?'✓ IA':'IA';
  });
  renderBiaSelectedChips();
  abrirBiaPanel();
}

var _biaPreviewIdx=0;

function mostrarBiaPreview(i){
  _biaPreviewIdx=i;
  var adj=_biaPanelSelectedAdjs[i];if(!adj)return;
  var iframe=document.getElementById('bia-iframe');
  var noPdf=document.getElementById('bia-no-pdf');
  var pl=document.getElementById('bia-pdf-link');if(pl)pl.href=adj.url||'#';
  var pn=document.getElementById('bia-pdf-nombre');if(pn)pn.textContent=adj.nombre||'Sin archivo';
  var nombre=(adj.nombre||'').toLowerCase();
  var esPdf=nombre.endsWith('.pdf');
  var esImg=/\.(jpe?g|png|gif|webp)$/.test(nombre);
  var esDoc=/\.(docx?|xlsx?|csv|txt)$/.test(nombre);

  // Ocultar todo primero
  if(iframe){iframe.style.display='none';iframe.src='';}
  if(noPdf)noPdf.style.display='none';
  var previewImg=document.getElementById('bia-preview-img');
  var previewTxt=document.getElementById('bia-preview-txt');
  if(previewImg){previewImg.style.display='none';previewImg.src='';}
  if(previewTxt){previewTxt.style.display='none';previewTxt.textContent='';}

  if(esPdf){
    if(iframe){iframe.style.display='block';iframe.src='/api/pdf-proxy?url='+encodeURIComponent(adj.url);}
  } else if(esImg||esDoc){
    // Pedir preview al backend
    var previewZona=document.getElementById('bia-no-pdf');
    if(previewZona){
      previewZona.style.display='flex';
      previewZona.innerHTML='<div class="spinner"></div>';
    }
    fetch('/api/adjunto-preview?url='+encodeURIComponent(adj.url))
      .then(function(r){return r.json();})
      .then(function(d){
        if(!previewZona)return;
        if(d.tipo==='imagen'){
          previewZona.innerHTML='<img src="data:'+d.media_type+';base64,'+d.data+'" style="max-width:100%;max-height:100%;object-fit:contain;border-radius:4px">';
        } else if(d.tipo==='texto'){
          previewZona.innerHTML='<div style="width:100%;height:100%;overflow-y:auto;text-align:left;padding:.75rem">'
            +'<pre style="font-size:.7rem;color:var(--text2);white-space:pre-wrap;word-break:break-word;margin:0">'+_escHtml(d.texto)+'</pre></div>';
        } else if(d.error){
          previewZona.innerHTML='<div style="font-size:.75rem;color:var(--red)">'+_escHtml(d.error)+'</div>';
        } else {
          previewZona.innerHTML='<div style="font-size:.75rem;color:var(--text3)">Sin vista previa</div>';
        }
      })
      .catch(function(){
        if(previewZona)previewZona.innerHTML='<div style="font-size:.75rem;color:var(--text3)">Sin vista previa</div>';
      });
  } else {
    if(noPdf){noPdf.style.display='flex';noPdf.innerHTML='<div style="font-size:2rem">📄</div><div style="font-size:.78rem">Selecciona un adjunto con IA</div>';}
  }
  renderBiaSelectedChips();
}

function _escHtml(s){
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function renderBiaSelectedChips(){
  var el=document.getElementById('bia-selected-chips');if(!el)return;
  if(!_biaPanelSelectedAdjs.length){el.innerHTML='<span style="font-size:.65rem;color:var(--text3)">Sin archivos seleccionados</span>';return;}
  el.innerHTML=_biaPanelSelectedAdjs.map(function(a,i){
    var nom=a.nombre||'Archivo';if(nom.length>22)nom=nom.substring(0,20)+'…';
    var activo=i===_biaPreviewIdx;
    var bg=activo?'var(--blue)':'var(--blue-bg)';
    var col=activo?'#fff':'var(--blue)';
    var border=activo?'var(--blue)':'#bfdbfe';
    return '<span style="display:inline-flex;align-items:center;gap:0;border-radius:5px;border:1px solid '+border+';overflow:hidden;font-size:.65rem">'+
      '<span style="display:inline-flex;align-items:center;gap:.25rem;background:'+bg+';color:'+col+';padding:.2rem .5rem;cursor:pointer" onclick="mostrarBiaPreview('+i+')">📄 '+nom+'</span>'+
      '<span style="background:'+bg+';color:'+col+';padding:.2rem .4rem;cursor:pointer;border-left:1px solid rgba(255,255,255,0.3);opacity:.8" onclick="quitarBiaAdj('+i+')">×</span>'+
    '</span>';
  }).join('');
}

function quitarBiaAdj(i){
  _biaPanelSelectedAdjs.splice(i,1);
  if(_biaPreviewIdx>=_biaPanelSelectedAdjs.length)_biaPreviewIdx=Math.max(0,_biaPanelSelectedAdjs.length-1);
  if(_biaPanelSelectedAdjs.length)mostrarBiaPreview(_biaPreviewIdx);
  else{
    var iframe=document.getElementById('bia-iframe');var noPdf=document.getElementById('bia-no-pdf');
    if(iframe){iframe.style.display='none';iframe.src='';}
    if(noPdf){noPdf.style.display='flex';noPdf.innerHTML='<div style="font-size:2rem">📄</div><div style="font-size:.78rem">Selecciona un adjunto con IA</div>';}
  }
  renderBiaSelectedChips();
  document.querySelectorAll('.adj-bia-btn').forEach(function(btn,bi){
    var sel=_biaPanelSelectedAdjs.some(function(a){return a.url===(_adjsList[bi]||{}).url;});
    btn.style.background=sel?'var(--blue)':'var(--green-bg)';
    btn.style.color=sel?'#fff':'var(--green)';
    btn.style.borderColor=sel?'var(--blue)':'#a7f3d0';
    btn.textContent=sel?'✓ IA':'IA';
  });
}

function _biaHistKey(){return _licNow?'bia_chat_'+_licNow.codigo:null;}

function abrirBiaPanel(){
  var p=document.getElementById('bia-panel');if(p)p.style.display='flex';
  var o=document.getElementById('bia-overlay');if(o)o.style.display='block';
  if(_licNow&&!_biaPanelDetalle.descripcion){fetch('/api/detalle/'+_licNow.codigo).then(function(r){return r.json();}).then(function(d){_biaPanelDetalle=d;});}
  renderBiaSelectedChips();
  // Cargar historial guardado
  var chat=document.getElementById('bia-panel-chat');if(!chat)return;
  var key=_biaHistKey();
  var hist=key?JSON.parse(localStorage.getItem(key)||'[]'):[];
  if(hist.length){
    chat.innerHTML=hist.map(function(m){
      return m.role==='user'
        ?'<div class="bia-bubble-user"><div>'+m.content+'</div></div>'
        :'<div class="bia-bubble-bot"><div class="bia-avatar">B</div><div>'+parseMd(m.content)+'</div></div>';
    }).join('');
    chat.scrollTop=chat.scrollHeight;
  }
}

function cerrarBiaPanel(){
  var p=document.getElementById('bia-panel');if(p)p.style.display='none';
  var o=document.getElementById('bia-overlay');if(o)o.style.display='none';
  var pl=document.getElementById('bia-plantillas');if(pl)pl.style.display='none';
}

function limpiarBiaChat(){
  var key=_biaHistKey();if(key)localStorage.removeItem(key);
  var chat=document.getElementById('bia-panel-chat');
  if(chat)chat.innerHTML='<div style="text-align:center;color:var(--text3);font-size:.77rem;margin-top:1.5rem"><div style="font-size:1.5rem;margin-bottom:.4rem;color:var(--green)">✦</div><div style="font-weight:700;color:var(--text);margin-bottom:.2rem;font-family:var(--display)">¡Hola! Soy BIA</div><div>Tu asistente para licitaciones</div></div>';
  toast('Conversación borrada','orange');
}

function togglePlantillas(){var el=document.getElementById('bia-plantillas');if(el)el.style.display=el.style.display==='none'?'block':'none';}
function usarPlantilla(tipo){var i=document.getElementById('bia-panel-input');if(i)i.value=_plantillas[tipo]||'';var pl=document.getElementById('bia-plantillas');if(pl)pl.style.display='none';if(i)i.focus();}

function biaPanelPregunta(texto){
  var input=document.getElementById('bia-panel-input');
  var pregunta=texto||(input?input.value.trim():'');
  if(!pregunta)return;
  if(input&&!texto)input.value='';
  document.getElementById('bia-plantillas').style.display='none';
  var chat=document.getElementById('bia-panel-chat');if(!chat)return;
  chat.innerHTML+='<div class="bia-bubble-user"><div>'+pregunta+'</div></div>';
  chat.innerHTML+='<div class="bia-bubble-bot" id="bia-p-typing"><div class="bia-avatar">B</div><div style="color:var(--text3);font-size:.75rem;padding:.5rem">BIA está pensando...</div></div>';
  chat.scrollTop=chat.scrollHeight;
  var licit={codigo:_licNow?_licNow.codigo:'',nombre:_licNow?_licNow.nombre:'',organismo:_licNow?_licNow.organismo:'',monto:_licNow?_licNow.monto:'',cierre:_licNow?_licNow.cierre:'',region:_licNow?_licNow.region:'',descripcion:_biaPanelDetalle.descripcion||'',items:_biaPanelDetalle.items?_biaPanelDetalle.items.map(function(it){return it.nombre+': '+it.descripcion;}).join(' | '):''};
  var key=_biaHistKey();
  var hist=key?JSON.parse(localStorage.getItem(key)||'[]'):[];
  var histPayload=hist.slice(-16).map(function(m){return{role:m.role,content:m.content};});
  fetch('/api/bia',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pregunta:pregunta,adjunto_urls:_biaPanelSelectedAdjs.map(function(a){return a.url;}),licitacion:licit,history:histPayload})})
  .then(function(r){return r.json();})
  .then(function(d){
    var t=document.getElementById('bia-p-typing');if(t)t.remove();
    var resp=d.respuesta||'Sin respuesta';
    chat.innerHTML+='<div class="bia-bubble-bot"><div class="bia-avatar">B</div><div>'+resp+'</div></div>';
    var _lastB=chat.querySelector('.bia-bubble-bot:last-child');
    if(_lastB){var _ld=_lastB.lastElementChild;if(_ld)_ld.innerHTML=parseMd(_ld.textContent);}
    chat.scrollTop=chat.scrollHeight;
    // Guardar en historial
    if(key){
      hist.push({role:'user',content:pregunta});
      hist.push({role:'assistant',content:resp});
      if(hist.length>40)hist=hist.slice(-40);
      localStorage.setItem(key,JSON.stringify(hist));
    }
  })
  .catch(function(){var t=document.getElementById('bia-p-typing');if(t)t.remove();chat.innerHTML+='<div style="color:var(--red);font-size:.75rem;padding:.5rem">Error conectando con BIA.</div>';});
}
async function importarItemsDesdeBia(){
  if(!_licNow){toast('Abre una licitación primero','orange');return;}
  var btn=document.getElementById('bia-importar-btn');
  if(btn){btn.disabled=true;btn.textContent='⏳ Analizando exhaustivamente...';}
  toast('Analizando documentos a fondo, puede tardar un minuto...','blue');
  var licit={
    codigo:_licNow.codigo,
    nombre:_licNow.nombre,
    organismo:_licNow.organismo,
    monto:_licNow.monto,
    items:_biaPanelDetalle&&_biaPanelDetalle.items?_biaPanelDetalle.items.map(function(it){return it.nombre+': '+(it.descripcion||'');}).join(' | '):''
  };
  try{
    var r=await fetch('/api/bia/items',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({adjunto_urls:_biaPanelSelectedAdjs.map(function(a){return a.url;}),licitacion:licit})});
    if(!r.ok){toast('Error del servidor: '+r.status,'red');return;}
    var d=await r.json();
    if(d.error){toast('Error BIA: '+d.error,'red');return;}
    var items=d.items||[];
    if(!Array.isArray(items)||!items.length){toast('No se encontraron ítems en los adjuntos','orange');return;}
    var itemsParaPanel=items.map(function(it){
      return{nombre:String(it.nombre||'').trim(),cantidad:parseInt(it.cantidad)||1,precio_unitario:0,codigo_mp:''};
    });
    cerrarBiaPanel();
    await abrirPostPanel(_licNow,itemsParaPanel);
    toast(items.length+' ítem'+(items.length!==1?'s':'')+' importado'+(items.length!==1?'s':'')+' al panel ✓','green');
  }catch(e){
    toast('Error: '+e.message,'red');
  }finally{
    if(btn){btn.disabled=false;btn.textContent='📋 Importar ítems al panel de postulación';}
  }
}

async function mostrarItemsYMedidasBia(){
  if(!_licNow){toast('Abre una licitación primero','orange');return;}
  var btn=document.getElementById('bia-medidas-btn');
  if(btn){btn.disabled=true;btn.textContent='⏳ Analizando exhaustivamente...';}
  toast('Buscando ítems y medidas a fondo, puede tardar un minuto...','blue');
  var licit={
    codigo:_licNow.codigo,
    nombre:_licNow.nombre,
    organismo:_licNow.organismo,
    monto:_licNow.monto,
    items:_biaPanelDetalle&&_biaPanelDetalle.items?_biaPanelDetalle.items.map(function(it){return it.nombre+': '+(it.descripcion||'');}).join(' | '):''
  };
  var chat=document.getElementById('bia-panel-chat');
  try{
    var r=await fetch('/api/bia/items',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({adjunto_urls:_biaPanelSelectedAdjs.map(function(a){return a.url;}),licitacion:licit})});
    if(!r.ok){toast('Error del servidor: '+r.status,'red');return;}
    var d=await r.json();
    if(d.error){toast('Error BIA: '+d.error,'red');return;}
    var items=d.items||[];
    if(!Array.isArray(items)||!items.length){toast('No se encontraron ítems en los adjuntos','orange');return;}
    var lista=items.map(function(it){return String(it.nombre||'').trim();}).join('\n');
    if(chat){
      chat.innerHTML+='<div class="bia-bubble-bot"><div class="bia-avatar">B</div><div>'+parseMd(lista)+'</div></div>';
      chat.scrollTop=chat.scrollHeight;
    }
    toast(items.length+' ítem'+(items.length!==1?'s':'')+' encontrado'+(items.length!==1?'s':''),'green');
  }catch(e){
    toast('Error: '+e.message,'red');
  }finally{
    if(btn){btn.disabled=false;btn.textContent='📏 Ítems y medidas (descripción)';}
  }
}

function switchDetPane(pane,el){
  document.querySelectorAll('.det-pane').forEach(function(p){p.classList.remove('active');});
  document.querySelectorAll('.dsn-item').forEach(function(i){i.classList.remove('active');});
  var dpEl=document.getElementById('dpane-'+pane);if(dpEl)dpEl.classList.add('active');
  if(el&&el.classList&&el.classList.contains('dsn-item'))el.classList.add('active');
  if(pane==='analisis')renderAnalisisTab();
  if(pane==='similares')renderHistTab();
}
function switchTab(tab,btn){var pane=document.getElementById('pane-'+tab);if(pane)pane.classList.add('active');}
function renderAnalisisTab(){if(!_licNow)return;var montos=allLics.filter(function(l){return l.organismo===_licNow.organismo;}).map(function(l){return parseMonto(l.monto);}).filter(function(m){return m>0;});if(montos.length){var mn=Math.min.apply(null,montos),mx=Math.max.apply(null,montos),av=Math.round(montos.reduce(function(a,b){return a+b;},0)/montos.length);document.getElementById('an-min').textContent=fmtMonto(mn);document.getElementById('an-avg').textContent=fmtMonto(av);document.getElementById('an-max').textContent=fmtMonto(mx);}else{['an-min','an-avg','an-max'].forEach(function(id){var el=document.getElementById(id);if(el)el.textContent='Sin datos';});}var org=allLics.filter(function(l){return l.organismo===_licNow.organismo&&l.codigo!==_licNow.codigo;}).slice(0,5);var oEl=document.getElementById('an-org-lista');if(oEl)oEl.innerHTML=org.length?'<div class="ll">'+org.map(lic).join('')+'</div>':'<div style="padding:1.5rem;text-align:center;color:var(--text3);font-size:.75rem">Sin otras licitaciones</div>';if(_licNow&&!_biaPanelDetalle.descripcion){fetch('/api/detalle/'+_licNow.codigo).then(function(r){return r.json();}).then(function(d){_biaPanelDetalle=d;});}}
function renderHistTab(){if(!_licNow)return;var words=(_licNow.nombre||'').toLowerCase().split(' ').filter(function(w){return w.length>4;});var sim=allLics.filter(function(l){if(l.codigo===_licNow.codigo)return false;return l.organismo===_licNow.organismo||words.some(function(w){return(l.nombre||'').toLowerCase().includes(w);});}).slice(0,20);var el=document.getElementById('hist-lista');if(el)el.innerHTML=sim.length?'<div class="ll">'+sim.map(lic).join('')+'</div>':empty('Sin licitaciones similares');}

async function cargarKW(){try{var r=await fetch('/api/keywords');var d=await r.json();_kwIncluir=d.palabras_clave||[];_kwExcluir=d.palabras_excluir||[];renderKW();var dkw=document.getElementById('dash-kw-count');if(dkw){var kn=_kwIncluir.length;dkw.textContent=kn+' keyword'+(kn!==1?'s':'')+' activa'+(kn!==1?'s':'');}}catch(e){}}

function parseMd(s){
if(!s)return s;
s=s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
s=s.replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
s=s.replace(/\*(.+?)\*/g,'<em>$1</em>');
s=s.replace(/^#{1,3} (.+)$/gm,'<b>$1</b>');
s=s.replace(/^[\-\*] (.+)$/gm,'• $1');
s=s.replace(/\n/g,'<br>');
return s;
}

// ── ROLES Y PERMISOS ────────────────────────────────────────────────────────

async function cargarUsuario(){
  try{
    var r=await fetch('/api/me');
    if(r.status===401){location.href='/';return;}
    var d=await r.json();
    if(!d.rol){location.href='/';return;}
    ROL=d.rol;NOMBRE_USER=d.nombre||d.email||'';
    var av=document.getElementById('sb-avatar');
    if(av&&NOMBRE_USER)av.textContent=NOMBRE_USER[0].toUpperCase();
    if(av)av.title='Cerrar sesión ('+NOMBRE_USER+')';
    var tbAv=document.getElementById('tb-avatar');
    if(tbAv&&NOMBRE_USER){tbAv.textContent=NOMBRE_USER[0].toUpperCase();tbAv.title='Cerrar sesión ('+NOMBRE_USER+')';}
    var hora=new Date().getHours();
    var saludo=hora<12?'Buenos días':hora<19?'Buenas tardes':'Buenas noches';
    var nombre=NOMBRE_USER.split(' ')[0]||NOMBRE_USER;
    var saludoEl=document.getElementById('dash-saludo');
    if(saludoEl)saludoEl.textContent=saludo+', '+nombre;
    var fechaEl=document.getElementById('dash-fecha');
    if(fechaEl){var now=new Date();var dias=['Domingo','Lunes','Martes','Miércoles','Jueves','Viernes','Sábado'];var meses=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];fechaEl.textContent=dias[now.getDay()]+', '+now.getDate()+' de '+meses[now.getMonth()]+' '+now.getFullYear();}
    aplicarPermisos(ROL);
  }catch(e){}
}

function aplicarPermisos(rol){
  var PERMITIDO={
    admin:['nav-licitaciones','nav-nuevas','nav-cierres','nav-alertas','nav-calendario','nav-gestion','nav-precios','nav-inteligencia','nav-keywords','nav-estado','nav-admin'],
    socio:['nav-licitaciones','nav-nuevas','nav-cierres','nav-alertas','nav-calendario','nav-gestion','nav-precios','nav-inteligencia'],
    operaciones:['nav-licitaciones','nav-nuevas','nav-cierres','nav-calendario','nav-gestion'],
    readonly:['nav-licitaciones','nav-nuevas','nav-cierres']
  };
  var permitido=PERMITIDO[rol]||PERMITIDO.readonly;
  document.querySelectorAll('.sb-btn[id^="nav-"]').forEach(function(btn){
    btn.style.display=permitido.includes(btn.id)?'':'none';
  });
  // BIA solo para admin
  var fab=document.getElementById('bia-fab');
  if(fab)fab.style.display=(rol==='admin'||rol==='socio')?'':'none';
  // Botón BIA en detalle solo para admin
  var biaBtn=document.querySelector('.btn.g[onclick="abrirBiaPanel()"]');
}

// ── LISTADO DE PRECIOS ───────────────────────────────────────────────────────

var _preciosCatalogo=[];var _preciosExtraccion=[];var _preciosFiltro='';

async function renderPrecios(){
  var tabla=document.getElementById('precios-tabla');
  var toolbar=document.getElementById('precios-toolbar');
  if(!tabla)return;
  tabla.innerHTML='<div style="padding:2rem;text-align:center"><div class="spinner"></div></div>';
  try{
    var r=await fetch('/api/precios');
    var d=await r.json();
    _preciosCatalogo=d||[];
    if(toolbar)toolbar.style.display=_preciosCatalogo.length?'flex':'none';
    document.getElementById('precios-extraccion').style.display='none';
    renderTablaPrecios();
  }catch(e){tabla.innerHTML='<div style="color:var(--red);font-size:.75rem;padding:1rem">Error cargando catálogo</div>';}
}

function renderTablaPrecios(){
  var tabla=document.getElementById('precios-tabla');if(!tabla)return;
  var q=_preciosFiltro.toLowerCase();
  var filtrados=_preciosCatalogo.filter(function(p){return !q||p.producto.toLowerCase().includes(q)||(p.proveedor||'').toLowerCase().includes(q);});
  var cnt=document.getElementById('precios-count');
  if(cnt)cnt.textContent=filtrados.length+' producto'+(filtrados.length!==1?'s':'');
  if(!filtrados.length){tabla.innerHTML='<div style="padding:2rem;text-align:center;color:var(--text3);font-size:.78rem)">'+(q?'Sin resultados para "'+q+'"':'El catálogo está vacío — importa una orden de compra')+'</div>';return;}
  tabla.innerHTML='<div class="precios-ext-hdr"><span>Producto</span><span style="text-align:right">Precio Unit.</span><span style="text-align:center">Unidad</span><span>Proveedor</span><span></span></div>'+
    filtrados.map(function(p){
      return '<div class="precios-row">'+
        '<div class="precios-row-prod">'+escHtml(p.producto)+'</div>'+
        '<div class="precios-row-precio">'+fmtClp(p.precio_unitario)+'</div>'+
        '<div class="precios-row-un">'+(p.unidad||'UN')+'</div>'+
        '<div class="precios-row-prov">'+(p.proveedor||'—')+'</div>'+
        '<button class="precios-del" onclick="eliminarPrecio('+p.id+')">✕</button>'+
      '</div>';
    }).join('');
}

function filtrarPrecios(){
  _preciosFiltro=document.getElementById('precios-search').value||'';
  renderTablaPrecios();
}

async function eliminarPrecio(id){
  if(!confirm('¿Eliminar este producto del catálogo?'))return;
  await fetch('/api/precios/'+id,{method:'DELETE'});
  _preciosCatalogo=_preciosCatalogo.filter(function(p){return p.id!==id;});
  renderTablaPrecios();
  var toolbar=document.getElementById('precios-toolbar');
  if(toolbar)toolbar.style.display=_preciosCatalogo.length?'flex':'none';
  toast('Producto eliminado','orange');
}

async function subirOrdenesCompra(files){
  if(!files||!files.length)return;
  var total=files.length;
  var todos=[];
  for(var fi=0;fi<total;fi++){
    var file=files[fi];
    toast('Extrayendo precios de '+file.name+'...','blue');
    var fd=new FormData();fd.append('file',file);
    try{
      var r=await fetch('/api/precios/extraer',{method:'POST',body:fd});
      var d=await r.json();
      if(d.items&&d.items.length){
        d.items.forEach(function(it){it._fuente=file.name;});
        todos=todos.concat(d.items);
      }else{toast('Sin precios encontrados en '+file.name,'orange');}
    }catch(e){toast('Error procesando '+file.name,'red');}
  }
  document.getElementById('precio-file-input').value='';
  if(!todos.length){toast('No se extrajeron precios','orange');return;}
  _preciosExtraccion=todos;
  renderExtraccionPrecios();
}

function renderExtraccionPrecios(){
  var sec=document.getElementById('precios-extraccion');
  var lista=document.getElementById('precios-ext-lista');
  var titulo=document.getElementById('precios-ext-titulo');
  if(!sec||!lista)return;
  if(titulo)titulo.textContent=_preciosExtraccion.length+' productos extraídos — revisa y edita antes de guardar';
  lista.innerHTML='<div class="precios-ext-hdr"><span>Producto</span><span>Precio Unit.</span><span>Unidad</span><span>Proveedor</span></div>'+
    _preciosExtraccion.map(function(it,i){
      return '<div class="precios-ext-row">'+
        '<input type="text" value="'+escHtml(it.producto||'')+'" oninput="_preciosExtraccion['+i+'].producto=this.value" placeholder="Nombre producto">'+
        '<input type="number" value="'+(it.precio_unitario||0)+'" oninput="_preciosExtraccion['+i+'].precio_unitario=parseInt(this.value)||0" style="text-align:right" placeholder="0">'+
        '<input type="text" value="'+escHtml(it.unidad||'UN')+'" oninput="_preciosExtraccion['+i+'].unidad=this.value" placeholder="UN" style="text-align:center">'+
        '<input type="text" value="'+escHtml(it.proveedor||'')+'" oninput="_preciosExtraccion['+i+'].proveedor=this.value" placeholder="Proveedor">'+
      '</div>';
    }).join('');
  sec.style.display='block';
}

function cancelarExtraccion(){
  _preciosExtraccion=[];
  document.getElementById('precios-extraccion').style.display='none';
}

async function guardarPreciosExtraidos(){
  var validos=_preciosExtraccion.filter(function(it){return it.producto&&it.producto.trim()&&it.precio_unitario>0;});
  if(!validos.length){toast('No hay productos válidos para guardar','orange');return;}
  try{
    var r=await fetch('/api/precios',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items:validos})});
    var d=await r.json();
    if(d.ok){
      toast(validos.length+' productos guardados ✓','green');
      cancelarExtraccion();
      renderPrecios();
    }else{toast(d.error||'Error guardando','red');}
  }catch(e){toast('Error de conexión','red');}
}

// ── SUGERENCIA DE PRECIOS CON IA ─────────────────────────────────────────────
var _pdfSugerencias=[];

async function sugerirPreciosIA(){
  if(!_licNow){toast('Abre una licitación primero','orange');return;}
  if(!_pdfItems.length){toast('Agrega ítems primero','orange');return;}
  var btn=document.getElementById('btn-sugerir-ia');
  var panel=document.getElementById('pdf-sugerencias');
  var titulo=document.getElementById('pdf-sug-titulo');
  var lista=document.getElementById('pdf-sug-lista');
  var footer=document.getElementById('pdf-sug-footer');
  if(btn){btn.disabled=true;btn.textContent='Analizando...';}
  if(panel)panel.style.display='block';
  if(titulo)titulo.textContent='Analizando especificaciones y catálogo...';
  if(lista)lista.innerHTML='<div style="padding:1rem;text-align:center"><div class="spinner" style="display:inline-block"></div><div style="font-size:.72rem;color:var(--text3);margin-top:.5rem">Leyendo archivos adjuntos y buscando precios…</div></div>';
  if(footer)footer.style.display='none';
  try{
    var payload={
      codigo:_licNow.codigo,
      items:_pdfItems.map(function(it){return{nombre:it.nombre,cantidad:it.cantidad};}),
      licitacion:{nombre:_licNow.nombre,organismo:_licNow.organismo,descripcion:_licDetDesc||''}
    };
    var r=await fetch('/api/precios/sugerir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    var d=await r.json();
    if(d.error){toast('Error: '+d.error,'red');if(panel)panel.style.display='none';return;}
    _pdfSugerencias=d.sugerencias||[];
    renderSugerenciasIA();
  }catch(e){
    toast('Error conectando con IA','red');
    if(panel)panel.style.display='none';
  }finally{
    if(btn){btn.disabled=false;btn.innerHTML='<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 17l-6.2 4.3 2.4-7.4L2 9.4h7.6z"/></svg> Sugerir precios con IA';}
  }
}

function renderSugerenciasIA(){
  var titulo=document.getElementById('pdf-sug-titulo');
  var lista=document.getElementById('pdf-sug-lista');
  var footer=document.getElementById('pdf-sug-footer');
  var conPrecio=_pdfSugerencias.filter(function(s){return s.precio_unitario>0;});
  if(titulo)titulo.textContent='IA encontró precio para '+conPrecio.length+' de '+_pdfSugerencias.length+' ítems';
  if(!lista)return;
  lista.innerHTML=_pdfSugerencias.map(function(s,i){
    var tieneP=s.precio_unitario>0;
    return '<div class="pdf-sug-row">'+
      '<div>'+
        '<div style="font-size:.78rem;font-weight:600;color:var(--text)">'+escHtml(s.item_nombre||'Ítem '+(i+1))+'</div>'+
        (s.catalogo_match?'<div class="pdf-sug-match">→ <b>'+escHtml(s.catalogo_match)+'</b></div>':'<div class="pdf-sug-match" style="color:var(--orange)">→ Sin match exacto en catálogo</div>')+
        '<div class="pdf-sug-razon">'+escHtml(s.razon||'')+'</div>'+
      '</div>'+
      '<div style="display:flex;flex-direction:column;align-items:flex-end;gap:.35rem">'+
        (tieneP?'<div class="pdf-sug-precio">'+fmtClp(s.precio_unitario)+'</div>':'<div style="font-size:.72rem;color:var(--text3)">Sin precio</div>')+
        (tieneP?'<button class="pdf-sug-apply" onclick="aplicarSugerencia('+i+')">Aplicar</button>':'')+
      '</div>'+
    '</div>';
  }).join('');
  if(footer)footer.style.display=conPrecio.length?'flex':'none';
}

function aplicarSugerencia(i){
  var s=_pdfSugerencias[i];if(!s||!s.precio_unitario)return;
  var itemIdx=s.item_idx;
  if(itemIdx>=0&&itemIdx<_pdfItems.length){
    _pdfItems[itemIdx].precio_unitario=s.precio_unitario;
    if(s.catalogo_match&&!_pdfItems[itemIdx].nombre)_pdfItems[itemIdx].nombre=s.catalogo_match;
    renderPdfItems();
    toast('Precio aplicado ✓','green');
  }
}

function aplicarTodasSugerencias(){
  var aplicados=0;
  _pdfSugerencias.forEach(function(s){
    if(s.precio_unitario>0&&s.item_idx>=0&&s.item_idx<_pdfItems.length){
      _pdfItems[s.item_idx].precio_unitario=s.precio_unitario;
      aplicados++;
    }
  });
  renderPdfItems();
  cerrarSugerencias();
  toast(aplicados+' precios aplicados ✓','green');
}

function cerrarSugerencias(){
  var panel=document.getElementById('pdf-sugerencias');
  if(panel)panel.style.display='none';
  _pdfSugerencias=[];
}

// Autocomplete en modal PDF
async function _cargarCatalogoPDF(){
  if(_preciosCatalogo.length)return;
  try{var r=await fetch('/api/precios');_preciosCatalogo=await r.json()||[];}catch(e){}
}

function buscarAutocompletePrecio(input,idx){
  document.querySelectorAll('.precio-ac').forEach(function(el){el.remove();});
  var q=input.value.trim().toLowerCase();
  if(q.length<2){return;}
  _cargarCatalogoPDF();
  var matches=_preciosCatalogo.filter(function(p){return p.producto.toLowerCase().includes(q);}).slice(0,8);
  if(!matches.length)return;
  var wrap=input.parentElement;
  wrap.style.position='relative';
  var ac=document.createElement('div');ac.className='precio-ac';
  ac.innerHTML=matches.map(function(p,i){
    return '<div class="precio-ac-item" onmousedown="seleccionarPrecioAC(event,'+idx+','+JSON.stringify(p.producto).replace(/</g,'\\u003c')+','+p.precio_unitario+')">'+
      '<span>'+escHtml(p.producto)+'</span><span>'+fmtClp(p.precio_unitario)+'</span></div>';
  }).join('');
  wrap.appendChild(ac);
  input.onblur=function(){setTimeout(function(){ac.remove();},200);};
}

function seleccionarPrecioAC(ev,idx,producto,precio){
  ev.preventDefault();
  _pdfItems[idx].nombre=producto;
  _pdfItems[idx].precio_unitario=precio;
  renderPdfItems();
  document.querySelectorAll('.precio-ac').forEach(function(el){el.remove();});
}

// ── ADMIN: GESTIÓN DE USUARIOS ──────────────────────────────────────────────

async function renderAdmin(){
  var el=document.getElementById('admin-tabla');
  if(!el)return;
  el.innerHTML='<div style="padding:2rem;text-align:center"><div class="spinner"></div></div>';
  try{
    var r=await fetch('/api/admin/usuarios');
    if(!r.ok){el.innerHTML='<div style="padding:1rem;color:var(--red);font-size:0.75rem">Error cargando usuarios</div>';return;}
    var usuarios=await r.json();
    if(!usuarios.length){el.innerHTML='<div style="padding:2rem;text-align:center;color:var(--text3);font-size:0.75rem">Sin usuarios</div>';return;}
    var rolLabel={admin:'🔑 Admin',socio:'🤝 Socio',operaciones:'⚙️ Operaciones',readonly:'👁 ReadOnly'};
    el.innerHTML='<table style="width:100%;border-collapse:collapse">'+
      '<thead><tr style="font-size:0.65rem;color:var(--text3);font-family:var(--mono)">'+
      '<th style="padding:0.6rem 1.3rem;text-align:left;font-weight:500">NOMBRE</th>'+
      '<th style="padding:0.6rem 0.5rem;text-align:left;font-weight:500">EMAIL</th>'+
      '<th style="padding:0.6rem 0.5rem;text-align:left;font-weight:500">ROL</th>'+
      '<th style="padding:0.6rem 0.5rem;text-align:left;font-weight:500">ESTADO</th>'+
      '<th style="padding:0.6rem 0.5rem;text-align:right;font-weight:500">ACCIONES</th>'+
      '</tr></thead><tbody>'+
      usuarios.map(function(u){
        return '<tr style="border-top:1px solid var(--border);font-size:0.78rem">'+
          '<td style="padding:0.7rem 1.3rem;font-weight:600">'+(u.nombre||u.email)+'</td>'+
          '<td style="padding:0.7rem 0.5rem;color:var(--text2);font-family:var(--mono);font-size:0.68rem">'+u.email+'</td>'+
          '<td style="padding:0.7rem 0.5rem">'+
            '<select onchange="actualizarRol(\''+u.id+'\',this.value)" style="background:var(--bg3);border:1px solid var(--border2);border-radius:5px;padding:0.2rem 0.4rem;color:var(--text);font-size:0.72rem;font-family:inherit">'+
              '<option value="readonly"'+(u.rol==='readonly'?' selected':'')+'>ReadOnly</option>'+
              '<option value="operaciones"'+(u.rol==='operaciones'?' selected':'')+'>Operaciones</option>'+
              '<option value="socio"'+(u.rol==='socio'?' selected':'')+'>Socio</option>'+
              '<option value="admin"'+(u.rol==='admin'?' selected':'')+'>Admin</option>'+
            '</select>'+
          '</td>'+
          '<td style="padding:0.7rem 0.5rem">'+
            '<span style="font-size:0.7rem;padding:0.2rem 0.5rem;border-radius:4px;cursor:pointer;background:'+(u.activo?'rgba(16,185,129,0.1)':'rgba(239,68,68,0.1)')+';color:'+(u.activo?'var(--green)':'var(--red)')+'" onclick="toggleActivo(\''+u.id+'\','+u.activo+')">'+(u.activo?'● Activo':'○ Inactivo')+'</span>'+
          '</td>'+
          '<td style="padding:0.7rem 0.5rem;text-align:right">'+
            '<button onclick="confirmarEliminar(\''+u.id+'\',\''+u.email+'\')" style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);color:var(--red);border-radius:5px;padding:0.2rem 0.6rem;cursor:pointer;font-size:0.72rem;font-family:inherit">Eliminar</button>'+
          '</td>'+
        '</tr>';
      }).join('')+
      '</tbody></table>';
  }catch(e){el.innerHTML='<div style="padding:1rem;color:var(--red);font-size:0.75rem">Error cargando usuarios</div>';}
}

function abrirCrearUsuario(){
  document.getElementById('adm-email').value='';
  document.getElementById('adm-pass').value='';
  document.getElementById('adm-nombre').value='';
  document.getElementById('adm-rol').value='readonly';
  document.getElementById('adm-err').textContent='';
  document.getElementById('admin-modal').style.display='flex';
}
function cerrarAdminModal(){document.getElementById('admin-modal').style.display='none';}

async function crearUsuario(){
  var email=document.getElementById('adm-email').value.trim();
  var pass=document.getElementById('adm-pass').value.trim();
  var nombre=document.getElementById('adm-nombre').value.trim();
  var rol=document.getElementById('adm-rol').value;
  var errEl=document.getElementById('adm-err');
  if(!email||!pass){errEl.textContent='Email y contraseña son requeridos';return;}
  errEl.textContent='';
  try{
    var r=await fetch('/api/admin/usuarios',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:email,password:pass,nombre:nombre,rol:rol})});
    var d=await r.json();
    if(d.ok){toast('Usuario creado ✓','green');cerrarAdminModal();renderAdmin();}
    else errEl.textContent=d.error||'Error al crear usuario';
  }catch(e){errEl.textContent='Error de conexión';}
}

async function actualizarRol(id,rol){
  try{
    await fetch('/api/admin/usuarios/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({rol:rol})});
    toast('Rol actualizado ✓','green');
  }catch(e){toast('Error al actualizar','red');}
}

async function toggleActivo(id,activo){
  try{
    var r=await fetch('/api/admin/usuarios/'+id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({activo:!activo})});
    var d=await r.json();
    if(d.ok){toast('Estado actualizado ✓','green');renderAdmin();}
    else toast('Error','red');
  }catch(e){toast('Error','red');}
}

async function confirmarEliminar(id,email){
  if(!confirm('¿Eliminar usuario '+email+'?\nEsta acción no se puede deshacer.'))return;
  try{
    var r=await fetch('/api/admin/usuarios/'+id,{method:'DELETE'});
    var d=await r.json();
    if(d.ok){toast('Usuario eliminado','orange');renderAdmin();}
    else toast(d.error||'Error','red');
  }catch(e){toast('Error','red');}
}

// ── INICIO ──────────────────────────────────────────────────────────────────
setInterval(cargarTodo,5*60*1000);
cargarKW();
checkRedirect();
cargarTodo();

// Restaurar sección al hacer F5 (espera a que ROL esté cargado, si no las
// secciones con permisos como "Mis postulaciones" fallan con "Sin acceso")
cargarUsuario().then(function(){
  const secciones=['dashboard','licitaciones','nuevas','cierres','alertas','calendario','gestion','precios','inteligencia','keywords','estado','admin'];
  const hash=location.hash.replace('#','');
  if(!hash)return;
  if(hash.startsWith('detalle-')){
    // Esperar a que cargarTodo() pueble allLics antes de abrir el detalle
    var cod=hash.replace('detalle-','');
    var intentos=0;
    var t=setInterval(function(){
      intentos++;
      var l=allLics.find(function(x){return x.codigo===cod;});
      if(l){clearInterval(t);abrirDetalle(cod);}
      else if(intentos>50){clearInterval(t);} // máx 5s
    },100);
  } else if(secciones.includes(hash)){
    var btn=document.querySelector('[onclick*="ir(\''+hash+'\'"]');
    ir(hash,btn);
  }
});
