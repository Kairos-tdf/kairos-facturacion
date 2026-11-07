function errorText(value) {
  if (Array.isArray(value)) return value.map(errorText).join(" · ");
  if (value && typeof value === "object")
    return Object.entries(value)
      .map(([key, item]) => `${key}: ${errorText(item)}`)
      .join("\n");
  return String(value);
}

export async function api(path, options = {}) {
  const token =
    document.cookie
      .split("; ")
      .find((part) => part.startsWith("csrftoken="))
      ?.split("=")[1] || "";
  const response = await fetch(`/api/${path}`, {
    ...options,
    headers: {
      "X-CSRFToken": token,
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });
  if (!response.ok) {
    let body;
    try {
      body = await response.json();
    } catch {
      body = {
        detail: `No se pudo completar la solicitud (${response.status}).`,
      };
    }
    const error = new Error(errorText(body));
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}

export const post = (path, data = {}) =>
  api(path, { method: "POST", body: JSON.stringify(data) });
export const patch = (path, data) =>
  api(path, { method: "PATCH", body: JSON.stringify(data) });

// Traverse every page, so selectors, totals and the calendar agree with the database.
export async function listAll(resource) {
  let path = `${resource}/`,
    items = [];
  while (path) {
    const page = await api(path);
    if (Array.isArray(page)) return page;
    items.push(...page.results);
    path = page.next
      ? new URL(page.next, window.location.origin).pathname.replace(
          /^\/api\//,
          "",
        ) + new URL(page.next, window.location.origin).search
      : null;
  }
  return items;
}
