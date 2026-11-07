import { reactive, readonly, ref } from "vue";
import { listAll } from "../lib/api";

const data = reactive({
  clients: [],
  invoices: [],
  batches: [],
  plans: [],
  alerts: [],
  audit: [],
  templates: [],
});
const loading = ref(false),
  busy = ref(false),
  error = ref(""),
  notice = ref(""),
  needsLogin = ref(false);
const resources = {
  clients: "clients",
  invoices: "invoices",
  batches: "batches",
  plans: "recurring-plans",
  alerts: "alerts",
  audit: "audit",
  templates: "email-templates",
};

async function refresh() {
  loading.value = true;
  try {
    const entries = await Promise.all(
      Object.entries(resources).map(async ([key, resource]) => [
        key,
        await listAll(resource),
      ]),
    );
    entries.forEach(([key, value]) => {
      data[key] = value;
    });
    needsLogin.value = false;
  } catch (failure) {
    needsLogin.value = [401, 403].includes(failure.status);
    throw failure;
  } finally {
    loading.value = false;
  }
}

async function run(action, success = "", reload = true) {
  if (busy.value) return { ok: false, skipped: true };
  busy.value = true;
  error.value = "";
  notice.value = "";
  try {
    const result = await action();
    if (reload) await refresh();
    notice.value = success;
    return { ok: true, result };
  } catch (failure) {
    error.value = failure.message;
    return { ok: false };
  } finally {
    busy.value = false;
  }
}

export function useBilling() {
  return {
    data: readonly(data),
    loading,
    busy,
    error,
    notice,
    needsLogin,
    refresh,
    run,
    reset() {
      Object.keys(data).forEach((key) => {
        data[key] = [];
      });
      error.value = "";
      notice.value = "";
      needsLogin.value = false;
    },
  };
}
