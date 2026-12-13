import assert from "node:assert/strict";
import test from "node:test";
import {createSingleFlight} from "../src/single-flight.mjs";

test("only one operation starts before a pending request settles", async () => {
  const run = createSingleFlight();
  let finish;
  const pending = new Promise(resolve => { finish = resolve; });
  const first = run(() => pending);
  await run(() => assert.fail("overlapping operation started"));
  finish("saved");
  assert.equal(await first, "saved");
  assert.equal(await run(() => "refreshed"), "refreshed");
});

test("a failed verification lets the user retry", async () => {
  const run = createSingleFlight();
  await assert.rejects(run(async () => { throw Error("Denied"); }), /Denied/);
  assert.equal(await run(() => "retried"), "retried");
});
