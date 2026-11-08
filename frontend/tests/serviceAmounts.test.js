import test from "node:test";
import assert from "node:assert/strict";
import { serviceNet } from "../src/lib/serviceAmounts.js";

test("hour amounts round half up without floating-point drift", () => {
  assert.equal(serviceNet("16.00", "1500.00"), "24000.00");
  assert.equal(serviceNet("1.01", "0.50"), "0.51");
  assert.equal(serviceNet("2.67", "0.50"), "1.34");
  for (const [hours, rate] of [
    ["", "10"],
    ["-1", "10"],
    ["0", "10"],
    ["1.001", "10"],
  ])
    assert.equal(serviceNet(hours, rate), "");
});
