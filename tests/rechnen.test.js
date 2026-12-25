import assert from "node:assert/strict";
import { test } from "node:test";
import * as R from "../docs/rechnen.js";
import { formen, index, suche } from "../docs/suche.js";

test("Gehaltsabstand erst ab 3 Prozent", () => {
  assert.equal(R.gehaltsabstand(4000, 4100).art, "gleich");
  assert.equal(R.gehaltsabstand(4000, 4500).text, "500 € mehr");
  assert.equal(R.gehaltsabstand(4000, 3500).text, "500 € weniger");
  assert.equal(R.gehaltsabstand(undefined, 3500), null);
});

test("Nachfrage: Land vor Bund, Pflege vor Berufsgruppe", () => {
  const b = { a: [100, 30], s: [50, 10], e: 1.6 };
  assert.deepEqual(R.nachfrage(b, "11112", 1, { 1112: [2.1] }), {
    stellen: 10,
    arbeitslose: 30,
    jeStelle: 3,
    engpass: "engpass",
    ebene: "land",
  });
  assert.equal(R.nachfrage(b, "11112", 1, {}).engpass, "beobachtung");
  assert.equal(R.nachfrage(b, "81302", 1, { 8132: [0], 81302: [2.5] }).engpass, "engpass");
  assert.equal(R.nachfrage({}, "11112", 1, {}).engpass, null);
});

const berufe = {
  10002: { n: "Eigener", w: 3000 },
  20002: { n: "Nah", w: 2900, x: 5 },
  30002: { n: "Reich", w: 5000, x: 9 },
  40002: { n: "Gesucht", w: 3100, x: 0.5 },
  50004: { n: "Zu hoch", w: 9000, x: 0.1 },
  60003: { n: "Führungskraft: Chef", w: 9000, x: 0.1 },
  70002: { n: "Zu fern", w: 9900, x: 0.1 },
};
const liste = [
  ["20002", 0.9],
  ["50004", 0.8],
  ["60003", 0.7],
  ["30002", 0.5],
  ["40002", 0.4],
  ["70002", 0.08],
].map(([k, a]) => ({ k, a }));

test("Wegweiser folgt den drei Regeln", () => {
  const n = k => ({ stellen: 20, jeStelle: berufe[k].x });
  const w = R.wegweiser("10002", liste, berufe, n);
  assert.deepEqual([w.nah.k, w.gehalt.k, w.gefragt.k, w.bundesweit], ["20002", "30002", "40002", false]);
});

test("Zu wenige Stellen im Land: Nachfrage bundesweit", () => {
  const n = (k, r) => ({ stellen: r === 0 ? 20 : 3, jeStelle: berufe[k].x });
  const w = R.wegweiser("10002", liste, berufe, n);
  assert.deepEqual([w.gefragt.k, w.bundesweit], ["40002", true]);
});

test("Alter der Quellen", () => {
  const q = { a: { maxAlterMonate: 3 }, b: {} };
  const s = { a: "2026-11", b: "2001-01" };
  assert.deepEqual(R.veraltet(q, s, new Date(2027, 1, 28)), []);
  assert.deepEqual(R.veraltet(q, s, new Date(2027, 2, 1)), ["a"]);
});

test("Suche findet weibliche Formen, Umlaute und exakte Treffer zuerst", () => {
  assert.ok(formen("Bankkaufmann/-frau").includes("Bankkauffrau"));
  assert.ok(formen("Erzieher/in").includes("Erzieherin"));
  const titel = index(
    [
      ["Bäckereiverkäufer/in", "1"],
      ["Bäcker/in", "2"],
      ["Großbäcker/in", "3"],
    ],
    () => 1,
  );
  assert.deepEqual(
    suche(titel, "Bäckerin").map(t => t.beruf),
    ["2", "3"],
  );
  assert.equal(suche(titel, "baecker")[0].beruf, "2");
  assert.deepEqual(suche(titel, "b"), []);
});

test("Kein zweiter Vorschlag mit demselben Kompetenzprofil", () => {
  const doppelt = liste.map(v => ({ ...v, g: [v.k === "30002" ? "20002" : v.k], n: [] }));
  const w = R.wegweiser("10002", doppelt, berufe, k => ({ stellen: 20, jeStelle: berufe[k].x }));
  assert.equal(w.gehalt.k, "40002");
});
