'use strict';

const TOKEN_KEY = 'romeros_token';
const token = sessionStorage.getItem(TOKEN_KEY);
if (!token) window.location.replace('/login');

const $ = id => document.getElementById(id);
const numero = n => Number(n || 0).toLocaleString('es-PE');
const presentacion = kg => kg == null ? 'Sin especificar' : String(kg).replace('.', ',') + ' kg';
const estado = {inventario: [], productos: [], almacenes: [], pedidos: [], historial: [], conteos: [], usuario: null};
const vistas = ['resumen','inventario','movimientos','reservas','entregas','conciliacion','historial','catalogos','reportes'];

async function solicitar(ruta, opciones={}) {
    const headers = new Headers(opciones.headers || {});
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const respuesta = await fetch(ruta, {...opciones, headers});
    const datos = await respuesta.json().catch(()=>({}));
    if (respuesta.status === 401) {
        sessionStorage.removeItem(TOKEN_KEY);
        window.location.replace('/login');
        throw new Error('La sesión terminó. Vuelve a iniciar sesión.');
    }
    if (!respuesta.ok) throw new Error(typeof datos.detail === 'string' ? datos.detail : 'No fue posible realizar la operación');
    return datos;
}
function mensaje(id, texto='', error=false){const e=$(id);if(!e)return;e.textContent=texto;e.style.color=error?'#b72d39':'#167b4b';}
function aviso(texto, error=false){const e=$('aviso-global');e.textContent=texto;e.classList.toggle('error',error);e.hidden=false;window.scrollTo({top:0,behavior:'smooth'});}
function ocultarAviso(){$('aviso-global').hidden=true;}
function irA(nombre){
    if(!vistas.includes(nombre)) nombre='resumen';
    vistas.forEach(v=>{$('vista-'+v).hidden=v!==nombre;});
    document.querySelectorAll('[data-view]').forEach(b=>{b.classList.toggle('active',b.dataset.view===nombre);b.setAttribute('aria-current',b.dataset.view===nombre?'page':'false')});
    const vista=$('vista-'+nombre);
    const titulo=vista.dataset.title;
    $('titulo-seccion').textContent=titulo;
    $('seccion-actual').textContent=titulo;
    $('subtitulo-seccion').textContent=vista.dataset.subtitle;
    if(location.hash!=='#'+nombre) history.replaceState(null,'','#'+nombre);
    ocultarAviso();
    window.scrollTo({top:0,behavior:'auto'});
}
function td(valor,cls=''){const c=document.createElement('td');c.textContent=String(valor??'');if(cls)c.className=cls;return c;}
function vacia(tbody,columnas,texto='Sin registros para mostrar'){
    const tr=document.createElement('tr');const celda=td(texto,'table-empty');celda.colSpan=columnas;tr.appendChild(celda);tbody.appendChild(tr);
}
function opcion(selector,items,etiqueta){
    const valor=selector.value;selector.replaceChildren();
    if(etiqueta){const opt=new Option(etiqueta,'');selector.add(opt);}
    for(const el of items)selector.add(new Option(el.nombre,el.id));
    if([...selector.options].some(o=>o.value===valor))selector.value=valor;
}
function agrupar(campo){
    const mapa=new Map();
    for(const r of estado.inventario){const key=r[campo];const x=mapa.get(key)||{nombre:key,fisico:0,reservado:0};x.fisico+=Number(r.sacos_fisicos);x.reservado+=Number(r.sacos_reservados);mapa.set(key,x)}
    return [...mapa.values()].sort((a,b)=>b.fisico-a.fisico);
}
function grafico(id,filas){
    const destino=$(id);destino.replaceChildren();
    if(!filas.length){destino.textContent='Aún no hay existencias para mostrar.';return;}
    const max=Math.max(1,...filas.map(x=>x.fisico));
    for(const x of filas.slice(0,10)){
        const item=document.createElement('div');item.className='chart-item';
        const nombre=document.createElement('span');nombre.className='chart-item-name';nombre.textContent=x.nombre;nombre.title=x.nombre;
        const barras=document.createElement('div');
        const primera=document.createElement('div');primera.className='chart-track';
        const f=document.createElement('div');f.className='chart-fill';f.style.width=(100*x.fisico/max)+'%';primera.appendChild(f);
        const segunda=document.createElement('div');segunda.className='chart-track res-track';
        const r=document.createElement('div');r.className='chart-fill res-fill';r.style.width=(100*x.reservado/max)+'%';segunda.appendChild(r);
        barras.append(primera,segunda);
        const cantidad=document.createElement('span');cantidad.className='chart-value';cantidad.textContent=numero(x.fisico);
        item.append(nombre,barras,cantidad);destino.appendChild(item);
    }
}
function renderResumen(){
    const f=estado.inventario.reduce((a,x)=>a+Number(x.sacos_fisicos),0);
    const r=estado.inventario.reduce((a,x)=>a+Number(x.sacos_reservados),0);
    const d=f-r;
    $('fisico').textContent=numero(f);$('reservado').textContent=numero(r);$('disponible').textContent=numero(d);
    $('pedidos-pendientes').textContent=numero(estado.pedidos.filter(p=>Number(p.pendiente)>0).length);
    $('detalle-disponible').textContent=numero(Math.max(0,d));$('detalle-reservado').textContent=numero(r);
    const porc=f>0?Math.max(0,Math.min(100,100*d/f)):0;
    $('porcentaje-disponible').textContent=f>0?Math.round(porc)+'%':'—';
    $('donut-stock').style.background=f>0?`conic-gradient(#349e68 0 ${porc}%,#dfa65c ${porc}% 100%)`:'#e4eee8';
    $('donut-stock').setAttribute('aria-label', `${Math.round(porc)}% de stock físico disponible`);
    grafico('grafico-almacenes',agrupar('almacen'));
    grafico('grafico-productos',agrupar('producto'));
    const tabla=$('tabla-resumen-pedidos');tabla.replaceChildren();
    if(!estado.pedidos.length){vacia(tabla,5);return;}
    for(const p of estado.pedidos.slice(0,5)){
        const tr=document.createElement('tr');
        [String(p.pedido_id).padStart(3,'0'),p.producto,p.almacen,numero(p.pendiente)].forEach(s=>tr.appendChild(td(s)));
        const c=document.createElement('td');const badge=document.createElement('span');badge.className='pill '+(p.pendiente>0?'pending':'done');badge.textContent=p.pendiente>0?'Pendiente':'Completado';c.appendChild(badge);tr.appendChild(c);tabla.appendChild(tr);
    }
}
function renderInventario(){
    const tbody=$('tabla-inventario');tbody.replaceChildren();
    const q=$('buscar-inventario').value.trim().toLocaleLowerCase('es');const al=$('filtro-almacen').value;
    const filas=estado.inventario.filter(r=>(!al||r.almacen===al)&&(`${r.almacen} ${r.producto}`.toLocaleLowerCase('es').includes(q)));
    $('conteo-inventario').textContent=`${filas.length} registros`;
    for(const r of filas){const tr=document.createElement('tr');[r.almacen,r.producto,presentacion(r.presentacion_kg),numero(r.sacos_fisicos),numero(r.sacos_reservados),numero(r.sacos_disponibles)].forEach((v,i)=>tr.appendChild(td(v,i>2?'number':'')));tbody.appendChild(tr);}
    if(!filas.length)vacia(tbody,6,'No hay existencias que coincidan con el filtro');
}
function renderPedidos(){
    const tbody=$('tabla-pedidos');tbody.replaceChildren();const selector=$('ent-pedido');const anterior=selector.value;selector.replaceChildren();
    for(const p of estado.pedidos){
        const tr=document.createElement('tr');[p.pedido_id,p.producto,p.almacen,numero(p.reservado_inicial),numero(p.entregado),numero(p.pendiente)].forEach((x,i)=>tr.appendChild(td(x,i>2?'number':'')));tbody.appendChild(tr);
        if(p.pendiente>0)selector.add(new Option(`#${p.pedido_id} · ${p.producto} · ${p.pendiente} pendientes`,p.pedido_id));
    }
    if(!estado.pedidos.length)vacia(tbody,6);
    if(!selector.options.length)selector.add(new Option('No hay pedidos pendientes',''));
    if([...selector.options].some(o=>o.value===anterior))selector.value=anterior;
}
function renderCatalogos(){
    const pr=$('tabla-productos'),al=$('tabla-almacenes');pr.replaceChildren();al.replaceChildren();
    for(const x of estado.productos){const tr=document.createElement('tr');tr.append(td(x.nombre),td(presentacion(x.presentacion_kg)));pr.appendChild(tr);}
    for(const x of estado.almacenes){const tr=document.createElement('tr');tr.appendChild(td(x.nombre));al.appendChild(tr);}
    if(!estado.productos.length)vacia(pr,2);if(!estado.almacenes.length)vacia(al,1);
}
function renderReportes(){const tbody=$('tabla-reporte');tbody.replaceChildren();for(const x of estado.inventario){const tr=document.createElement('tr');[x.producto,x.almacen,numero(x.sacos_fisicos),numero(x.sacos_reservados),numero(x.sacos_disponibles)].forEach((v,i)=>tr.appendChild(td(v,i>1?'number':'')));tbody.appendChild(tr);}if(!estado.inventario.length)vacia(tbody,5);}
function renderHistorial(){
    const tbody=$('tabla-historial');tbody.replaceChildren();
    const q=$('buscar-historial').value.toLocaleLowerCase('es').trim();
    const tipo=$('filtro-tipo-historial').value;
    const datos=estado.historial.filter(x=>(!tipo||x.tipo===tipo)&&(`${x.producto} ${x.almacen} ${x.referencia||''}`.toLocaleLowerCase('es').includes(q)));
    $('cantidad-historial').textContent=`${datos.length} movimientos`;
    for(const x of datos){const tr=document.createElement('tr');
        const fecha=String(x.fecha||'').replace('T',' ').slice(0,19);
        [fecha,x.tipo,x.producto,x.almacen,(x.cantidad>0?'+':'')+numero(x.cantidad),x.referencia||'—',x.responsable].forEach((v,i)=>tr.appendChild(td(v,i===4?'number':'')));
        tbody.appendChild(tr);
    }
    if(!datos.length)vacia(tbody,7,'No hay movimientos con esos filtros');
}
function renderConteos(){
    const tbody=$('tabla-conteos');tbody.replaceChildren();
    for(const c of estado.conteos){const tr=document.createElement('tr');
        [String(c.fecha||'').slice(0,16),c.producto,c.almacen,numero(c.fisico_teorico),numero(c.fisico_contado),(c.diferencia>0?'+':'')+numero(c.diferencia),c.estado].forEach((v,i)=>tr.appendChild(td(v,[3,4,5].includes(i)?'number':'')));
        const acciones=document.createElement('td');
        if(c.estado==='pendiente' && estado.usuario?.rol==='administrador'){
           for(const [accion,label] of [['ajustar','Aprobar ajuste'],['descartar','Descartar']]){
             const btn=document.createElement('button');btn.type='button';btn.className='btn btn-small '+(accion==='descartar'?'btn-outline':'');btn.textContent=label;
             btn.addEventListener('click',async()=>{
                if(!confirm(`¿${label} para el conteo #${c.id}?`))return;
                btn.disabled=true;try{await guardar(`/api/conteos/${c.id}/resolver`,{accion});await cargarDatos();aviso('Conteo revisado correctamente.');}
                catch(e){aviso(e.message,true)}finally{btn.disabled=false}
             });acciones.appendChild(btn);
           }
        } else {acciones.textContent='—';}
        tr.appendChild(acciones);tbody.appendChild(tr);
    }
    if(!estado.conteos.length)vacia(tbody,8,'No hay conteos registrados');
}
function renderTodo(){
    for(const k of [['producto',estado.productos],['almacen',estado.almacenes],['res-producto',estado.productos],['res-almacen',estado.almacenes],['conteo-producto',estado.productos],['conteo-almacen',estado.almacenes]])opcion($(k[0]),k[1]);
    const fil=$('filtro-almacen');const actual=fil.value;fil.replaceChildren();fil.add(new Option('Todos los almacenes',''));for(const a of estado.almacenes)fil.add(new Option(a.nombre,a.nombre));fil.value=actual;
    renderResumen();renderInventario();renderPedidos();renderCatalogos();renderReportes();renderHistorial();renderConteos();
}
async function cargarDatos(){
    const [productos,almacenes,inventario,pedidos,historial,conteos]=await Promise.all([
        solicitar('/api/productos'),solicitar('/api/almacenes'),solicitar('/api/inventario'),solicitar('/api/pedidos'),solicitar('/api/historial'),solicitar('/api/conteos')
    ]);
    Object.assign(estado,{productos,almacenes,inventario,pedidos,historial,conteos});renderTodo();
}
async function guardar(ruta,datos){return solicitar(ruta,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(datos)});}
async function ejecutarForm(id,fn){const form=$(id);form.querySelector('[type="submit"]').disabled=true;try{await fn();}finally{form.querySelector('[type="submit"]').disabled=false;}}
function prepararFormularios(){
    $('form-movimiento').addEventListener('submit',async ev=>{ev.preventDefault();await ejecutarForm('form-movimiento',async()=>{try{
        const tipo=$('tipo').value;await guardar('/api/'+tipo,{producto_id:Number($('producto').value),almacen_id:Number($('almacen').value),cantidad:Number($('cantidad').value),referencia:$('referencia').value});
        $('form-movimiento').reset();mensaje('mensaje','Movimiento registrado.');await cargarDatos();aviso('Movimiento registrado correctamente.');
    }catch(e){mensaje('mensaje',e.message,true)}})});
    $('form-reserva').addEventListener('submit',async ev=>{ev.preventDefault();await ejecutarForm('form-reserva',async()=>{try{
        const r=await guardar('/api/pedidos',{producto_id:Number($('res-producto').value),almacen_id:Number($('res-almacen').value),cantidad:Number($('res-cantidad').value),referencia:$('res-referencia').value});$('form-reserva').reset();await cargarDatos();mensaje('mensaje-reserva',`Reserva #${r.pedido_id} creada.`);aviso(`Reserva #${r.pedido_id} registrada correctamente.`);
    }catch(e){mensaje('mensaje-reserva',e.message,true)}})});
    $('form-entrega').addEventListener('submit',async ev=>{ev.preventDefault();await ejecutarForm('form-entrega',async()=>{try{
        const id=$('ent-pedido').value;if(!id)throw new Error('No existen pedidos pendientes');const r=await guardar(`/api/pedidos/${encodeURIComponent(id)}/entregas`,{cantidad:Number($('ent-cantidad').value)});$('form-entrega').reset();await cargarDatos();mensaje('mensaje-entrega',`Entrega registrada. Pendiente: ${r.pendiente} sacos.`);aviso('Entrega parcial registrada correctamente.');
    }catch(e){mensaje('mensaje-entrega',e.message,true)}})});
    $('form-producto').addEventListener('submit',async ev=>{ev.preventDefault();await ejecutarForm('form-producto',async()=>{try{
        await guardar('/api/productos',{nombre:$('nuevo-producto').value.trim(),presentacion_kg:$('nueva-presentacion').value ? Number($('nueva-presentacion').value) : null});$('form-producto').reset();await cargarDatos();mensaje('mensaje-producto','Producto registrado.');
    }catch(e){mensaje('mensaje-producto',e.message,true)}})});
    $('form-almacen').addEventListener('submit',async ev=>{ev.preventDefault();await ejecutarForm('form-almacen',async()=>{try{
        await guardar('/api/almacenes',{nombre:$('nuevo-almacen').value.trim()});$('form-almacen').reset();await cargarDatos();mensaje('mensaje-almacen','Almacén registrado.');
    }catch(e){mensaje('mensaje-almacen',e.message,true)}})});
}
function prepararConteo(){
    $('form-conteo').addEventListener('submit',async ev=>{
        ev.preventDefault();await ejecutarForm('form-conteo',async()=>{
            try{
                const r=await guardar('/api/conteos',{
                    producto_id:Number($('conteo-producto').value),
                    almacen_id:Number($('conteo-almacen').value),
                    fisico_contado:Number($('conteo-cantidad').value),
                    observacion:$('conteo-observacion').value
                });
                $('form-conteo').reset();await cargarDatos();mensaje('mensaje-conteo',`Conteo #${r.id} registrado. Diferencia: ${r.diferencia} sacos. Estado: ${r.estado}.`);
            }catch(e){mensaje('mensaje-conteo',e.message,true)}
        });
    });
}
function exportarCSV(){
    // Escapar separadores y fórmulas que pudieran interpretarse al abrir el CSV.
    const sanitizar=v=>{let s=String(v??'');if(/^[\s]*[=+\-@]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
    const filas=[['Producto','Almacén','Presentación kg','Físico (sacos)','Reservado (sacos)','Disponible (sacos)'],...estado.inventario.map(r=>[r.producto,r.almacen,r.presentacion_kg??'',r.sacos_fisicos,r.sacos_reservados,r.sacos_disponibles])];
    const csv='\uFEFF'+filas.map(x=>x.map(sanitizar).join(';')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='romeros_inventario_'+new Date().toISOString().slice(0,10)+'.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function iniciar(){
    if(!token)return;
    document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>irA(b.dataset.view)));
    document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>irA(b.dataset.go)));
    $('cerrar-sesion').addEventListener('click',()=>{sessionStorage.removeItem(TOKEN_KEY);window.location.replace('/login')});
    $('btn-actualizar').addEventListener('click',async()=>{try{await cargarDatos();aviso('Información actualizada.');}catch(e){aviso(e.message,true)}});
    $('buscar-inventario').addEventListener('input',renderInventario);$('filtro-almacen').addEventListener('change',renderInventario);
    $('exportar-csv').addEventListener('click',exportarCSV);
    $('buscar-historial').addEventListener('input',renderHistorial);$('filtro-tipo-historial').addEventListener('change',renderHistorial);
    prepararFormularios();prepararConteo();
    try{
        estado.usuario=await solicitar('/api/yo');
        $('usuario-actual').textContent=estado.usuario.usuario;$('rol-actual').textContent=estado.usuario.rol;
        document.querySelector('.user-avatar').textContent=estado.usuario.usuario.slice(0,1).toUpperCase();
        if(estado.usuario.rol!=='administrador')document.querySelectorAll('.admin-only').forEach(e=>e.hidden=true);
        await cargarDatos();
        $('contenido-principal').hidden=false;
        const hash=location.hash.replace('#','');irA(vistas.includes(hash)?hash:'resumen');
    }catch(e){console.error('Error al iniciar panel:',e);aviso(e.message,true);$('contenido-principal').hidden=false;}
}
iniciar();
