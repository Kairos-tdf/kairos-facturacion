import test from "node:test";
import assert from "node:assert/strict";
import { dateKey, localInput, toISO, monthCells } from "../src/lib/dates.js";
import { calendarEvents } from "../src/lib/calendar.js";

test("Argentina date and input stay consistent across UTC midnight", () => {
  assert.equal(dateKey("2026-12-01T01:30:00Z"), "2026-11-30");
  assert.equal(localInput("2026-12-01T01:30:00Z"), "2026-11-30T22:30");
  assert.equal(toISO("2026-11-30T22:30"), "2026-12-01T01:30:00.000Z");
});

test("calendar covers month borders and leap days with Monday first", () => {
  const feb = monthCells(2028, 1);
  assert.equal(feb.length, 42);
  assert.equal(new Date(feb[0].key).getUTCDay(), 1);
  assert.ok(feb.some((day) => day.key === "2028-02-29" && day.current));
  assert.equal(feb.filter((day) => day.current).length, 29);
  assert.equal(monthCells(2026, 10)[0].key, "2026-10-26");
});

test("approved batch is represented by its invoices, cancelled and paused work is omitted", () => {
  const at = "2026-12-01T01:30:00Z";
  const events = calendarEvents(
    [
      {
        id: 1,
        status: "pending",
        scheduled_at: at,
        concept: "Servicio",
        customer_snapshot: { name: "Cliente" },
      },
      { id: 2, status: "cancelled", scheduled_at: at },
    ],
    [
      { id: 1, status: "approved", scheduled_at: at, items: [{}] },
      {
        id: 2,
        name: "Pendiente",
        status: "draft",
        scheduled_at: at,
        items: [{}],
      },
    ],
    [
      { id: 1, active: true, next_run_at: at, name: "Mensual" },
      { id: 2, active: false, next_run_at: at },
    ],
  );
  assert.deepEqual(
    events.map((item) => item.kind),
    ["invoice", "batch", "plan"],
  );
  assert.ok(events.every((item) => item.date === "2026-11-30"));
});
