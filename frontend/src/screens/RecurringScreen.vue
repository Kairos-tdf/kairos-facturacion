<script setup>
import { ref } from "vue";
import { post, patch } from "../lib/api";
import { useBilling } from "../composables/useBilling";
import { useNavigation } from "../composables/useNavigation";
import { dateKey, localInput, toISO, formatDate, money } from "../lib/dates";
import UiCard from "../components/UiCard.vue";
import StatusBadge from "../components/StatusBadge.vue";
import EmptyState from "../components/EmptyState.vue";
import MessageEditor from "../components/MessageEditor.vue";
import ServiceDetailsFields from "../components/ServiceDetailsFields.vue";
const { data, run, busy } = useBilling(),
  { selection } = useNavigation();
const editing = ref(null),
  open = ref(false);
const fresh = () => ({
  name: "",
  client: "",
  concept: "Servicios mensuales",
  invoice_type: 6,
  vat_treatment: "exempt",
  amount_mode: "fixed",
  fixed_net_amount: "",
  billing_day: 1,
  billing_time: "09:00",
  period_offset: -1,
  due_days: 10,
  next_run_at: `${dateKey()}T09:00`,
  active: false,
  email_subject: "",
  email_body: "",
  service_location: "",
  contract_reference: "",
  payment_terms: "",
});
const form = ref(fresh()),
  amount = ref({ plan: "", period: dateKey().slice(0, 7), net_amount: "" });
