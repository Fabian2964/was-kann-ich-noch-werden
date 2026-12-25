import * as R from "./rechnen.js";
import { index, suche } from "./suche.js";

const $ = id => document.getElementById(id);
const BEISPIELE = [
  ["Journalist/in", "92414"],
  ["Pflegefachkraft", "81302"],
  ["Bankkaufmann/-frau", "72112"],
  ["Mechatroniker/in", "26112"],
  ["Lehrer/in", "84124"],
  ["Einzelhandelskaufmann/-frau", "62102"],
];
const ERSTE = 6;

function el(name, eigenschaften = {}, ...kinder) {
  const e = document.createElement(name);
  for (const [k, v] of Object.entries(eigenschaften)) k in e ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...kinder.filter(k => k != null));
  return e;
}
function svg(name, eigenschaften = {}, ...kinder) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [k, v] of Object.entries(eigenschaften)) e.setAttribute(k, v);
  e.append(...kinder);
  return e;
}

let B, V, G, W, S, Q; // Berufe, Verwandte, Regionen, Wechsel, Stand, Werte
let titel = [];
let beruf = null;
let gewaehlterTitel = "";
let alleZeigen = false;

async function lade() {
  const hole = async pfad => {
    const a = await fetch(pfad);
    if (!a.ok) throw new Error(`${pfad}: ${a.status}`);
    return a.json();
  };
  let namen;
  [B, namen, V, G, W, S, Q] = await Promise.all(
    ["berufe", "titel", "verwandt", "regionen", "wechsel", "stand"]
      .map(n => `daten/${n}.json`)
      .concat("werte.json")
      .map(hole),
  );
  for (const [k, stand] of Object.entries(S.stand)) Q.quellen[k].stand = stand;
  titel = index(namen, k => (B[k].a?.[0] ?? 0) + (B[k].s?.[0] ?? 0));
}

// ---------- Region ----------

const region = () => +$("land").value || 0;
const ort = () => $("kreis").value || $("land").value || "D";
const inRegion = () => (region() ? `in ${landname()}` : "in Deutschland");
const landname = () => (region() === 10 ? "Saarland" : G.laender[$("land").value]);
const nachfrage = (k, r = region()) => R.nachfrage(B[k], k, r, G.engpass);

function fuelleKreise() {
  const land = $("land").value;
  const kreise = Object.entries(G.kreise)
    .filter(([a]) => a.startsWith(land))
    .sort((a, b) => a[1].localeCompare(b[1], "de"));
  $("kreisfeld").hidden = !land || kreise.length < 2;
  $("kreis").replaceChildren(
    el("option", { value: "", textContent: "Ganzes Land" }),
    ...(land ? kreise : []).map(([value, textContent]) => el("option", { value, textContent })),
  );
}

// ---------- Suche ----------

let treffer = [];
let aktiv = -1;

function schliesse() {
  $("treffer").hidden = true;
  $("beruf").setAttribute("aria-expanded", "false");
  $("beruf").removeAttribute("aria-activedescendant");
  aktiv = -1;
}
function markiere(i) {
  aktiv = i;
  [...$("treffer").children].forEach((li, j) => li.setAttribute("aria-selected", String(j === i)));
  $("beruf").setAttribute("aria-activedescendant", `treffer-${i}`);
  $("treffer").children[i].scrollIntoView({ block: "nearest" });
}
function zeigeTreffer() {
  const text = $("beruf").value;
  treffer = suche(titel, text);
  aktiv = -1;
  $("beruf").removeAttribute("aria-activedescendant");
  $("treffer").replaceChildren(
    ...treffer.map((t, i) =>
      el(
        "li",
        {
          id: `treffer-${i}`,
          role: "option",
          "aria-selected": "false",
          onpointerdown: e => e.preventDefault(),
          onclick: () => waehle(t.beruf, t.name),
        },
        el("span", { textContent: t.name }),
        el("small", { textContent: R.NIVEAUS[t.beruf[4]] }),
      ),
    ),
  );
  $("treffer").hidden = !treffer.length;
  $("beruf").setAttribute("aria-expanded", String(!!treffer.length));
  $("suche-status").textContent =
    text.trim().length < 2
      ? ""
      : treffer.length
        ? `${treffer.length} ${treffer.length === 1 ? "Vorschlag" : "Vorschläge"}`
        : "Kein Beruf gefunden. Versuchen Sie einen allgemeineren Begriff.";
}

