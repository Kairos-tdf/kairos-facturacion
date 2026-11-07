import { ref } from "vue";
import { api, post } from "../lib/api";
import { useBilling } from "./useBilling";
const user = ref(null),
  ready = ref(false),
  sessionError = ref("");
async function initialize() {
  try {
    const session = await api("session/");
    user.value = session.user;
    sessionError.value = "";
  } catch (failure) {
    sessionError.value = failure.message;
  } finally {
    ready.value = true;
  }
}
async function signIn(credentials) {
  const session = await post("login/", credentials);
  user.value = session.user;
}
async function signOut() {
  await post("logout/");
  user.value = null;
  useBilling().reset();
}
export function useSession() {
  return { user, ready, sessionError, initialize, signIn, signOut };
}
