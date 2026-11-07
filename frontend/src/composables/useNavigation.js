import { ref } from "vue";
const current = ref(window.location.hash.slice(1).split("?")[0] || "/inicio");
const selection = ref(null);
window.addEventListener("hashchange", () => {
  current.value = window.location.hash.slice(1).split("?")[0] || "/inicio";
});
export function useNavigation() {
  function go(path, value = null) {
    selection.value = value;
    current.value = path;
    window.location.hash = path;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  return { current, selection, go };
}