function waehle(k, name, springe = true) {
  beruf = k;
  gewaehlterTitel = name;
  alleZeigen = false;
  $("beruf").value = name;
  $("suche-status").textContent = "";
  schliesse();
  zeige();
  if (springe) {
    $("titel").focus({ preventScroll: true });
    $("ergebnis").scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
    });
  }
}

// ---------- Bausteine ----------

const ENGPASS = { engpass: "Engpass", beobachtung: "Unter Beobachtung", kein: "Kein Engpass" };

const stellentext = n =>
  n.stellen == null ? "keine Angabe" : n.stellen === 1 ? "1 Stelle" : `${R.zahl(n.stellen)} Stellen`;
function jeStelleText(n) {
  if (n.stellen < 10 || n.jeStelle == null) return null;
  const je = R.kommazahl(n.jeStelle);
  return `${je === "1" ? "1 Arbeitsloser" : `${je} Arbeitslose`} je Stelle`;
}
function engpasstext(n) {
  if (!n.engpass) return "Engpass nicht bewertet";
  return `${ENGPASS[n.engpass]} ${n.ebene === "land" ? "in der Berufsgruppe" : "(bundesweit)"}`;
}
const wert = (name, inhalt, ...zusatz) =>
  el(
    "div",
    {},
    el("dt", { textContent: name }),
    el(
      "dd",
      {},
      el("strong", { textContent: inhalt }),
      ...zusatz.filter(Boolean).map(textContent => el("span", { textContent })),
    ),
  );
const kompetenzen = (nummern, klasse) =>
  el(
    "ul",
    { className: `kompetenzen ${klasse}` },
    ...nummern.map(i => el("li", { textContent: V.kompetenzen[i] })),
  );
const kiText = b => (b.ki ? R.KI[b.ki[0]] : "nicht bewertet");
const beispielsatz = (b, ausser) => {
  const t = b.t.filter(x => x !== ausser);
  return t.length ? `z. B. ${t.join(", ")}` : "";
};

function einzelheiten(v, r) {
  const b = B[v.k];
  const eigen = B[beruf];
  const n = nachfrage(v.k, r);
  const abstand = R.gehaltsabstand(eigen.w, b.w);
  const feld = R.feldgehalt(v.k, ort(), G);
  const a = R.aehnlichkeit(v.a);
  return [
    el(
      "dl",
      { className: "werte" },
      wert("Mittleres Gehalt", R.euro(b.w), abstand?.text),
      wert(
        `Gefragt ${r === 0 ? "in Deutschland" : inRegion()}`,
        stellentext(n),
        jeStelleText(n),
        engpasstext(n),
      ),
      wert("Ihr Können", a.text, `${R.NIVEAUS[v.k[4]]}-Niveau`),
      wert("KI", kiText(b)),
    ),
    el("h4", { textContent: "Das bringen Sie wahrscheinlich mit" }),
    kompetenzen(v.g.slice(0, 4), "da"),
    v.n.length ? el("h4", { textContent: "Das käme neu hinzu" }) : null,
    v.n.length ? kompetenzen(v.n.slice(0, 3), "neu") : null,
    el("p", { className: "hinweis", textContent: R.weg(+beruf[4], +v.k[4]) }),
    b.r
      ? el("p", {
          className: "hinweis geschuetzt",
          textContent: `Gesetzlich geschützt, etwa ${b.r}: Dafür ist ein bestimmter Abschluss Pflicht.`,
        })
      : null,
    feld && ort() !== "D"
      ? el("p", {
          className: "hinweis",
          textContent: `Im Berufsfeld „${feld.feld}“ liegt das mittlere Gehalt hier bei ${R.euro(feld.ort)}, bundesweit bei ${R.euro(feld.bund)}.`,
        })
      : null,
  ];
}

