'use strict';
const paths = {
 dashboard:'M3 11l9-8 9 8 M5 10v11h5v-7h4v7h5V10',pos:'M3 21h18 M5 18V9h3v9 M11 18V4h3v14 M17 18v-7h3v7',pedidos:'M6 5h12v16H6z M9 5V3h6v2 M9 10h6 M9 14h6',cocina:'M7 14a4 4 0 1 1 0-8 5 5 0 0 1 10 0 4 4 0 1 1 0 8v6H7z M7 16h10',inventario:'M2 7l10-5 10 5-10 6z M2 7v11l10 5 10-5V7 M12 13v10 M7 5l10 6',productos:'M3 21l6-18q9 1 12 11z M8 6q7 1 10 8 M9 15h.1 M12 11h.1',clientes:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M4 21c0-9 16-9 16 0 M19 5q5 4 1 8',reportes:'M3 21h18 M5 18v-5h3v5 M11 18V9h3v9 M17 18V4h3v14',ia:'M6 6h12v12H6z M9 9h6v6H9z M9 2v4 M15 2v4 M9 18v4 M15 18v4 M2 9h4 M2 15h4 M18 9h4 M18 15h4',usuarios:'M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10 M3 22c0-11 18-11 18 0',config:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M9 3l1-2h4l1 2 3 2 2 1 2 4-2 2 1 3-2 4-3-1-2 3h-4l-2-3-3 1-2-4 1-3-2-2 2-4 2-1z',spark:'M11 2c0 7-2 9-9 10 7 1 9 3 9 10 1-7 3-9 9-10-6-1-8-3-9-10z M19 2l1 3 3 1-3 1-1 3-1-3-3-1 3-1z',search:'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14 M15 15l7 7',lock:'M5 10h14v11H5z M8 10V7a4 4 0 1 1 8 0v3',mail:'M2 4h20v16H2z M2 5l10 8L22 5',cash:'M2 5h20v14H2z M12 8a3 3 0 1 0 0 6 3 3 0 0 0 0-6',list:'M3 5h18 M3 12h18 M3 19h18'};