function edit(plan = null) {
  form.value = plan
    ? {
        ...Object.fromEntries(
          Object.keys(fresh()).map((key) => [key, plan[key]]),
        ),
        next_run_at: localInput(plan.next_run_at),
      }
    : fresh();
  editing.value = plan?.id || null;
  open.value = true;
}
async function save() {
  const payload = {
    ...form.value,
    fixed_net_amount:
      form.value.amount_mode === "fixed" ? form.value.fixed_net_amount : null,
    next_run_at: toISO(form.value.next_run_at),
  };
  const result = await run(
    () =>
      editing.value
        ? patch(`recurring-plans/${editing.value}/`, payload)
        : post("recurring-plans/", payload),
    "Regla mensual guardada. Si falta información, no se emitirá y aparecerá un aviso.",
  );
  if (result.ok) {
    open.value = false;
    editing.value = null;
  }
}
async function approveAmount() {
  const result = await run(
    () =>
      post(`recurring-plans/${amount.value.plan}/amounts/`, {
        period: amount.value.period,
        net_amount: amount.value.net_amount,
      }),
    "Importe del período aprobado.",
  );
  if (result.ok) amount.value.net_amount = "";
}
if (selection.value?.plan) edit(selection.value.plan);
</script>
<template>
  <div class="page-title">
    <div>
      <p class="eyebrow">AUTOMATIZACIONES</p>
      <h1>Facturación recurrente</h1>
      <p>Reglas mensuales con importes fijos o variables aprobados.</p>
    </div>
    <button class="button" @click="edit()">+ Nueva regla</button>
  </div>
  <UiCard
    v-if="open"
    :title="editing ? 'Editar regla mensual' : 'Crear regla mensual'"
    description="Si el día no existe en un mes, se utiliza el último día. Una ejecución vencida se pausa para revisión."
    ><form @submit.prevent="save">
      <label
        >Nombre de la regla<input
          v-model="form.name"
          required
          maxlength="160" /></label
      ><label
        >Cliente<select v-model.number="form.client" required>
          <option value="" disabled>Seleccionar cliente</option>
          <option
            v-for="client in data.clients.filter((c) => c.active)"
            :key="client.id"
            :value="client.id"
          >
            {{ client.name }}
          </option>
        </select></label
      ><label class="span-2"
        >Concepto<input v-model="form.concept" required /></label
      ><label
        >Comprobante<select v-model.number="form.invoice_type">
          <option :value="6">Factura B</option>
          <option :value="1">Factura A</option>
        </select></label
      ><label
        >IVA<select v-model="form.vat_treatment">
          <option value="exempt">Exento</option>
          <option value="vat_21">Agregar IVA 21%</option>
        </select></label
      ><label
        >Tipo de importe<select v-model="form.amount_mode">
          <option value="fixed">Fijo</option>
          <option value="variable">Variable por período</option>
        </select></label
      ><label v-if="form.amount_mode === 'fixed'"
        >Neto mensual · ARS<input
          type="number"
          step="0.01"
          min="0.01"
          v-model="form.fixed_net_amount"
          required /></label
      ><label
        >Día del mes<input
          type="number"
          min="1"
          max="31"
          v-model.number="form.billing_day"
          required /></label
      ><label
        >Hora · Argentina<input
          type="time"
          v-model="form.billing_time"
          required /></label
      ><label
        >Período facturado<select v-model.number="form.period_offset">
          <option :value="-1">Mes anterior</option>
          <option :value="0">Mes actual</option>
        </select></label
      ><label
        >Días hasta el vencimiento<input
          type="number"
          min="0"
          max="365"
          v-model.number="form.due_days"
          required /></label
      ><label
        >Primera / próxima ejecución<input
          type="datetime-local"
          v-model="form.next_run_at"
          required /></label
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="form.active" /> Activar esta
        regla</label
      >
      <MessageEditor v-model="form" />
      <ServiceDetailsFields v-model="form" />
      <div class="form-actions full">
        <button type="button" class="button secondary" @click="open = false">
          Cerrar</button
        ><button class="button" :disabled="busy">Guardar regla</button>
      </div>
    </form></UiCard
  ><UiCard title="Reglas mensuales"
    ><div v-if="data.plans.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Regla / cliente</th>
            <th>Importe neto</th>
            <th>Próxima ejecución</th>
            <th>Estado</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="plan in data.plans" :key="plan.id">
            <td>
              <strong>{{ plan.name }}</strong
              ><small>{{
                data.clients.find((c) => c.id === plan.client)?.name
              }}</small
              ><small v-if="plan.last_error" class="danger-text">{{
                plan.last_error
              }}</small>
            </td>
            <td>
              {{
                plan.amount_mode === "fixed"
                  ? money(plan.fixed_net_amount)
                  : "Variable · requiere aprobación"
              }}
            </td>
            <td>{{ formatDate(plan.next_run_at) }}</td>
            <td><StatusBadge :status="plan.active ? 'active' : 'paused'" /></td>
            <td>
              <div class="table-actions">
                <button class="text-button" @click="edit(plan)">
                  Editar / reprogramar</button
                ><button
                  class="text-button"
                  :disabled="busy"
                  @click="
                    run(
                      () =>
                        patch(`recurring-plans/${plan.id}/`, {
                          active: !plan.active,
                        }),
                      plan.active ? 'Regla pausada.' : 'Regla activada.',
                    )
                  "
                >
                  {{ plan.active ? "Pausar" : "Activar" }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <EmptyState
      v-else
      icon="repeat"
      title="Sin reglas mensuales"
      text="Creá una regla para automatizar un servicio habitual." /></UiCard
  ><UiCard
    title="Aprobar importe variable"
    description="Sin un importe aprobado para el período, la regla no genera la factura."
    ><form @submit.prevent="approveAmount">
      <label
        >Regla<select v-model="amount.plan" required>
          <option value="" disabled>Seleccionar regla variable</option>
          <option
            v-for="plan in data.plans.filter(
              (p) => p.amount_mode === 'variable',
            )"
            :key="plan.id"
            :value="plan.id"
          >
            {{ plan.name }}
          </option>
        </select></label
      ><label
        >Período del servicio<input
          type="month"
          v-model="amount.period"
          required /></label
      ><label
        >Neto aprobado · ARS<input
          type="number"
          step="0.01"
          min="0.01"
          v-model="amount.net_amount"
          required /></label
      ><button class="button" :disabled="busy">Aprobar importe</button>
    </form></UiCard
  >
</template>
