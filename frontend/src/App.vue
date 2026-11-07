<script setup>
import { computed, onMounted, ref } from "vue";
import { useBilling } from "./composables/useBilling";
import { useNavigation } from "./composables/useNavigation";
import AppIcon from "./components/AppIcon.vue";
import DashboardScreen from "./screens/DashboardScreen.vue";
import ClientsScreen from "./screens/ClientsScreen.vue";
import InvoicesScreen from "./screens/InvoicesScreen.vue";
import BatchesScreen from "./screens/BatchesScreen.vue";
import CalendarScreen from "./screens/CalendarScreen.vue";
import RecurringScreen from "./screens/RecurringScreen.vue";
import ActivityScreen from "./screens/ActivityScreen.vue";
import TemplatesScreen from "./screens/TemplatesScreen.vue";
import AuthScreen from "./screens/AuthScreen.vue";
import { useSession } from "./composables/useSession";
const { user, ready, initialize, signOut } = useSession();
const { data, busy, loading, error, notice, needsLogin, refresh, run } =
    useBilling(),
  { current, go } = useNavigation();
const mobileOpen = ref(false);
const routes = [
  {
    path: "/inicio",
    label: "Resumen",
    icon: "home",
    component: DashboardScreen,
  },
  {
    path: "/clientes",
    label: "Clientes",
    icon: "clients",
    component: ClientsScreen,
  },
  {
    path: "/facturas",
    label: "Facturas",
    icon: "invoice",
    component: InvoicesScreen,
  },
  {
    path: "/calendario",
    label: "Calendario",
    icon: "calendar",
    component: CalendarScreen,
  },
  {
    path: "/lotes",
    label: "Lotes e importaciones",
    icon: "batch",
    component: BatchesScreen,
  },
  {
    path: "/recurrencias",
    label: "Reglas mensuales",
    icon: "repeat",
    component: RecurringScreen,
  },
  {
    path: "/plantillas",
    label: "Plantillas de correo",
    icon: "mail",
    component: TemplatesScreen,
  },
  {
    path: "/actividad",
    label: "Avisos e historial",
    icon: "history",
    component: ActivityScreen,
  },
];
const activeRoute = computed(() =>
  routes.find((route) => route.path === current.value),
);
function navigate(path) {
  go(path);
  mobileOpen.value = false;
}
function focusMain() {
  document.getElementById("main-content")?.focus();
}
async function authenticated() {
  go("/inicio");
  await run(refresh, "", false);
}
async function logout() {
  const result = await run(signOut, "", false);
  if (result.ok) go("/ingresar");
}
onMounted(async () => {
  await initialize();
  if (user.value) await run(refresh, "", false);
});
</script>
<template>
  <div v-if="!ready" class="loading-state session-loading" role="status">
    Cargando Kairos…
  </div>
  <AuthScreen
    v-else-if="!user || ['/ingresar', '/registro'].includes(current)"
    :signup="current === '/registro'"
    @authenticated="authenticated"
  />
  <template v-else
    ><a class="skip-link" href="#main-content" @click.prevent="focusMain"
      >Saltar al contenido</a
    >
    <div class="app-shell">
      <aside class="sidebar" :class="{ 'is-open': mobileOpen }">
        <a href="#/inicio" class="brand" @click.prevent="navigate('/inicio')"
          ><span class="brand-mark">K</span
          ><span><strong>KAIROS</strong><small>Facturación</small></span></a
        >
        <p class="nav-label">ESPACIO DE TRABAJO</p>
        <nav aria-label="Navegación principal">
          <a
            v-for="route in routes"
            :key="route.path"
            :href="`#${route.path}`"
            :class="{ active: current === route.path }"
            :aria-current="current === route.path ? 'page' : undefined"
            @click.prevent="navigate(route.path)"
            ><AppIcon :name="route.icon" /><span>{{ route.label }}</span
            ><span
              v-if="route.path === '/actividad' && data.alerts.length"
              class="nav-count"
              >{{ data.alerts.length }}</span
            ></a
          >
        </nav>
        <div class="sidebar-bottom">
          <div class="environment-dot"><span></span> Entorno de pruebas</div>
          <p>
            Comprobantes sin validez fiscal.<br />Correos sólo a la casilla de
            pruebas.
          </p>
          <a href="/admin/" class="admin-link">Administración de accesos ↗</a>
        </div>
      </aside>
      <div
        v-if="mobileOpen"
        class="sidebar-overlay"
        @click="mobileOpen = false"
      ></div>
      <div class="workspace">
        <header class="topbar">
          <div class="button-group">
            <button
              class="menu-toggle text-button"
              aria-label="Abrir o cerrar menú"
              :aria-expanded="mobileOpen"
              @click="mobileOpen = !mobileOpen"
            >
              ☰</button
            ><span class="breadcrumb"
              >Kairos <span>/</span>
              <strong>{{
                activeRoute?.label || "Página no encontrada"
              }}</strong></span
            >
          </div>
          <div class="button-group">
            <span class="environment-badge">Homologación ARCA</span
            ><button
              class="text-button"
              :disabled="busy || loading"
              @click="run(refresh)"
            >
              {{ loading ? "Actualizando…" : "Actualizar" }}</button
            ><span class="login-link">{{ user.name }}</span
            ><button class="text-button" :disabled="busy" @click="logout">
              Salir
            </button>
          </div>
        </header>
        <main id="main-content" tabindex="-1" :aria-busy="busy || loading">
          <div v-if="error" class="feedback error" role="alert">
            {{ error }}
            <a v-if="needsLogin" href="#/ingresar"
              >Iniciar sesión para continuar</a
            >
          </div>
          <div v-if="notice" class="feedback success" role="status">
            {{ notice }}
          </div>
          <div
            v-if="data.alerts.length && current !== '/actividad'"
            class="attention-banner"
          >
            <span
              ><strong>{{ data.alerts.length }} avisos pendientes.</strong>
              Revisá los datos antes de continuar.</span
            ><button class="text-button" @click="navigate('/actividad')">
              Revisar →
            </button>
          </div>
          <div
            v-if="loading && !data.clients.length"
            class="loading-state"
            role="status"
          >
            Cargando información…
          </div>
          <div v-if="needsLogin" class="login-state">
            <AppIcon name="invoice" />
            <h1>Tu facturación, organizada</h1>
            <p>
              Iniciá sesión para acceder a clientes, comprobantes y calendario.
            </p>
            <a class="button" href="#/ingresar">Iniciar sesión</a>
          </div>
          <component
            :is="activeRoute.component"
            v-else-if="activeRoute"
            :key="current"
          />
          <section v-else class="empty-state">
            <h1>Página no encontrada</h1>
            <button class="button" @click="navigate('/inicio')">
              Volver al resumen
            </button>
          </section>
        </main>
        <footer class="app-footer">
          Kairos · Facturación de servicios <span>Hora de Argentina · ARS</span>
        </footer>
      </div>
    </div></template
  >
</template>
