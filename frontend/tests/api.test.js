import test from "node:test";
import assert from "node:assert/strict";
import { listAll } from "../src/lib/api.js";

test("paginated reads include rows beyond the first page and ignore the remote next host", async () => {
  const previous = {
    fetch: global.fetch,
    window: global.window,
    document: global.document,
  };
  global.window = { location: { origin: "http://localhost:8081" } };
  global.document = { cookie: "" };
  const urls = [];
  global.fetch = async (url) => {
    urls.push(url);
    return {
      ok: true,
      status: 200,
      json: async () =>
        urls.length === 1
          ? {
              results: [{ id: 1 }],
              next: "http://backend:8000/api/invoices/?page=2",
            }
          : { results: [{ id: 101 }], next: null },
    };
  };
  try {
    assert.deepEqual(await listAll("invoices"), [{ id: 1 }, { id: 101 }]);
    assert.deepEqual(urls, ["/api/invoices/", "/api/invoices/?page=2"]);
  } finally {
    Object.assign(global, previous);
  }
});
