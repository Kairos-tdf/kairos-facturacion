<script setup>
import { ref, watch } from "vue";
import { post } from "../lib/api";
import { useSession } from "../composables/useSession";
import { useNavigation } from "../composables/useNavigation";
import AppIcon from "../components/AppIcon.vue";
const props = defineProps({ signup: Boolean });
const emit = defineEmits(["authenticated"]);
const { signIn, sessionError } = useSession(),
  { go } = useNavigation();
const form = ref({
  username: "",
  password: "",
  name: "",
  email: "",
  confirmation: "",
});
const busy = ref(false),
  error = ref(""),
  success = ref(""),
  visiblePassword = ref(false);
watch(
  () => props.signup,
  () => {
    error.value = "";
    success.value = "";
    form.value.password = "";
    form.value.confirmation = "";
  },
);
async function submit() {
  error.value = "";
  success.value = "";
  busy.value = true;
  try {
    if (props.signup) {
      if (form.value.password !== form.value.confirmation)
        throw new Error("Las contraseñas no coinciden.");
      const result = await post("signup/", {
        username: form.value.username,
        name: form.value.name,
        email: form.value.email,
        password: form.value.password,
      });
      success.value = result.detail;
      form.value.password = "";
      form.value.confirmation = "";
    } else {
      await signIn({
        username: form.value.username,
        password: form.value.password,
      });
      form.value.password = "";
      emit("authenticated");
    }
  } catch (failure) {
    error.value = failure.message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <div class="auth-layout">
    <aside class="auth-story">
      <a href="#/ingresar" class="brand"
        ><span class="brand-mark">K</span
        ><span><strong>KAIROS</strong><small>Facturación</small></span></a
      >
      <div class="auth-story-content">
        <span class="auth-kicker">MENOS TAREAS. MÁS TIEMPO.</span>
        <h1>Tu facturación,<br />bien organizada.</h1>
        <p>
          Clientes, comprobantes y programación en un solo lugar. Con el control
          que tu equipo necesita.
        </p>
        <div class="auth-calendar-art" aria-hidden="true">
          <div class="art-top">
            <span>NOVIEMBRE</span><AppIcon name="calendar" />
          </div>
          <div class="art-days">
            <span
              v-for="day in 21"
              :key="day"
              :class="{ highlighted: [4, 12, 18].includes(day) }"
              >{{ day }}</span
            >
          </div>
          <div class="art-invoice">
            <AppIcon name="check" />
            <div>
              <strong>Todo en orden</strong
              ><small>Planificá. Revisá. Confirmá.</small>
            </div>
          </div>
        </div>
      </div>
      <span class="auth-story-footer"
        >Herramientas que acompañan tu trabajo.</span
      >
    </aside>
    <main class="auth-main">
      <div class="auth-form-card">
        <p class="eyebrow">KAIROS · ESPACIO DE TRABAJO</p>
        <h1>{{ signup ? "Crear una cuenta" : "Bienvenido de nuevo" }}</h1>
        <p class="muted">
          {{
            signup
              ? "Solicitá acceso para formar parte del equipo."
              : "Ingresá para continuar con tu facturación."
          }}
        </p>
        <div v-if="error || sessionError" class="feedback error" role="alert">
          {{ error || sessionError }}
        </div>
        <div v-if="success" class="feedback success" role="status">
          {{ success }}
        </div>
        <form v-if="!success" class="auth-form" @submit.prevent="submit">
          <label v-if="signup"
            >Nombre y apellido<input
              v-model="form.name"
              required
              maxlength="150"
              autocomplete="name" /></label
          ><label v-if="signup"
            >Correo de trabajo<input
              type="email"
              v-model="form.email"
              required
              autocomplete="email" /></label
          ><label
            >Usuario<input
              v-model="form.username"
              required
              maxlength="150"
              autocomplete="username"
              autocapitalize="none"
              spellcheck="false" /></label
          ><label
            >Contraseña
            <div class="password-field">
              <input
                :type="visiblePassword ? 'text' : 'password'"
                v-model="form.password"
                required
                :minlength="signup ? 12 : undefined"
                maxlength="256"
                :autocomplete="signup ? 'new-password' : 'current-password'"
              /><button
                type="button"
                :aria-label="
                  visiblePassword ? 'Ocultar contraseña' : 'Mostrar contraseña'
                "
                @click="visiblePassword = !visiblePassword"
              >
                {{ visiblePassword ? "Ocultar" : "Mostrar" }}
              </button>
            </div>
            <small v-if="signup"
              >Mínimo 12 caracteres. Evitá datos personales y contraseñas
              comunes.</small
            ></label
          ><label v-if="signup"
            >Confirmar contraseña<input
              :type="visiblePassword ? 'text' : 'password'"
              v-model="form.confirmation"
              required
              minlength="12"
              maxlength="256"
              autocomplete="new-password"
          /></label>
          <p v-if="signup" class="auth-help">
            Tu cuenta quedará pendiente. Un administrador deberá activarla y
            asignarle permisos antes de que puedas acceder.
          </p>
          <button class="button full-width" :disabled="busy">
            {{
              busy
                ? "Procesando…"
                : signup
                  ? "Solicitar acceso"
                  : "Iniciar sesión"
            }}<AppIcon name="arrow" />
          </button>
        </form>
        <p class="auth-switch">
          {{ signup ? "¿Ya tenés una cuenta?" : "¿Todavía no tenés acceso?" }}
          <a
            :href="signup ? '#/ingresar' : '#/registro'"
            @click.prevent="go(signup ? '/ingresar' : '/registro')"
            >{{ signup ? "Iniciar sesión" : "Crear una cuenta" }}</a
          >
        </p>
        <p v-if="!signup" class="auth-help">
          Si olvidaste tu contraseña, pedile al administrador que la
          restablezca.
        </p>
        <div class="auth-environment">
          <span></span> Entorno de homologación · sin validez fiscal
        </div>
      </div>
    </main>
  </div>
</template>