// ---------- Ergebnis ----------

const verwandte = () => (V.berufe[beruf] ?? []).map(([k, a, g, n]) => ({ k, a, g, n }));

function zeigeAusgangspunkt() {
  const b = B[beruf];
  const n = nachfrage(beruf);
  $("titel").textContent = gewaehlterTitel;
  $("gruppe").textContent = `${b.n}, ${R.NIVEAUS[beruf[4]]}-Niveau`;
  $("eigen").replaceChildren(
    wert("Mittleres Gehalt", b.w ? R.euro(b.w) : "keine Angabe", b.w ? "brutto im Monat, Vollzeit" : null),
    wert(`Gefragt ${inRegion()}`, stellentext(n), jeStelleText(n), beruf[4] === "1" ? null : engpasstext(n)),
    wert("KI", kiText(b)),
  );
  const feld = R.feldgehalt(beruf, ort(), G);
  $("eigen-feld").hidden = !feld || ort() === "D";
  if (feld)
    $("eigen-feld").textContent = `Im Berufsfeld „${feld.feld}“ liegt das mittlere Gehalt ${
      $("kreis").value ? `hier (${G.kreise[ort()]})` : inRegion()
    } bei ${R.euro(feld.ort)}, bundesweit bei ${R.euro(feld.bund)}.`;
  $("grob").hidden = !b.g;
}

function zeigeWegweiser(liste) {
  const wahl = R.wegweiser(beruf, liste, B, nachfrage);
  const arten = [
    ["nah", "Am nächsten dran", "Die größte Überschneidung mit Ihrem Können."],
    ["gehalt", "Mehr Gehalt", "Der höchste Verdienst unter den ähnlichsten Berufen."],
    [
      "gefragt",
      "Am stärksten gefragt",
      `Hier kommen ${wahl.bundesweit ? "bundesweit" : inRegion()} die wenigsten Arbeitslosen auf eine Stelle.`,
    ],
  ];
  const karten = arten
    .filter(([art]) => wahl[art])
    .map(([art, dach, warum], i) => {
      const b = B[wahl[art].k];
      return el(
        "article",
        { className: `karte ${art}` },
        el("p", { className: "dach", textContent: `${i + 1}. ${dach}` }),
        el("h3", { textContent: b.n }),
        el("p", { className: "hinweis", textContent: beispielsatz(b) }),
        el("p", { textContent: warum }),
        ...(([werte, ...rest]) => [werte, el("div", { className: "rest" }, ...rest)])(
          einzelheiten(wahl[art], art === "gefragt" && wahl.bundesweit ? 0 : undefined).filter(Boolean),
        ),
      );
    });
  $("wegweiser").replaceChildren(...karten);
  const fehlt = [];
  if (!wahl.gehalt && karten.length)
    fehlt.push("Unter den ähnlichsten Berufen auf Ihrem Niveau zahlt keiner im Mittel deutlich mehr.");
  if (wahl.bundesweit && region())
    fehlt.push(`Weil ${inRegion()} zu wenige Stellen gemeldet sind, zählt bei „gefragt“ ganz Deutschland.`);
  $("wegweiser-text").textContent = karten.length
    ? ["Jede Karte folgt einer klaren Regel, keine ist eine Empfehlung für Sie persönlich.", ...fehlt].join(
        " ",
      )
    : "Für diesen Beruf finden wir keinen belastbaren Vergleich. Wählen Sie eine ähnliche Berufsbezeichnung.";
  return wahl;
}

