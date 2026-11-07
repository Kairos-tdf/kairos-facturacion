<script setup>
import { ref, onMounted } from 'vue'
const clients = ref([]), invoices = ref([]), error = ref(''), message = ref('')
const batches = ref([]), plans = ref([]), alerts = ref([]), audit = ref([]), preview = ref(null)
const editing = ref(null), editReason = ref('')
const batch = ref({name:'Lote de servicios', selected:[], amounts:{}})
const plan = ref({name:'',client:'',concept:'Servicios mensuales',invoice_type:6,vat_treatment:'exempt',amount_mode:'fixed',fixed_net_amount:'',billing_day:1,billing_time:'09:00',period_offset:-1,due_days:10,next_run_at:'',active:false})
const variable = ref({plan:'',period:'',net_amount:''})
const customer = ref({name:'', document_type:80, document_number:'', vat_condition:1, address:'', email:'', active:true})
const today = new Date().toLocaleDateString('en-CA')
const invoice = ref({client:'', concept:'Servicios', period:today.slice(0,7), invoice_type:6, net_amount:'', vat_treatment:'exempt', issue_date:today,
  service_from:today, service_to:today, due_date:today, scheduled_at:`${today}T12:00`, source:'manual', external_id:''})
function csrf() { return document.cookie.split('; ').find(x => x.startsWith('csrftoken='))?.split('=')[1] || '' }
function documentTypeChanged() {
  if (customer.value.document_type === 99) {
    customer.value.document_number = '0'
    customer.value.vat_condition = 5
  } else if (customer.value.document_number === '0') {
    customer.value.document_number = ''
  }
}
async function api(path, options = {}) {
  const response = await fetch(`/api/${path}`, {...options, headers:{'X-CSRFToken':csrf(), ...(options.body instanceof FormData ? {} : {'Content-Type':'application/json'}), ...options.headers}})
  if (!response.ok) {
    let body; try { body = await response.json() } catch { body = {detail:'Respuesta no disponible'} }
    throw new Error(body.detail || JSON.stringify(body))
  }
  return response.status === 204 ? null : response.json()
}
async function load() {
  const [c, i, b, p, a, history] = await Promise.all([api('clients/'), api('invoices/'),api('batches/'),api('recurring-plans/'),api('alerts/'),api('audit/')])
  clients.value = c.results; invoices.value = i.results
  batches.value=b.results; plans.value=p.results; alerts.value=a.results; audit.value=history.results
}
async function run(action) {
  error.value = ''; message.value = ''
  try { await action(); await load() } catch(e) { error.value = e.message }
}
async function saveClient() {
  await api('clients/', {method:'POST', body:JSON.stringify(customer.value)})
  message.value = 'Cliente guardado.'
}
async function saveInvoice() {
  const data={...invoice.value, scheduled_at:new Date(invoice.value.scheduled_at).toISOString()}
  if(editing.value){
    await api(`invoices/${editing.value}/correct/`,{method:'POST',body:JSON.stringify({...data,reason:editReason.value})})
    editing.value=null; editReason.value=''; message.value='Corrección guardada y registrada en el historial.'
  }else{
    await api('invoices/', {method:'POST', body:JSON.stringify(data)})
    message.value = 'Factura programada. Se procesará al llegar la fecha.'
  }
}
function localInput(value){const d=new Date(value); return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)}
function editInvoice(i){
  for(const key of Object.keys(invoice.value)){if(i[key] !== undefined)invoice.value[key]=i[key]}
  invoice.value.scheduled_at=localInput(i.scheduled_at); editing.value=i.id; editReason.value=''
  window.scrollTo({top:0,behavior:'smooth'})
}
async function invoiceAction(i,action){
  const reason=window.prompt('Motivo de la acción (queda registrado):');if(!reason)return
  await run(()=>api(`invoices/${i.id}/${action}/`,{method:'POST',body:JSON.stringify({reason})}))
}
async function emailDecision(i,decision){
  const reason=window.prompt('Motivo y resultado de la revisión en Enviados:');if(!reason)return
  if(!window.confirm(decision==='resend'?'Se enviará otra copia a la casilla de pruebas. ¿Confirmar?':'¿Confirmar la resolución del correo?'))return
  await run(()=>api(`invoices/${i.id}/resolve-email/`,{method:'POST',body:JSON.stringify({reason,decision,confirm:true})}))
}
async function createBatch(){
  const items=batch.value.selected.map(id=>({...invoice.value,client:id,net_amount:batch.value.amounts[id] || invoice.value.net_amount}))
  const data={name:batch.value.name,scheduled_at:new Date(invoice.value.scheduled_at).toISOString(),items}
  const created=await api('batches/',{method:'POST',body:JSON.stringify(data)})
  preview.value={id:created.id,...await api(`batches/${created.id}/preview/`)}
  message.value='Lote en borrador. Revisá la vista previa antes de aprobar.'
}
async function approveBatch(b){
  const data=await api(`batches/${b.id}/preview/`)
  if(!window.confirm(`Aprobar ${data.count} facturas por ARS ${data.total} para ${new Date(data.scheduled_at).toLocaleString()}?`))return
  await api(`batches/${b.id}/approve/`,{method:'POST',body:'{}'}); message.value='Lote aprobado.'; preview.value=null
}
async function savePlan(){
  await api('recurring-plans/',{method:'POST',body:JSON.stringify({...plan.value,fixed_net_amount:plan.value.amount_mode==='fixed'?plan.value.fixed_net_amount:null,next_run_at:new Date(plan.value.next_run_at).toISOString()})})
  message.value='Regla mensual guardada. Si faltan datos o importe, quedará en revisión.'
}
async function reschedulePlan(p){
  const next=window.prompt('Próxima ejecución, formato YYYY-MM-DDTHH:mm:',localInput(p.next_run_at));if(!next)return
  await run(()=>api(`recurring-plans/${p.id}/`,{method:'PATCH',body:JSON.stringify({next_run_at:new Date(next).toISOString(),active:true})}))
}
async function approveAmount(){await api(`recurring-plans/${variable.value.plan}/amounts/`,{method:'POST',body:JSON.stringify({period:variable.value.period,net_amount:variable.value.net_amount})});message.value='Importe variable aprobado.'}
async function importCsv(event) {
  const file = event.target.files[0]; if (!file) return
  await run(async () => { const data = new FormData(); data.append('file', file); const r = await api('clients/import-csv/', {method:'POST', body:data}); message.value = `${r.imported} clientes importados.` })
  event.target.value = ''
}
onMounted(() => run(load))
</script>
<template>
  <main>
    <header><div><small>KAIROS · ADMINISTRACIÓN</small><h1>Facturación de servicios</h1></div><div><a href="/api/auth/login/?next=/">Iniciar sesión</a> · <a href="/admin/">Administración</a></div></header>
    <p class="notice">Entorno de homologación · Los comprobantes de prueba no tienen validez fiscal.</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="message" role="status">{{ message }}</p>
    <section v-if="alerts.length" class="notice"><h2>Avisos para Administración</h2><p>Si faltan datos, no se emite ni se envía. Completá lo indicado antes de continuar.</p><ul><li v-for="a in alerts" :key="a.id">{{ a.message }}</li></ul></section>
    <section><h2>Clientes</h2><form @submit.prevent="run(saveClient)">
      <label>Nombre / razón social<input v-model="customer.name" required maxlength="160"></label>
      <label>Documento<select v-model.number="customer.document_type" @change="documentTypeChanged"><option :value="80">CUIT</option><option :value="96">DNI</option><option :value="99">Consumidor final sin identificar</option></select></label>
      <label>Número<input v-model="customer.document_number" required></label>
      <label>Condición IVA · código ARCA<input type="number" v-model.number="customer.vat_condition" min="1" required></label>
      <label>Domicilio<input v-model="customer.address" required></label>
      <label>Correo<input type="email" v-model="customer.email" required></label>
      <button>Guardar cliente</button>
    </form><label class="upload">Importar clientes CSV <input type="file" accept=".csv" @change="importCsv"></label>
    <p>{{ clients.length }} clientes en esta página (máximo 100). El listado completo está disponible por API paginada.</p></section>
    <section><h2>Programar factura</h2><p>Por defecto, el servicio es exento: el total es el importe ingresado. Si seleccionás IVA 21%, se agrega al importe. Fecha y hora según tu navegador; el servidor usa Argentina.</p>
      <form @submit.prevent="run(saveInvoice)">
        <label>Cliente<select v-model="invoice.client" required><option disabled value="">Seleccionar</option><option v-for="c in clients.filter(x => x.active)" :key="c.id" :value="c.id">{{ c.name }}</option></select></label>
        <label>Tipo<select v-model.number="invoice.invoice_type"><option :value="1">Factura A</option><option :value="6">Factura B</option></select></label>
        <label>Concepto<input v-model="invoice.concept" required></label>
        <label>Período<input type="month" v-model="invoice.period" required></label>
        <label>Importe del servicio ARS (sin IVA)<input type="number" step="0.01" min="0.01" v-model="invoice.net_amount" required></label>
        <label>IVA del servicio<select v-model="invoice.vat_treatment"><option value="exempt">Exento</option><option value="vat_21">Agregar IVA 21%</option></select></label>
        <label>Fecha de emisión<input type="date" v-model="invoice.issue_date" required></label>
        <label>Servicio desde<input type="date" v-model="invoice.service_from" required></label>
        <label>Servicio hasta<input type="date" v-model="invoice.service_to" required></label>
        <label>Vencimiento de pago<input type="date" v-model="invoice.due_date" required></label>
        <label>Ejecutar el<input type="datetime-local" v-model="invoice.scheduled_at" required></label>
        <label v-if="editing">Motivo de corrección<input v-model="editReason" required minlength="5"></label>
        <button>{{editing?'Guardar corrección':'Programar emisión'}}</button>
        <button v-if="editing" type="button" @click="editing=null">Salir de corrección</button>
      </form>
    </section>
    <section><div class="row"><h2>Comprobantes</h2><button @click="run(load)">Actualizar</button></div>
      <div class="scroll"><table><thead><tr><th>ID</th><th>Concepto</th><th>Período</th><th>IVA / Total ARS</th><th>Estado</th><th>Número / CAE</th><th>Detalle</th><th>Acciones</th></tr></thead>
      <tbody><tr v-for="i in invoices" :key="i.id"><td>{{ i.id }}</td><td>{{ i.concept }}</td><td>{{ i.period }}</td><td>{{ i.vat_treatment === 'exempt' ? 'Exento' : 'IVA 21%' }}<br>{{ i.total_amount }}</td><td>{{ i.status }}<br>Correo: {{ i.email_status }}</td><td>{{ i.number || '—' }}<br>{{ i.cae }}</td><td>{{ i.last_error }} {{ i.archive_error }} {{ i.email_error }}</td><td>
        <a v-if="i.status === 'authorized'" :href="`/api/invoices/${i.id}/pdf/`">Descargar PDF</a>
        <a v-if="i.drive_url" :href="i.drive_url" target="_blank" rel="noopener">Ver en Drive</a>
        <button v-else-if="i.status === 'authorized'" @click="run(() => api(`invoices/${i.id}/archive/`, {method:'POST',body:'{}'}))">Guardar en Drive</button>
        <button v-if="i.status === 'authorized' && ['pending','not_configured','error'].includes(i.email_status)" @click="run(() => api(`invoices/${i.id}/email/`, {method:'POST',body:'{}'}))">Enviar email</button>
        <button v-if="['pending','processing','uncertain'].includes(i.status)" @click="run(() => api(`invoices/${i.id}/retry/`, {method:'POST',body:'{}'}))">Reintentar</button>
        <button v-if="['pending','rejected','blocked'].includes(i.status)" @click="editInvoice(i)">Corregir / reprogramar</button>
        <button v-if="i.number && ['uncertain','blocked','rejected'].includes(i.status)" @click="invoiceAction(i,'reconcile')">Consultar ARCA</button>
        <button v-if="['pending','blocked','rejected','uncertain'].includes(i.status)" @click="invoiceAction(i,'cancel')">Cancelar intento</button>
        <button v-if="i.email_status==='sent'" @click="emailDecision(i,'resend')">Reenviar copia</button>
        <template v-if="['uncertain','sending'].includes(i.email_status)"><button @click="emailDecision(i,'confirmed_sent')">Correo confirmado enviado</button><button @click="emailDecision(i,'confirmed_not_sent')">Confirmar no enviado</button></template>
      </td></tr><tr v-if="!invoices.length"><td colspan="8">Todavía no hay comprobantes.</td></tr></tbody></table></div>
    </section>
    <section><h2>Lotes de facturas</h2><p>Usan el concepto, período, IVA y fechas del formulario de facturación de arriba. Elegí clientes e importes; después revisá y aprobá el lote.</p>
      <label>Nombre del lote<input v-model="batch.name"></label>
      <div class="batch-clients"><div v-for="c in clients.filter(c=>c.active)" :key="c.id" class="row"><label><span><input type="checkbox" v-model="batch.selected" :value="c.id"> {{c.name}}</span></label><label>Importe sin IVA<input type="number" min="0.01" step="0.01" v-model="batch.amounts[c.id]" :placeholder="invoice.net_amount || 'Completar importe'"></label></div></div>
      <button @click="run(createBatch)">Crear borrador y ver previa</button>
      <div v-if="preview" class="notice"><h3>Vista previa · lote {{preview.id}}</h3><p>{{preview.count}} facturas · Total ARS {{preview.total}} · {{new Date(preview.scheduled_at).toLocaleString()}}</p><ul><li v-for="(item,index) in preview.items" :key="index">{{clients.find(c=>c.id===item.client)?.name}} · {{item.concept}} · {{item.period}} · {{item.vat_treatment==='exempt'?'Exento':'IVA 21%'}} · Base {{item.net_amount}}</li></ul><button @click="run(()=>approveBatch(preview))">Aprobar lote</button></div>
      <div class="scroll"><table><thead><tr><th>Lote</th><th>Fecha</th><th>Estado</th><th>Acciones</th></tr></thead><tbody><tr v-for="b in batches" :key="b.id"><td>{{b.name}}</td><td>{{new Date(b.scheduled_at).toLocaleString()}}</td><td>{{b.status}}</td><td><button @click="run(async()=>{preview={id:b.id,...await api(`batches/${b.id}/preview/`)}})">Vista previa</button><button v-if="b.status==='draft'" @click="run(()=>approveBatch(b))">Aprobar</button></td></tr></tbody></table></div>
    </section>
    <section><h2>Reglas mensuales</h2><p>Los días 29 a 31 se ajustan al último día del mes cuando corresponda. Si una ejecución queda vencida, se pausa para revisión.</p>
      <form @submit.prevent="run(savePlan)">
        <label>Nombre<input v-model="plan.name" required></label><label>Cliente<select v-model="plan.client" required><option disabled value="">Seleccionar</option><option v-for="c in clients.filter(c=>c.active)" :key="c.id" :value="c.id">{{c.name}}</option></select></label>
        <label>Concepto<input v-model="plan.concept" required></label><label>Tipo<select v-model.number="plan.invoice_type"><option :value="1">A</option><option :value="6">B</option></select></label>
        <label>IVA<select v-model="plan.vat_treatment"><option value="exempt">Exento</option><option value="vat_21">Agregar IVA 21%</option></select></label>
        <label>Importe<select v-model="plan.amount_mode"><option value="fixed">Fijo</option><option value="variable">Variable por período</option></select></label><label v-if="plan.amount_mode==='fixed'">Importe fijo sin IVA<input type="number" step="0.01" min="0.01" v-model="plan.fixed_net_amount" required></label>
        <label>Día mensual<input type="number" min="1" max="31" v-model.number="plan.billing_day" required></label><label>Hora mensual<input type="time" v-model="plan.billing_time" required></label>
        <label>Período del servicio<select v-model.number="plan.period_offset"><option :value="-1">Mes anterior</option><option :value="0">Mes actual</option></select></label><label>Días hasta vencimiento<input type="number" min="0" max="365" v-model.number="plan.due_days" required></label>
        <label>Próxima ejecución<input type="datetime-local" v-model="plan.next_run_at" required></label><label><span><input type="checkbox" v-model="plan.active"> Activar regla</span></label><button>Guardar regla</button>
      </form>
      <div class="scroll"><table><thead><tr><th>Regla</th><th>Próxima ejecución</th><th>Estado</th><th>Aviso</th><th>Acciones</th></tr></thead><tbody><tr v-for="p in plans" :key="p.id"><td>{{p.name}}</td><td>{{new Date(p.next_run_at).toLocaleString()}}</td><td>{{p.active?'Activa':'Pausada'}}</td><td>{{p.last_error}}</td><td><button @click="run(()=>api(`recurring-plans/${p.id}/`,{method:'PATCH',body:JSON.stringify({active:!p.active})}))">{{p.active?'Pausar':'Activar'}}</button><button @click="reschedulePlan(p)">Reprogramar</button></td></tr></tbody></table></div>
      <h3>Aprobar importe variable</h3><form @submit.prevent="run(approveAmount)"><label>Regla<select v-model="variable.plan" required><option disabled value="">Seleccionar</option><option v-for="p in plans.filter(p=>p.amount_mode==='variable')" :key="p.id" :value="p.id">{{p.name}}</option></select></label><label>Período<input type="month" v-model="variable.period" required></label><label>Importe sin IVA<input type="number" min="0.01" step="0.01" v-model="variable.net_amount" required></label><button>Aprobar importe</button></form>
    </section>
    <section><h2>Historial reciente</h2><div class="scroll"><table><thead><tr><th>Fecha</th><th>Acción</th><th>Registro</th><th>Usuario</th></tr></thead><tbody><tr v-for="e in audit.slice(0,20)" :key="e.id"><td>{{new Date(e.created_at).toLocaleString()}}</td><td>{{e.action}}</td><td>{{e.object_type}} {{e.object_id}}</td><td>{{e.actor || 'Sistema'}}</td></tr></tbody></table></div></section>
  </main>
</template>