const aliases={caja:'cash',kardex:'list',asistente:'spark',devoluciones:'cash',comprobantes:'pedidos',seguridad:'lock'};
const icon=name=>{
 const span=el('span',{class:'ico','aria-hidden':'true'}), ns='http://www.w3.org/2000/svg';
 const svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');
 svg.setAttribute('viewBox','0 0 24 24');path.setAttribute('d',paths[aliases[name]||name]||paths.list);svg.append(path);span.append(svg);return span;
};
const titles={dashboard:'¡Bienvenido a Paladar Inka AI!',pos:'Ventas / Caja POS',pedidos:'Gestión de Pedidos',cocina:'Cocina – KDS',inventario:'Inventario',kardex:'Movimiento de inventario / Kardex',caja:'Control de caja',ia:'IA – Analítica predictiva',clientes:'Gestión de clientes',productos:'Administración de productos',devoluciones:'Devoluciones',comprobantes:'Comprobantes digitales',asistente:'Asistente IA de operaciones',usuarios:'Usuarios, roles y configuración',config:'Configuración general',reportes:'Reportes',seguridad:'Seguridad y permisos'};
const descriptions={dashboard:'Panel de control de El Paladar del Inka • Pizzería',pos:'Registro de ventas en punto de venta',pedidos:'Administración y seguimiento de los pedidos del restaurante',cocina:'Gestión de la preparación de pedidos',inventario:'Control de insumos, existencias y entradas',kardex:'Historial de movimientos y conciliación de saldos',ia:'Pronóstico de demanda y evaluación del modelo',reportes:'Análisis de ventas, productos y desempeño del restaurante',clientes:'Historial de compras y fidelización',productos:'Catálogo, precios y recetas',usuarios:'Administra usuarios y consulta el registro de auditoría'};
VIEWS.reportes='Reportes';VIEWS.seguridad='Seguridad y permisos';
for(const role of ['admin','gerente'])ALLOW[role].push('reportes','seguridad');
const menuOrder=['dashboard','pos','pedidos','cocina','inventario','productos','clientes','reportes','asistente','usuarios','config','kardex','caja','comprobantes','devoluciones','ia','seguridad'];
const labels={pos:'Ventas',ia:'Pronóstico',asistente:'Asistente IA'};
const panel=(title,mark,...contents)=>el('section',{class:'panel'},el('h3',{},icon(mark),title),...contents);
const metric=(label,value,mark)=>el('div',{class:'panel metric'},icon(mark),el('div',{},label,el('b',{},value)));
const metrics=(...items)=>el('div',{class:'metrics'},items);
const muted=text=>el('p',{class:'empty'},text);
const tool=(text,fn)=>el('button',{class:'g',type:'button',onclick:fn},text);
function modal(title,content){
 const d=el('dialog',{},el('div',{class:'dialogTitle'},el('h2',{},title),tool('Cerrar',()=>d.close())),content);
 document.body.append(d);d.addEventListener('close',()=>d.remove(),{once:true});d.showModal();return d;
}
const dayFormat=(d,opts)=>new Intl.DateTimeFormat('es-PE',opts).format(d);
let developmentTools=false;
function loginView(){
 resetChatSession();
 const u=el('input',{id:'u',name:'username',placeholder:'Usuario',autocomplete:'username',required:true,value:localStorage.getItem('paladar.username')||''});
 const p=el('input',{id:'p',name:'password',placeholder:'Contraseña',type:'password',autocomplete:'current-password',required:true});
 const remember=el('input',{type:'checkbox',checked:!!u.value});
 const toggle=tool('Mostrar',()=>{const reveal=p.type==='password';p.type=reveal?'text':'password';toggle.textContent=reveal?'Ocultar':'Mostrar';toggle.setAttribute('aria-label',toggle.textContent+' contraseña')});toggle.className='bare passwordToggle';toggle.setAttribute('aria-label','Mostrar contraseña');
 const entry=(title,mark,input,extra)=>el('label',{class:'field'},el('span',{},title),el('div',{class:'inputWrap'},icon(mark),input,extra||''));
 const health=el('small',{},'Comprobando conexión…'),indicator=el('i',{}),status=el('b',{},'Estado del sistema');
 const submit=el('button',{type:'submit',class:'primaryWide','aria-label':'Ingresar'},'Iniciar sesión',el('span',{'aria-hidden':'true'},'→'));
 const feedback=el('div',{class:'loginFeedback',role:'alert'});
 const form=el('form',{id:'login',class:'card'},el('div',{class:'loginBrand'},icon('spark'),el('strong',{},'Paladar Inka AI')),
 el('h1',{},'Iniciar sesión'),el('p',{},'Accede al panel de la pizzería.'),entry('Usuario','usuarios',u),entry('Contraseña','lock',p,toggle),
 el('div',{class:'loginOptions'},el('label',{},remember,'Recordar mi usuario'),el('button',{type:'button',class:'bare',onclick:()=>modal('Recuperar acceso',el('p',{},'Solicita al administrador del restaurante que revise tu cuenta.'))},'Olvidé mi contraseña')),submit,
 feedback,el('div',{class:'panel service',role:'status'},indicator,el('div',{},status,health)));
 form.addEventListener('input',()=>{feedback.textContent=''});
 form.onsubmit=async e=>{
  e.preventDefault();
  if(submit.disabled)return;
  feedback.textContent='';
  submit.disabled=true;
  submit.firstChild.textContent='Ingresando…';
  submit.setAttribute('aria-label','Ingresando');
  try{
   ME=await api('/auth/login',{method:'POST',body:{username:u.value.trim(),password:p.value}});
   if(remember.checked)localStorage.setItem('paladar.username',u.value.trim());
   else localStorage.removeItem('paladar.username');
   shell();
  }catch(err){
   feedback.textContent=err instanceof TypeError?'No se pudo conectar con el servidor. Intenta de nuevo.':err.message;
  }finally{
   submit.disabled=false;
   submit.firstChild.textContent='Iniciar sesión';
   submit.setAttribute('aria-label','Ingresar');
  }
 };
 const signature=el('div',{class:'loginSignature'},el('span',{},'El Paladar del Inka'),el('small',{},'Pizzería'));
 $('#root').replaceChildren(el('main',{class:'loginPage'},signature,el('div',{class:'loginSide'},form)));
 api('/ready').then(r=>{developmentTools=!!r.development_tools;if(r.db!=='ok')throw Error();status.textContent='Sistema operativo';health.textContent=''}).catch(()=>{indicator.style.background='#ae6419';status.textContent='Sin conexión';health.textContent='Revisa la conexión con el servidor.'});
}
async function start(){try{ME=await api('/auth/me');developmentTools=!!(await api('/ready')).development_tools;shell()}catch{loginView()}}
function shell(){
 const available=menuOrder.filter(k=>ALLOW[ME.role].includes(k));
 const moduleButton=k=>el('button',{class:'nav','data-v':k,'aria-label':VIEWS[k],onclick:()=>show(k)},icon(k),el('span',{},labels[k]||VIEWS[k]));
 const primary=available.filter(k=>menuOrder.indexOf(k)<11),extra=available.filter(k=>!primary.includes(k));
 const more=extra.length&&available.length>11?el('details',{class:'moreNav'},el('summary',{},'Más módulos'),extra.map(moduleButton)):null;
 const nav=el('nav',{'aria-label':'Módulos'},el('img',{class:'brandImg',src:'/art/marca.webp',alt:'El Paladar del Inka Pizzería'}),primary.map(moduleButton),...(more?[more]:extra.map(moduleButton)),el('button',{class:'signout',onclick:async()=>{await api('/auth/logout',{method:'POST'});cart=[];pending=null;ME=null;loginView()}},'Salir ('+ME.username+')'));
 const hits=el('div',{class:'searchHits',hidden:true}),query=el('input',{type:'search',placeholder:'Buscar módulo…','aria-label':'Buscar módulo'});
 query.oninput=()=>{const term=query.value.toLocaleLowerCase().trim();const keys=available.filter(k=>(VIEWS[k]+' '+titles[k]).toLowerCase().includes(term));hits.replaceChildren(...keys.map(k=>tool(titles[k],()=>{show(k);query.value='';hits.hidden=true})));hits.hidden=!term;if(term&&!keys.length)hits.replaceChildren(muted('Sin resultados'))};
 query.onkeydown=e=>{if(e.key==='Escape')hits.hidden=true;if(e.key==='Enter')hits.querySelector('button')?.click()};
 const top=el('header',{class:'topbar'},el('button',{class:'mobileMenu g','aria-label':'Abrir menú',onclick:()=>$('#app').classList.toggle('menuOpen')},'☰'),el('div',{class:'wordmark'},icon('spark'),'Paladar Inka AI'),el('span',{class:'quiet'},'Sistema de Gestión de Restaurante'),el('div',{class:'globalSearch'},icon('search'),query,hits),el('button',{class:'profile accountMenu',type:'button',title:'Cambiar mi contraseña','aria-label':'Cambiar mi contraseña',onclick:changeMyPassword},el('span',{class:'avatar'},ME.username[0].toUpperCase()),el('div',{},el('b',{},ME.username),el('small',{},ME.role==='admin'?'Administrador':ME.role))));
 $('#root').replaceChildren(el('div',{id:'app'},nav,el('div',{class:'work'},top,el('main',{id:'main'}))));const requested=location.hash.slice(1);show(available.includes(requested)?requested:available[0]);
}
let renderTicket=0;
async function show(v){
 if(!ME||!ALLOW[ME.role].includes(v))return;
 const group=document.querySelector('.moreNav');if(group)group.open=!!group.querySelector('[data-v="'+v+'"]');
 if(['asistente','ia'].includes(v)||location.hash)history.replaceState(null,'',location.pathname+location.search+'#'+v);
 const ticket=++renderTicket;$('#app').classList.remove('menuOpen');document.querySelectorAll('nav .nav').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
 const m=$('#main');m.dataset.view=v;
 const heading=el('div',{class:'pageHead'},v==='dashboard'?'':icon(v),el('div',{},el('h2',{'aria-label':VIEWS[v]},titles[v]),el('div',{class:'quiet'},descriptions[v]||'El Paladar del Inka • Pizzería')),el('div',{class:'dateChip'},'Hoy, '+dayFormat(new Date(),{weekday:'short',day:'numeric',month:'short',year:'numeric',timeZone:'America/Lima'})));
 m.replaceChildren(el('p',{},'Cargando…'));
 try{const view=await V[v]();if(ticket===renderTicket)m.replaceChildren(heading,view)}catch(e){if(ticket===renderTicket)m.replaceChildren(heading,el('div',{class:'card'},'Error: '+e.message))}
}
const palette=['#ec850a','#f4b92d','#d1ad76','#7d8485','#ab6a32'];
function plot(points,format){
 const canvas=el('canvas',{class:'plot',role:'img','aria-label':points.map(p=>p.label+' '+format(p.value)).join(', ')});
 const paint=()=>{const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;const ratio=devicePixelRatio||1;canvas.width=w*ratio;canvas.height=h*ratio;const c=canvas.getContext('2d');c.scale(ratio,ratio);
 const left=45,right=w-12,top=12,bottom=h-26,vs=points.map(p=>p.value),lo=Math.min(0,...vs),hi=Math.max(1,...vs);
 const y=v=>bottom-(v-lo)/(hi-lo)*(bottom-top);c.font='10px Segoe UI';c.fillStyle='#c6bfb4';for(let i=0;i<4;i++){const v=lo+(hi-lo)*i/3;c.strokeStyle='#393631';c.beginPath();c.moveTo(left,y(v));c.lineTo(right,y(v));c.stroke();c.fillText(format(v),0,y(v)+3)}
 if(!points.length)return;const xy=points.map((p,i)=>[left+(right-left)*i/Math.max(points.length-1,1),y(p.value)]);
 c.beginPath();c.moveTo(xy[0][0],bottom);xy.forEach(pt=>c.lineTo(...pt));c.lineTo(right,bottom);c.closePath();const grad=c.createLinearGradient(0,top,0,bottom);grad.addColorStop(0,'#ed941b99');grad.addColorStop(1,'#ed941b0a');c.fillStyle=grad;c.fill();c.beginPath();xy.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.strokeStyle='#f5a028';c.lineWidth=2;c.stroke();xy.forEach(([x,y],i)=>{c.fillStyle='#ffac2d';c.beginPath();c.arc(x,y,3,0,7);c.fill();c.fillStyle='#beb8ad';c.textAlign='center';c.fillText(points[i].label,x,bottom+17)});};
 const observer=new ResizeObserver(()=>{if(!canvas.isConnected){observer.disconnect();return}paint()});requestAnimationFrame(()=>{if(canvas.isConnected)observer.observe(canvas)});return canvas;
}
function ring(items,format){
 const total=items.reduce((a,i)=>a+i.amount,0);let sum=0;const colors=items.map((item,i)=>{const start=sum;sum+=item.amount/total*100;return palette[i%5]+' '+start+'% '+sum+'%'});
 return el('div',{class:'ringWrap'},el('div',{class:'ring',style:'background:'+(total?'conic-gradient('+colors.join(',')+')':'#39352e')},el('strong',{},format(total),el('small',{},'Total'))),el('div',{class:'legend'},items.length?items.map((item,i)=>el('p',{},el('i',{class:'swatch',style:'background:'+palette[i%5]}),item.name+' · '+format(item.amount))):'Sin movimientos'));
}
const productArt=name=>{const n=name.toLowerCase();return n.includes('agua')?'agua':n.includes('gaseosa')?'gaseosa':n.includes('pepperoni')?'pepperoni':n.includes('hawa')?'hawaiana':n.includes('vegetar')?'vegetariana':n.includes('pizza')?'clasica':null};
const foodImage=(name,cls='thumb')=>productArt(name)?el('img',{class:cls,alt:'',src:'/art/'+productArt(name)+'.webp'}):icon('productos');
const tableOr=(cols,rows,msg)=>rows.length?tbl(cols,rows):muted(msg);
const orderCols=[['Pedido',o=>o.code],['Total',o=>S(o.total_cent)],['Estado',o=>st(o.status)]];
async function analytics(report=false){
 const [d,summary,orders,inventory]=await Promise.all(['/dashboard','/reports/summary','/orders','/inventory'].map(p=>api(p)));
 const days=summary.days||[],cats=summary.categories||[],today=days.at(-1)?.amount??d.sales_cent;
 const queue=orders.filter(o=>['CONFIRMADO','EN_PREPARACION','HORNEANDO','LISTO'].includes(o.status)),alerts=inventory.filter(i=>i.status!=='OK');
 const charts=el('div',{class:'dashCharts'},panel('Ventas de los últimos 7 días','reportes',plot(days.map(x=>({label:x.date.slice(8)+'/'+x.date.slice(5,7),value:x.amount/100})),n=>'S/ '+(Math.abs(n)<1&&n!==0?n.toFixed(2):n.toFixed(0)))),panel('Pedidos por categoría (hoy)','productos',ring(cats,S)),panel('Top productos del día','pos',tableOr([['Producto',i=>el('span',{},foodImage(i.name),i.name)],['Unidades',i=>i.qty]],d.top,'Aún no hay productos vendidos.')));
 const recent=panel('Pedidos recientes','pedidos',tableOr(orderCols,orders.slice(0,5),'Aún no hay pedidos.'),tool('Ver pedidos →',()=>show('pedidos')));
 const kitchen=panel('Cola de cocina','cocina',tableOr([['Pedido',o=>o.code],['Estado',o=>st(o.status)]],queue.slice(0,5),'La cocina está al día.'),tool('Ver cocina →',()=>show('cocina')));
 const stock=panel('Alertas de inventario','inventario',tableOr([['Insumo',i=>i.name],['Stock',i=>i.balance+' '+i.unit]],alerts.slice(0,5),'Existencias por encima del mínimo.'),tool('Ver inventario →',()=>show('inventario')));
 return el('div',{},metrics(metric('Ventas del día',S(today),'cash'),metric('Pedidos activos',d.active_orders,'pedidos'),metric(report?'Ticket promedio':'Stock crítico',report?(d.avg_ticket_cent==null?'—':S(d.avg_ticket_cent)):d.critical_stock,report?'pos':'inventario'),metric('Clientes atendidos',summary.customers||0,'clientes')),charts,
 report?panel('Resumen del período','reportes',tbl([['Fecha',r=>r.date],['Venta neta',r=>S(r.amount)]],days),tool('Descargar CSV',()=>csv('ventas', [['Fecha','Venta neta (S/)'],...days.map(r=>[r.date,(r.amount/100).toFixed(2)])]))):el('div',{class:'dashLists'},recent,kitchen,stock),
 el('div',{class:'panel strip'},el('strong',{class:'sectionTitle'},icon('spark'),'IA · Análisis de demanda'),tool('Ver análisis con IA →',()=>show('ia'))));
}
function csv(name,rows){const body=rows.map(r=>r.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(';')).join('\r\n');const url=URL.createObjectURL(new Blob(['\ufeff',body],{type:'text/csv;charset=utf-8'}));el('a',{href:url,download:name+'.csv'}).click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
V.dashboard=()=>analytics(false);V.reportes=()=>analytics(true);

function choices(options,label,onSelect){
 const bar=el('div',{class:'tabs','aria-label':label});
 for(const [key,text] of options){const btn=tool(text,()=>{for(const b of bar.children)b.classList.toggle('selected',b===btn);onSelect(key)});if(!bar.children.length)btn.classList.add('selected');bar.append(btn)}return bar;
}
const opt=(value,label)=>el('option',{value},label);
const nameCols=[['Producto',l=>l.name],['Cant.',l=>l.qty],['Subtotal',l=>S(l.qty*l.price_cent)]];
V.pos=async()=>{
 const [products,session,customers]=await Promise.all(['/products','/cash/current','/customers'].map(p=>api(p)));
 const groups=[...new Set(products.map(p=>p.category))], catalog=el('div',{class:'panel'}),basket=el('section',{class:'panel stack'}),q=el('input',{type:'search',placeholder:'Buscar producto (nombre o categoría)…','aria-label':'Buscar producto'});
 let category='',channel='local',method='efectivo',busy=false;
 const client=el('select',{'aria-label':'Cliente'},opt('','Sin cliente'),customers.map(c=>opt(c.id,c.name)));client.onchange=()=>pending=null;
 const received=el('input',{type:'number',step:'.01',min:'0',placeholder:'0.00','aria-label':'Monto recibido'}),change=el('strong',{}),sum=()=>cart.reduce((a,l)=>a+l.p.price_cent*l.q,0);
 const updateChange=()=>{change.textContent=S(method==='efectivo'?Math.max(0,Math.round(Number(received.value)*100)-sum()):0)};
 received.oninput=updateChange;
 const payTabs=choices(['efectivo','tarjeta','yape','plin'].map(k=>[k,k[0].toUpperCase()+k.slice(1)]),'Método de pago',k=>{method=k;received.disabled=k!=='efectivo';updateChange()});
 async function commit(pay){
  if(busy||!cart.length)return;const amount=sum(),tender=method==='efectivo'?Math.round(Number(received.value)*100):amount;
  if(pay&&(!session.open||!Number.isFinite(tender)||tender<amount))return toast(session.open?'El monto recibido es insuficiente.':'Abre la caja antes de cobrar.');
  busy=true;basket.inert=true;catalog.inert=true;let order;
  try{pending=pending||uid();order=await api('/orders',{method:'POST',key:pending,body:{channel,customer_id:Number(client.value)||null,lines:cart.map(l=>({product_id:l.p.id,qty:l.q}))}});
   cart=[];pending=null;
   if(pay){order=await api('/orders/'+order.id+'/pay',{method:'POST',key:uid(),body:{method,amount_cent:order.total_cent,received_cent:tender}});let receipt=null;
    try{receipt=await api('/orders/'+order.id+'/receipt?tipo=ticket',{method:'POST'})}catch{toast('Venta cobrada. El ticket se puede emitir en Comprobantes.')}saleReceipt(order,receipt,{method,received:tender,change:method==="efectivo"?tender-order.total_cent:0})}
   else toast('Pedido '+order.code+' confirmado');await show('pedidos');
  }catch(e){toast(order?'Revisa el pedido '+order.code+' en Pedidos antes de repetir el cobro. '+e.message:e.message);if(order)await show('pedidos')}
  finally{busy=false;basket.inert=false;catalog.inert=false}
 }
 const confirmOrder=tool('Confirmar pedido',()=>commit(false)),charge=el('button',{class:'primaryWide',onclick:()=>commit(true)},'Cobrar pedido  →');
 const lines=el('div',{}),total=el('b',{});function draw(){
  lines.replaceChildren(...(cart.length?cart.map((l,i)=>el('div',{class:'cartLine'},el('span',{},foodImage(l.p.name),l.q+'× '+l.p.name+' '+S(l.q*l.p.price_cent)),el('button',{class:'g','aria-label':'Quitar '+l.p.name,onclick:()=>{cart.splice(i,1);pending=null;draw()}},'×'))):[muted('Vacío')]));
  total.textContent=S(sum());confirmOrder.disabled=!cart.length;charge.disabled=!cart.length||!session.open;updateChange()
 }
 function shelves(){const filtered=products.filter(p=>(!category||category===p.category)&&(p.name+' '+p.category).toLowerCase().includes(q.value.trim().toLowerCase()));
  catalog.replaceChildren();for(const group of groups){const rows=filtered.filter(p=>p.category===group);if(!rows.length)continue;
   catalog.append(el('h3',{class:'groupTitle'},group,el('small',{},' ('+rows.length+' productos)')),el('div',{class:'shelf'},rows.map(p=>el('button',{class:'prod g',disabled:p.available<1,onclick:()=>{let l=cart.find(l=>l.p.id===p.id);if(l&&l.q>=Math.min(50,p.available))return toast('Cantidad máxima disponible.');if(l)l.q++;else cart.push({p,q:1});pending=null;draw()}},foodImage(p.name,'food'),el('strong',{},p.name),el('small',{},p.available?'Disponible':'Agotado'),el('span',{class:'price'},S(p.price_cent)),el('span',{class:'addText'},'+ Agregar')))))}
  if(!filtered.length)catalog.append(muted('Sin productos para esta búsqueda.'));
 }
 q.oninput=shelves;shelves();
 basket.append(choices([['local','Pedido para venta'],['para llevar','Para llevar'],['delivery','Delivery']],'Canal del pedido',k=>{channel=k;pending=null}),el('label',{class:'strip'},'Cliente',client),el('h3',{},'Carrito'),lines,el('div',{class:'cartTotal'},'Total a cobrar',total),el('strong',{},'Método de pago'),payTabs,el('div',{class:'formGrid'},el('label',{},'Monto recibido (S/)',received),el('label',{},'Vuelto',change)),confirmOrder,charge);
 draw();return el('div',{},el('div',{class:'tabs'},el('span',{class:'pill '+(session.open?'OK':'BAJO')},session.open?'● Caja abierta':'● Caja cerrada'),tool('Ir a caja',()=>show('caja'))),el('div',{class:'pos'},el('section',{},choices([['','Todos'],...groups.map(g=>[g,g])],'Categoría',k=>{category=k;shelves()}),el('div',{class:'tools'},q),catalog),basket))
};
V.pedidos=async()=>{
 const orders=await api('/orders'),detail=el('aside',{class:'stack'}),list=el('div',{}),q=el('input',{type:'search',placeholder:'Buscar pedido o mesa…'});let state='';
 const select=o=>detail.replaceChildren(orderDetails(o),tool('Abrir detalle del pedido',()=>{const d=modal('Detalle de pedido · '+o.code,orderDetails(o));d.classList.add('wideDialog','orderDialog')}));
 function actions(o){const a=[tool('Ver',()=>select(o))];if(o.due_cent>0&&o.status!=='CANCELADO')a.push(act('Cobrar',async()=>paymentDialog(o)));
 if(o.status==='LISTO'&&o.pay_status==='PAGADO')a.push(tool('Entregar',()=>move(o,'ENTREGADO','pedidos')));
 if(o.status==='CONFIRMADO'&&!o.paid_cent&&['admin','gerente'].includes(ME.role))a.push(tool('Anular',()=>{const reason=prompt('Motivo de anulación');if(reason)move(o,'CANCELADO','pedidos',reason)}));return el('div',{class:'actions'},a)}
 function draw(){const rows=orders.filter(o=>(!state||o.status===state)&&(o.code+' '+o.table).toLowerCase().includes(q.value.toLowerCase()));list.replaceChildren(tableOr([...orderCols,['Pago',o=>st(o.pay_status)],['Acciones',actions]],rows,'Sin pedidos para esta selección.'));if(rows.length)select(rows[0]);else detail.replaceChildren(panel('Detalle de pedido','pedidos',muted('Selecciona un pedido para ver su seguimiento.')))}
 q.oninput=draw;draw();return el('div',{},metrics(metric('Pedidos registrados',orders.length,'pedidos'),metric('En preparación',orders.filter(o=>o.status==='EN_PREPARACION').length,'cocina'),metric('Listos',orders.filter(o=>o.status==='LISTO').length,'pos'),metric('Entregados',orders.filter(o=>o.status==='ENTREGADO').length,'cash')),el('div',{class:'dual'},panel('Listado de pedidos','pedidos',choices([['','Todos'],['CONFIRMADO','Pendientes'],['EN_PREPARACION','En preparación'],['LISTO','Listos'],['ENTREGADO','Entregados']],'Estado',k=>{state=k;draw()}),el('div',{class:'tools'},q),list),detail))
};
function paymentDialog(o){const method=el('select',{},['efectivo','tarjeta','yape','plin'].map(k=>opt(k,k))),received=el('input',{type:'number',step:'.01',min:0,required:true,value:(o.due_cent/100).toFixed(2)}),key=uid();
 const form=el('form',{class:'stack'},el('div',{class:'cartTotal'},'Saldo a cobrar',S(o.due_cent)),el('label',{},'Método de pago ',method),el('label',{},'Monto recibido ',received),el('button',{type:'submit'},'Registrar cobro'));const d=modal('Cobrar '+o.code,form);
 form.onsubmit=async e=>{e.preventDefault();form.inert=true;try{const paid=await api('/orders/'+o.id+'/pay',{method:'POST',key,body:{method:method.value,amount_cent:o.due_cent,received_cent:method.value==='efectivo'?Math.round(+received.value*100):o.due_cent}});d.close();saleReceipt(paid,null);show('pedidos')}catch(err){toast(err.message)}finally{form.inert=false}}
}
function chartForecast(f){return panel('Pronóstico de demanda · 7 días','ia',plot((f.proyeccion_7d||[]).map(r=>({label:r.fecha.slice(5),value:r.estimado})),n=>n.toFixed(0)))}
V.ia=async()=>{const f=await api('/ai/forecast');if(f.disponible===false){return el('div',{class:'dual'},panel('Pronóstico de demanda','ia',el('p',{},f.mensaje),el('p',{class:'quiet'},f.origen)),await V.asistente(true))}return el('div',{},metrics(metric('Demanda estimada',(f.proyeccion_7d||[]).reduce((s,p)=>s+p.estimado,0).toFixed(0)+' uds.','productos'),metric('Modelo elegido',f.modelo_usado||'—','ia'),metric('Días de entrenamiento',f.n_train??'—','reportes'),metric('Días de evaluación',f.n_test??'—','pedidos')),el('div',{class:'dual'},el('div',{class:'stack'},chartForecast(f),panel('Evaluación del modelo','reportes',tbl([['Modelo',x=>x[0]],['MAE',x=>x[1].MAE.toFixed(2)],['RMSE',x=>x[1].RMSE.toFixed(2)]],[['Baseline',f.baseline],['Ridge',f.ridge]])),panel('Proyección diaria','ia',tbl([['Fecha',r=>r.fecha],['Unidades estimadas',r=>r.estimado]],f.proyeccion_7d))),el('div',{class:'stack'},await V.asistente(true),el('p',{class:'quiet'},f.origen))))};


const field=(name,control)=>el('label',{},name,control);
function editor(title,fields,save,body,after){
 const submit=el('button',{type:'submit'},'Guardar'),err=el('p',{role:'alert',class:'quiet'}),form=el('form',{class:'stack'},fields,err,el('div',{class:'actions'},submit));const d=modal(title,form);
 form.onsubmit=async e=>{e.preventDefault();submit.disabled=true;try{await save(body());d.close();await after()}catch(x){err.textContent=x.message}finally{submit.disabled=false}};return d;
}
const stockTable=[['Fecha',m=>m.fecha.slice(0,16).replace('T',' ')],['Tipo',m=>st(m.tipo)],['Insumo',m=>m.insumo],['Cantidad',m=>m.qty],['Saldo',m=>m.saldo]];
async function stockView(ledger){
 const [items,moves,balances]=await Promise.all(['/inventory','/kardex','/inventory/reconcile'].map(p=>api(p))),list=el('div',{}),side=el('aside',{class:'stack'}),q=el('input',{type:'search',placeholder:ledger?'Buscar movimiento o insumo…':'Buscar en inventario…'});let filter='';
 function select(i){const history=moves.filter(m=>m.insumo===i.name);side.replaceChildren(panel('Detalle del insumo','inventario',el('h2',{},ingredientThumb(i.name),i.name),st(i.status),el('div',{class:'miniRow'},'Stock actual',el('strong',{},i.balance+' '+i.unit)),el('div',{class:'miniRow'},'Stock mínimo',el('b',{},i.min+' '+i.unit)),tool('Registrar entrada',()=>{
 const qty=el('input',{type:'number',required:true,min:'.001',step:'.001'}),reason=el('input',{required:true,minlength:3,placeholder:'Compra o reposición'});
 editor('Entrada de '+i.name,el('div',{class:'formGrid'},field('Cantidad ('+i.unit+')',qty),field('Motivo',reason)),b=>api('/inventory/entry',{method:'POST',body:b}),()=>({ingredient_id:i.id,qty:+qty.value,motivo:reason.value}),()=>show(ledger?'kardex':'inventario'))})),panel('Últimos movimientos','kardex',tableOr([['Tipo',r=>st(r.tipo)],['Cantidad',r=>r.qty],['Saldo',r=>r.saldo]],history.slice(0,7),'Sin movimientos.')))}
 const matches=s=>s.toLowerCase().includes(q.value.trim().toLowerCase());
 function draw(){if(ledger){const rows=moves.filter(m=>(!filter||m.tipo===filter)&&matches(m.insumo+' '+m.motivo+' '+m.tipo));list.replaceChildren(tableOr([...stockTable,['',m=>tool('Ver',()=>select(items.find(i=>i.name===m.insumo)))]],rows,'Sin movimientos.'))}
 else{const rows=items.filter(i=>(!filter||i.status===filter)&&matches(i.name));list.replaceChildren(tableOr([['Código',i=>'IN-'+String(i.id).padStart(4,'0')],['Insumo',i=>el('span',{},ingredientThumb(i.name),i.name)],['Existencia',i=>i.balance+' '+i.unit],['Mínimo',i=>i.min],['Estado',i=>st(i.status)],['',i=>tool('Ver',()=>select(i))]],rows,'Sin insumos.'))}}
 q.oninput=draw;draw();if(items.length)select(items[0]);else side.append(panel('Detalle del insumo','inventario',muted('Sin insumos registrados.')));
 const bad=balances.filter(b=>!b.ok).length,filters=ledger?[...new Set(moves.map(m=>m.tipo))]:['OK','BAJO','AGOTADO'];
 return el('div',{},metrics(metric(ledger?'Movimientos recientes':'Insumos registrados',ledger?moves.length:items.length,'inventario'),metric('Stock bajo',items.filter(i=>i.status==='BAJO').length,'kardex'),metric('Agotados',items.filter(i=>i.status==='AGOTADO').length,'inventario'),metric('Diferencias de saldo',bad,'reportes')),el('div',{class:'dual'},panel(ledger?'Kardex de inventario':'Inventario de insumos',ledger?'kardex':'inventario',el('div',{class:'tools'},q,ledger?'':tool('+ Nuevo ítem',newIngredient),tool('Exportar CSV',()=>csv(ledger?'kardex':'inventario',ledger?[['Fecha','Insumo','Tipo','Cantidad','Saldo'],...moves.map(m=>[m.fecha,m.insumo,m.tipo,m.qty,m.saldo])]:[['Insumo','Stock','Mínimo'],...items.map(i=>[i.name,i.balance,i.min])]))),choices([['','Todos'],...filters.map(s=>[s,s])],'Filtrar',v=>{filter=v;draw()}),list),side))
}
V.inventario=()=>stockView(false);V.kardex=()=>stockView(true);
function newClient(){const name=el('input',{required:true,minlength:2}),contact=el('input',{}),consent=el('input',{type:'checkbox'});editor('Registrar cliente',el('div',{class:'formGrid'},field('Nombre',name),field('Contacto',contact),field('Recibir promociones',consent)),b=>api('/customers',{method:'POST',body:b}),()=>({name:name.value,contact:contact.value,consent_marketing:consent.checked}),()=>show('clientes'))}
V.clientes=async()=>{const cs=await api('/customers'),q=el('input',{type:'search',placeholder:'Buscar cliente por nombre o contacto…'}),list=el('div',{});function draw(){list.replaceChildren(tableOr([['Cliente',c=>c.name],['Contacto',c=>c.contact||'—'],['Puntos',c=>c.points],['Marketing',c=>c.consent?'Sí':'No'],['',c=>act('Ver perfil',()=>customerDetail(c))]],cs.filter(c=>(c.name+' '+c.contact).toLowerCase().includes(q.value.toLowerCase())),'Sin clientes.'))}q.oninput=draw;draw();return el('div',{},metrics(metric('Clientes registrados',cs.length,'clientes'),metric('Con puntos',cs.filter(c=>c.points>0).length,'clientes'),metric('Puntos acumulados',cs.reduce((n,c)=>n+c.points,0),'pos'),metric('Aceptan promociones',cs.filter(c=>c.consent).length,'mail')),panel('Clientes y fidelización','clientes',el('div',{class:'tools'},q,tool('Registrar cliente',newClient)),list))};
async function productForm(p,ingredients){
 const recipe=p?await api('/products/'+p.id+'/recipe'):[],name=el('input',{required:true,minlength:2,value:p?.name||''}),category=el('input',{required:true,minlength:2,value:p?.category||'Pizzas'}),price=el('input',{required:true,type:'number',step:'.01',min:'.01',value:p?(p.price_cent/100).toFixed(2):''});
 const qty=ingredients.map(i=>el('input',{type:'number',min:0,step:'.001',value:recipe.find(r=>r.ingredient_id===i.id)?.qty||'',placeholder:'0','aria-label':i.name}));
 const preview=el('div',{class:'panel'});function update(){preview.replaceChildren(foodImage(name.value,'profilePhoto'),el('h3',{},name.value||'Vista previa del producto'),el('b',{},S(Math.round((+price.value||0)*100))))}name.oninput=price.oninput=update;update();
 const productDialog=editor(p?'Editar producto':'Registro de producto',el('div',{class:'stack'},el('div',{class:'productLayout'},panel('Imagen del producto','productos',el('img',{class:'heroProduct',src:'/art/'+(p&&p.category!=='Pizzas'?(productArt(p.name)||'pizza-horno'):'pizza-horno')+'.webp',alt:'Fotografía de referencia del catálogo'})),panel('Información del producto','productos',el('div',{class:'formGrid'},field('Nombre del producto',name),field('Categoría',category),field('Precio de venta (S/)',price))),preview),panel('Receta e insumos vinculados','productos',tbl([['Ingrediente',i=>i.name],['Unidad',i=>i.unit],['Cantidad',i=>qty[ingredients.indexOf(i)]]],ingredients))),
 b=>api('/products'+(p?'/'+p.id:''),{method:p?'PUT':'POST',body:b}),()=>({name:name.value,category:category.value,price_cent:Math.round(+price.value*100),recipe:ingredients.flatMap((i,k)=>+qty[k].value>0?[{ingredient_id:i.id,qty:+qty[k].value}]:[])}),()=>show('productos'));productDialog.classList.add('wideDialog','productDialog');
}
V.productos=async()=>{const [ps,ingredients,cs]=await Promise.all(['/products','/inventory','/customers'].map(p=>api(p))),q=el('input',{type:'search',placeholder:'Buscar producto por nombre…'}),list=el('div',{});let category='';
 function draw(){list.replaceChildren(tableOr([['Producto',p=>el('span',{},foodImage(p.name),p.name)],['Precio',p=>S(p.price_cent)],['Disp.',p=>p.available],['Acciones',p=>el('div',{class:'actions'},act('Editar',()=>productForm(p,ingredients)),act('Archivar',async()=>{if(confirm('¿Archivar '+p.name+'?')){await api('/products/'+p.id,{method:'DELETE'});show('productos')}}))]],ps.filter(p=>(!category||p.category===category)&&p.name.toLowerCase().includes(q.value.toLowerCase())),'Sin productos.'))}q.oninput=draw;draw();
 return el('div',{class:'dual'},panel('Productos','productos',el('div',{class:'tools'},q,act('Nuevo producto',()=>productForm(null,ingredients),'')),choices([['','Todos'],...[...new Set(ps.map(p=>p.category))].map(k=>[k,k])],'Categorías',k=>{category=k;draw()}),list),
 panel('Clientes','clientes',el('div',{class:'tools'},tool('Ver clientes →',()=>show('clientes'))),tableOr([['Cliente',c=>c.name],['Puntos',c=>c.points],['',c=>act('Ver perfil',()=>customerDetail(c))]],cs.slice(0,12),'Sin clientes.')))};
const auditColumns=[['Fecha',a=>a.fecha?.slice(0,16).replace('T',' ')],['Usuario',a=>a.actor],['Acción',a=>a.action],['Detalle',a=>a.detail]];
V.seguridad=async()=>{const [users,audit]=await Promise.all(['/users','/audit'].map(p=>api(p)));return el('div',{},metrics(metric('Usuarios registrados',users.length,'usuarios'),metric('Usuarios activos',users.filter(u=>u.active).length,'lock'),metric('Roles',Object.keys(ALLOW).length,'clientes'),metric('Eventos recientes',audit.length,'kardex')),el('div',{class:'dual'},panel('Acceso a módulos por rol','lock',tbl([['Módulo',k=>VIEWS[k]],...Object.keys(ALLOW).map(r=>[r,k=>ALLOW[r].includes(k)?el('span',{class:'pill OK'},'✓'):'—'])],menuOrder)),panel('Usuarios del sistema','usuarios',tbl([['Usuario',u=>u.username],['Rol',u=>u.role],['Estado',u=>u.active?'Activo':'Inactivo']],users),tool('Administrar usuarios →',()=>show('usuarios')))),panel('Registro de auditoría','list',tableOr(auditColumns,audit,'Sin eventos registrados.')))};
function adminTabs(){return el('div',{class:'tabs'},tool('Usuarios y roles',()=>show('usuarios')),tool('Configuración general',()=>show('config')),tool('Seguridad y permisos',()=>show('seguridad')),developmentTools?act('Documentación API',apiConsole):'',developmentTools&&ME.role==='admin'?act('Entorno de desarrollo',developmentWorkspace):'')}


V.cocina=async()=>{
 let orders=await api('/orders'),channel='';
 const columns=[['CONFIRMADO','Pendiente','Iniciar preparación','EN_PREPARACION'],['EN_PREPARACION','En preparación','A hornear','HORNEANDO'],['HORNEANDO','Hornear','Marcar listo','LISTO'],['LISTO','Listo para entregar','Entregar','ENTREGADO']];
 const board=el('div',{class:'ovenBoard'}),numbers=el('div',{}),stamp=el('small',{});
 const current=()=>orders.filter(o=>columns.some(([state])=>o.status===state)&&(!channel||o.channel===channel));
 function redraw(){const rows=current();numbers.replaceChildren(metrics(metric('Tickets en cocina',rows.length,'pedidos'),metric('Pendientes',rows.filter(o=>o.status==='CONFIRMADO').length,'cocina'),metric('En producción',rows.filter(o=>['EN_PREPARACION','HORNEANDO'].includes(o.status)).length,'productos'),metric('Listos',rows.filter(o=>o.status==='LISTO').length,'pos')));
 board.replaceChildren(...columns.map(([state,title,label,target])=>{const group=rows.filter(o=>o.status===state);return el('section',{class:'panel stage '+state},el('h3',{},icon(state==='HORNEANDO'?'productos':'cocina'),title,el('small',{},group.length)),...(group.length?group.map(o=>el('article',{class:'card'},el('strong',{},o.code),el('p',{class:'quiet'},o.channel+(o.table?' · Mesa '+o.table:'')),o.lines.map(l=>el('p',{},l.qty+'× '+l.name+(l.note?' · '+l.note:''))),el('div',{class:'actions'},tool('Ver',()=>modal('Detalle de pedido',orderDetails(o))),target==='ENTREGADO'&&(ME.role==='cocina'||o.pay_status!=='PAGADO')?'':tool(label,()=>move(o,target,'cocina')),state==='EN_PREPARACION'?tool('Marcar listo',()=>move(o,'LISTO','cocina')):''))):[muted('Sin pedidos')]))}));stamp.textContent='Actualizado '+new Date().toLocaleTimeString('es-PE')}
 async function refresh(){orders=await api('/orders');redraw()}
 redraw();const page=el('div',{},numbers,el('div',{class:'strip'},choices([['','Todos'],['local','Salón'],['delivery','Delivery'],['para llevar','Para llevar']],'Canal',c=>{channel=c;redraw()}),el('div',{class:'tools'},stamp,act('Actualizar',refresh))),board);
 const timer=setInterval(async()=>{if(!page.isConnected)return clearInterval(timer);if(!document.hidden)try{await refresh()}catch{stamp.textContent='No se pudo actualizar'}},15000);return page
};
function receiptPaper(r,order){return el('div',{class:'paper'},el('h3',{},'EL PALADAR DEL INKA'),el('p',{},'Pizzería'),el('hr'),el('p',{},r.tipo.toUpperCase()+' · '+r.numero),el('p',{},r.fecha.slice(0,16).replace('T',' ')),order?tbl(nameCols,order.lines):'',el('div',{class:'cartTotal'},'Total',S(r.total_cent)),el('p',{},r.leyenda))}
V.comprobantes=async()=>{const [rs,os]=await Promise.all(['/receipts','/orders'].map(p=>api(p))),preview=el('aside',{class:'panel stack'});
 function select(r){const paper=()=>receiptPaper(r,os.find(o=>o.id===r.order_id));preview.replaceChildren(el('h3',{class:'sectionTitle'},icon('pedidos'),'Comprobante digital'),paper(),tool('Imprimir comprobante',()=>{const d=modal('Imprimir comprobante',paper());window.print();d.close()}))}
 if(rs.length)select(rs[0]);else preview.append(el('h3',{},'Comprobante digital'),muted('Selecciona un comprobante emitido.'));
 const create=()=>{const paid=os.filter(o=>o.paid_cent>0);if(!paid.length)return toast('Primero registra un cobro.');const order=el('select',{},paid.map(o=>opt(o.id,o.code))),type=el('select',{},['ticket','boleta','factura'].map(t=>opt(t,t)));
 editor('Emitir comprobante',el('div',{class:'formGrid'},field('Pedido pagado',order),field('Tipo',type)),()=>api('/orders/'+order.value+'/receipt?tipo='+type.value,{method:'POST'}),()=>({}),()=>show('comprobantes'))};
 return el('div',{class:'dual'},panel('Comprobantes emitidos','pedidos',el('p',{class:'quiet'},'Boletas, facturas y notas de crédito de control interno. Sin validez tributaria.'),el('div',{class:'tools'},tool('Emitir comprobante',create)),tableOr([['Número',r=>r.numero],['Tipo',r=>r.tipo],['Total',r=>S(r.total_cent)],['',r=>tool('Ver',()=>select(r))]],rs,'Aún no hay comprobantes.')),preview)};


async function apiConsole(){
 const [spec,health,ready]=await Promise.all([fetch('/openapi.json').then(r=>{if(!r.ok)throw Error('OpenAPI no disponible');return r.json()}),api('/health'),api('/ready')]);
 const list=el('div',{});for(const [path,definitions] of Object.entries(spec.paths)){for(const [method,operation] of Object.entries(definitions)){if(!operation.responses)continue;list.append(el('details',{class:'endpoint'},el('summary',{},el('span',{class:'verb'},method.toUpperCase()),path),el('p',{},operation.summary||''),el('small',{},'Respuestas: '+Object.keys(operation.responses).join(' · '))))}}
 const d=modal('Documentación de la API',el('div',{class:'technical'},panel('API v1 · Endpoints','ia',list),el('div',{class:'stack'},panel('Estado del sistema','lock',el('pre',{class:'codeBox'},JSON.stringify({servicio:health,base_de_datos:ready},null,2))),panel('OpenAPI','pedidos',el('a',{class:'docLink',href:'/api/docs',rel:'noopener',target:'_blank'},'Abrir Swagger UI ↗')))));d.classList.add('wideDialog','docsDialog');
}
function settingsEditor(cfg){
 const form=el('form',{class:'stack'}),grid=el('div',{class:'formGrid'}),inputs={};
 const labels={negocio:'Nombre del negocio',moneda:'Moneda',puntos_por_sol:'Puntos por sol',umbral_demora_min:'Umbral de demora (minutos)',reserva_seguridad_pct:'Reserva de seguridad (%)'};
 for(const [key,value] of Object.entries(cfg)){const numeric=['puntos_por_sol','umbral_demora_min','reserva_seguridad_pct'].includes(key);
 const input=el('input',{value,type:numeric?'number':'text',required:true,disabled:ME.role!=='admin',...(numeric?{min:key==='umbral_demora_min'?1:0,max:key==='umbral_demora_min'?240:100,step:1}:{maxlength:200})});inputs[key]=input;grid.append(field(labels[key]||key,input))}
 const save=el('button',{type:'submit'},'Guardar cambios');form.append(grid);if(ME.role==='admin')form.append(save);form.onsubmit=async e=>{e.preventDefault();save.disabled=true;try{await api('/settings',{method:'PUT',body:Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value]))});toast('Configuración guardada.')}catch(err){toast(err.message)}finally{save.disabled=false}};return form
}
V.config=async()=>{const [settings,audit]=await Promise.all([api('/settings'),api('/audit')]);return el('div',{},adminTabs(),el('div',{class:'dual'},panel('Información del negocio','config',settingsEditor(settings)),panel('Seguridad y permisos','lock',el('p',{},'Consulta los módulos disponibles para cada rol y el estado de las cuentas.'),tool('Ver permisos',()=>show('seguridad')))),panel('Registro de auditoría','list',tableOr(auditColumns,audit.slice(0,12),'Sin eventos registrados.')))};