function zeigeBild(liste, wahl) {
  const eigenes = B[beruf].w;
  const breite = Math.max(280, $("bild").clientWidth);
  const hoehe = 320;
  const rand = { l: 62, r: 16, o: 14, u: 40 };
  const loehne = [...liste.map(v => B[v.k].w), eigenes].filter(Boolean);
  const schritt = Math.max(...loehne) - Math.min(...loehne) > 3000 ? 1000 : 500;
  const unten = Math.floor((Math.min(...loehne) - 100) / schritt) * schritt;
  const oben = Math.ceil((Math.max(...loehne) + 100) / schritt) * schritt;
  // Logarithmisch, weil sich die meisten Berufe am unteren Ende drängen.
  const nah = Math.log(Math.max(...liste.map(v => v.a)));
  const fern = Math.log(Math.min(...liste.map(v => v.a)));
  const x = a => rand.l + 20 + ((Math.log(a) - fern) / (nah - fern || 1)) * (breite - rand.l - rand.r - 40);
  const y = w => rand.o + ((oben - w) / (oben - unten)) * (hoehe - rand.o - rand.u);
  const bild = svg("svg", { viewBox: `0 0 ${breite} ${hoehe}`, "aria-hidden": "true" });
  for (let w = unten; w <= oben; w += schritt)
    bild.append(
      svg("line", { x1: rand.l, x2: breite - rand.r, y1: y(w), y2: y(w), class: "raster" }),
      svg("text", { x: rand.l - 8, y: y(w) + 5, "text-anchor": "end" }, R.euro(w)),
    );
  bild.append(
    svg("text", { x: rand.l, y: hoehe - 10 }, "entfernter verwandt"),
    svg("text", { x: breite - rand.r, y: hoehe - 10, "text-anchor": "end" }, "ähnlicher →"),
  );
  const nummern = [wahl.nah, wahl.gehalt, wahl.gefragt].filter(Boolean).map(v => v.k);
  const punkte = [...liste].sort((a, b) => nummern.includes(a.k) - nummern.includes(b.k) || a.a - b.a);
  for (const v of punkte) {
    const nummer = nummern.indexOf(v.k) + 1;
    const stelle = { x: x(v.a), y: y(B[v.k].w) };
    bild.append(
      svg(
        "g",
        { class: nachfrage(v.k).engpass === "engpass" ? "engpass" : "", "data-k": v.k },
        svg("circle", { cx: stelle.x, cy: stelle.y, r: nummer ? 13 : 9 }),
        ...(nummer ? [svg("text", { x: stelle.x, y: stelle.y + 5, "text-anchor": "middle" }, nummer)] : []),
        svg("title", {}, `${B[v.k].n}: ${R.euro(B[v.k].w)}`),
      ),
    );
  }
  if (eigenes)
    bild.append(
      svg("line", { x1: rand.l, x2: breite - rand.r, y1: y(eigenes), y2: y(eigenes), class: "eigen" }),
      svg("text", { x: rand.l + 6, y: y(eigenes) - 7, class: "eigen" }, "Ihr Beruf heute"),
    );
  bild.addEventListener("click", e => {
    const k = e.target.closest("[data-k]")?.dataset.k;
    if (k) oeffne(k);
  });
  $("bild").replaceChildren(
    bild,
    el(
      "figcaption",
      { className: "hinweis" },
      el("span", { className: "punkt engpass" }),
      "Engpassberuf ",
      el("span", { className: "punkt" }),
      "andere. Die Höhe zeigt das mittlere Gehalt, die Zahlen stehen für Ihre Richtungen oben.",
    ),
  );
}

function oeffne(k) {
  alleZeigen = true;
  $("niveau").checked = false;
  zeigeListe();
  const d = document.querySelector(`#liste [data-k="${k}"] details`);
  d.open = true;
  d.querySelector("summary").focus({ preventScroll: true });
  d.scrollIntoView({ block: "center" });
}

function zeigeListe() {
  const nach = document.querySelector("[name=sortierung]:checked").value;
  let liste = verwandte();
  if ($("niveau").checked) liste = liste.filter(v => v.k[4] === beruf[4]);
  liste = R.sortiere(liste, nach, B, nachfrage);
  const sichtbar = alleZeigen ? liste : liste.slice(0, ERSTE);
  const zeilen = sichtbar.map(v => {
    const b = B[v.k];
    const n = nachfrage(v.k);
    const abstand = R.gehaltsabstand(B[beruf].w, b.w);
    const angabe = {
      nah: R.aehnlichkeit(v.a).text,
      gehalt: abstand?.text ?? "",
      gefragt: [stellentext(n), jeStelleText(n)].filter(Boolean).join(", "),
      ki: kiText(b),
    }[nach];
    return el(
      "li",
      { "data-k": v.k },
      el(
        "details",
        {},
        el(
          "summary",
          {},
          el("span", { className: "name", textContent: b.n }),
          el("strong", { textContent: R.euro(b.w) }),
          el(
            "small",
            {},
            [R.NIVEAUS[v.k[4]], angabe].filter(Boolean).join(" · "),
            n.engpass === "engpass" && nach !== "gefragt" ? el("em", { textContent: "Engpass" }) : null,
          ),
        ),
        el("p", { className: "hinweis", textContent: beispielsatz(b) }),
        ...einzelheiten(v).filter(Boolean),
      ),
    );
  });
  $("liste").replaceChildren(...zeilen);
  $("liste-status").textContent = liste.length
    ? `${sichtbar.length} von ${liste.length} Berufen`
    : "Auf Ihrem Niveau gibt es keinen verwandten Beruf mit belastbaren Zahlen.";
  $("mehr").hidden = sichtbar.length === liste.length;
}

function zeigePraxis() {
  const gruppe = W.von[beruf.slice(0, 3)];
  $("praxis").hidden = !gruppe;
  if (!gruppe) return;
  const [gesamt, geblieben, ziele] = gruppe;
  const name = W.gruppen[beruf.slice(0, 3)];
  const anteil = n => Math.round((n / gesamt) * 100);
  $("praxis-text").textContent =
    `Von ${R.zahl(gesamt)} Arbeitslosen, die eine Stelle in der Berufsgruppe „${name}“ suchten und eine Arbeit fanden, ` +
    `blieben ${anteil(geblieben)} Prozent in der Gruppe. Die häufigsten anderen Ziele:`;
  const oben = ziele.slice(0, 5);
  $("praxis-liste").replaceChildren(
    ...oben.map(([k, n]) => {
      const balken = el("span", {});
      balken.style.width = `${(n / oben[0][1]) * 100}%`;
      return el(
        "li",
        {},
        el("span", { className: "name", textContent: W.gruppen[k] }),
        el("strong", { textContent: `${R.kommazahl((n / gesamt) * 100)} %` }),
        el("span", { className: "spur" }, balken),
      );
    }),
  );
  $("praxis-hinweis").textContent =
    `Bundesweit, Stand ${R.monat(S.stand.wechsel)}. Wer direkt aus einem Job heraus wechselt, ist nicht erfasst.`;
}

function zeige() {
  if (!beruf) return;
  const liste = verwandte();
  $("ergebnis").hidden = false;
  zeigeAusgangspunkt();
  const wahl = zeigeWegweiser(liste);
  $("alle").hidden = !liste.length;
  if (liste.length) {
    zeigeBild(liste, wahl);
    zeigeListe();
  }
  zeigePraxis();
  const p = new URLSearchParams({ beruf, titel: gewaehlterTitel });
  if (region()) p.set("ort", ort());
  try {
    history.replaceState(null, "", `#${p}`);
  } catch {
    // In manchen eingebetteten Rahmen gesperrt. Die Seite funktioniert auch ohne Adresse.
  }
}

function ausAdresse() {
  const p = new URLSearchParams(location.hash.slice(1));
  const o = p.get("ort") ?? "";
  if (G.laender[o.slice(0, 2)]) {
    $("land").value = o.slice(0, 2);
    fuelleKreise();
    if (G.kreise[o]) $("kreis").value = o;
  }
  const k = p.get("beruf");
  if (!B[k]) return;
  // Den Titel nur übernehmen, wenn er wirklich zu diesem Beruf gehört.
  const name = [...titel, ...BEISPIELE.map(([name, beruf]) => ({ name, beruf }))].find(
    t => t.beruf === k && t.name === p.get("titel"),
  )?.name;
  waehle(k, name ?? B[k].t[0] ?? B[k].n, false);
}

function zeigeQuellen() {
  $("quellen").replaceChildren(
    ...Object.values(Q.quellen).map(q =>
      el(
        "li",
        {},
        el("a", { href: q.url, textContent: q.titel }),
        el("span", {
          textContent: `${q.zweck}. Stand ${R.monat(q.stand)}, erscheint ${q.rhythmus}. ${q.lizenz}.`,
        }),
      ),
    ),
  );
  const [j, m, t] = S.geprueft.split("-");
  $("geprueft").textContent = `Zuletzt auf neue Zahlen geprüft am ${+t}.${+m}.${j}.`;
  const alt = R.veraltet(Q.quellen, S.stand, new Date());
  if (alt.length) {
    $("warnung").hidden = false;
    $("warnung").textContent =
      `Diese Zahlen sind älter als vorgesehen: ${alt.map(k => Q.quellen[k].zweck).join("; ")}. Bitte nutzen Sie sie nur als Anhaltspunkt.`;
  }
}

function verbinde() {
  $("land").append(
    ...Object.entries(G.laender)
      .sort((a, b) => a[1].localeCompare(b[1], "de"))
      .map(([value, textContent]) => el("option", { value, textContent })),
  );
  $("beispiele").append(
    ...BEISPIELE.map(([name, k]) =>
      el("button", { type: "button", textContent: name, onclick: () => waehle(k, name) }),
    ),
  );
  $("form").addEventListener("submit", e => {
    e.preventDefault();
    if (treffer.length) waehle(treffer[Math.max(aktiv, 0)].beruf, treffer[Math.max(aktiv, 0)].name);
  });
  $("beruf").addEventListener("input", zeigeTreffer);
  $("beruf").addEventListener("focus", () => $("beruf").select());
  $("beruf").addEventListener("blur", schliesse);
  $("beruf").addEventListener("keydown", e => {
    if (e.key === "Escape") schliesse();
    if ($("treffer").hidden || !treffer.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = treffer.length;
      markiere(e.key === "ArrowDown" ? (aktiv + 1) % n : (aktiv - 1 + n) % n);
    }
  });
  $("land").addEventListener("change", () => {
    fuelleKreise();
    zeige();
  });
  $("kreis").addEventListener("change", zeige);
  $("niveau").addEventListener("change", zeigeListe);
  document.querySelectorAll("[name=sortierung]").forEach(r => r.addEventListener("change", zeigeListe));
  $("mehr").addEventListener("click", () => {
    alleZeigen = true;
    zeigeListe();
    $("liste").children[ERSTE]?.querySelector("summary").focus();
  });
  $("drucken").addEventListener("click", () => window.print());
  $("teilen").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      $("teilen-status").textContent = "Link kopiert.";
    } catch {
      $("teilen-status").textContent = "Bitte kopieren Sie die Adresse aus der Adresszeile.";
    }
  });
  // Bei Einbettung nur die Höhe melden.
  if (parent !== window)
    new ResizeObserver(() =>
      parent.postMessage({ hoehe: document.documentElement.scrollHeight }, "*"),
    ).observe(document.body);
}

try {
  await lade();
  verbinde();
  zeigeQuellen();
  ausAdresse();
  document.documentElement.dataset.bereit = "1";
} catch (fehler) {
  console.error(fehler);
  $("warnung").hidden = false;
  $("warnung").textContent = "Die Daten konnten nicht geladen werden. Bitte laden Sie die Seite neu.";
}
