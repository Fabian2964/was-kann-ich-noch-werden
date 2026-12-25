// Auswahl und Einordnung, ohne Zugriff auf die Seite. Getestet in tests/rechnen.test.js.

export const NIVEAUS = { 1: "Helfer", 2: "Fachkraft", 3: "Spezialist", 4: "Experte" };

export const KI = [
  "kaum betroffen",
  "wenig betroffen",
  "teilweise betroffen",
  "teilweise betroffen",
  "stark betroffen",
  "sehr stark betroffen",
];

const ganze = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 });
const eine = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
export const zahl = n => ganze.format(n);
export const kommazahl = n => (n >= 10 ? ganze : eine).format(n);
// Gerundet auf 10 Euro: Die Quelle ist eine Stichprobe, einzelne Euro täuschen Genauigkeit vor.
export const euro = n => `${ganze.format(Math.round(n / 10) * 10)} €`;

export function gehaltsabstand(eigenes, ziel) {
  if (eigenes == null || ziel == null) return null;
  const unterschied = Math.round(ziel / 10) * 10 - Math.round(eigenes / 10) * 10;
  // Unter 3 Prozent liegt der Unterschied im Bereich der Unschärfe einer Stichprobe.
  if (Math.abs(unterschied) < eigenes * 0.03) return { art: "gleich", text: "etwa wie bisher" };
  return unterschied > 0
    ? { art: "mehr", text: `${euro(unterschied)} mehr` }
    : { art: "weniger", text: `${euro(-unterschied)} weniger` };
}

export function aehnlichkeit(wert) {
  if (wert >= 0.5) return { stufe: 4, text: "sehr ähnlich" };
  if (wert >= 0.3) return { stufe: 3, text: "ähnlich" };
  if (wert >= 0.2) return { stufe: 2, text: "teilweise ähnlich" };
  return { stufe: 1, text: "entfernt verwandt" };
}

// region: 0 = Deutschland, 1 bis 16 = Länder in amtlicher Reihenfolge
export function nachfrage(beruf, kennung, region, engpassLaender) {
  const stellen = beruf.s?.[region] ?? null;
  const arbeitslose = beruf.a?.[region] ?? null;
  // Pflegeberufe bewertet die BA eigens (Schlüssel mit fünf Stellen), sonst gilt die Berufsgruppe.
  const jeLand = engpassLaender[kennung] ?? engpassLaender[kennung.slice(0, 3) + kennung[4]];
  const land = region ? (jeLand?.[region - 1] ?? null) : null;
  const wert = land ?? beruf.e ?? null;
  return {
    stellen,
    arbeitslose,
    jeStelle: stellen && arbeitslose != null ? arbeitslose / stellen : null,
    engpass: wert == null ? null : wert >= 2 ? "engpass" : wert >= 1.5 ? "beobachtung" : "kein",
    ebene: land != null ? "land" : wert != null ? "bund" : null,
  };
}

// Gehalt im Berufsfeld: die feinste Ebene, für die es im Ort und bundesweit einen Wert gibt.
export function feldgehalt(kennung, ort, regionen) {
  for (const laenge of [4, 3, 2]) {
    const feld = kennung.slice(0, laenge);
    const werte = regionen.entgelt[feld];
    if (werte?.[ort] != null && werte.D != null)
      return { feld: regionen.felder[feld], ort: werte[ort], bund: werte.D };
  }
  return null;
}

const leitend = name => /^(Aufsicht|Führungskraft): /.test(name);

// Drei Vorschläge nach je einer klaren Regel. Jeder Beruf kommt höchstens einmal vor.
export function wegweiser(kennung, liste, berufe, nachfrageVon) {
  const eigen = Math.max(2, +kennung[4]);
  const passend = unten =>
    liste.filter(v => +v.k[4] >= unten && +v.k[4] <= eigen + 1 && !leitend(berufe[v.k].n));
  let auswahl = passend(eigen);
  if (auswahl.length < 3) auswahl = passend(eigen - 1);
  // Nur die ähnlichsten: Ein hohes Gehalt allein macht keinen naheliegenden Wechsel.
  const grenze = Math.max(0.07, (auswahl[0]?.a ?? 0) / 5);
  auswahl = auswahl.filter((v, i) => i < 3 || v.a >= grenze).slice(0, 12);
  const eigenes = berufe[kennung].w;
  const vergeben = new Set();
  const nimm = v => (v && vergeben.add(v), v ?? null);
  // Berufe mit demselben Kompetenzprofil (etwa zwei Fachpflegen) wären zweimal derselbe Vorschlag.
  const profil = v => String([v.g, v.n]);
  const frei = () =>
    auswahl.filter(v => ![...vergeben].some(x => x.k === v.k || (v.g && profil(x) === profil(v))));

  const nah = nimm(auswahl[0]);
  const gehalt = nimm(
    frei()
      .filter(v => eigenes == null || gehaltsabstand(eigenes, berufe[v.k].w)?.art === "mehr")
      .sort((a, b) => berufe[b.k].w - berufe[a.k].w)[0],
  );
  // Zu wenige Stellen in der Region: Dann zählt die Nachfrage im ganzen Land.
  const gefragtIn = region =>
    frei()
      .map(v => ({ v, n: nachfrageVon(v.k, region) }))
      .filter(x => x.n.stellen >= 10 && x.n.jeStelle != null)
      .sort((a, b) => a.n.jeStelle - b.n.jeStelle)[0]?.v;
  const regional = gefragtIn();
  const gefragt = nimm(regional ?? gefragtIn(0));
  return { nah, gehalt, gefragt, bundesweit: !regional && !!gefragt };
}

export function sortiere(liste, nach, berufe, nachfrageVon) {
  const wert = {
    nah: v => -v.a,
    gehalt: v => -(berufe[v.k].w ?? 0),
    gefragt: v => {
      const n = nachfrageVon(v.k);
      return n.stellen >= 10 && n.jeStelle != null ? n.jeStelle : Infinity;
    },
    ki: v => berufe[v.k].ki?.[1] ?? Infinity,
  }[nach];
  return liste
    .map(v => [wert(v), v])
    .sort((a, b) => (a[0] === b[0] ? b[1].a - a[1].a : a[0] - b[0]))
    .map(x => x[1]);
}

// Was das Anforderungsniveau laut Klassifikation der Berufe in der Regel voraussetzt.
export function weg(eigen, ziel) {
  const voraussetzung = {
    2: "eine mindestens zweijährige Berufsausbildung",
    3: "einen Meister, Techniker, Bachelor oder eine vergleichbare Weiterbildung",
    4: "ein mindestens vierjähriges Studium oder vergleichbare Erfahrung",
  }[ziel];
  const start =
    ziel > eigen
      ? "Eine Stufe höher als Ihr Beruf."
      : ziel < eigen
        ? "Eine Stufe unter Ihrem Beruf."
        : "Gleiches Niveau wie Ihr Beruf.";
  return `${start} Üblich ist ${voraussetzung}.`;
}

// ---------- Aktualität ----------

const MONATE = [
  "Januar",
  "Februar",
  "März",
  "April",
  "Mai",
  "Juni",
  "Juli",
  "August",
  "September",
  "Oktober",
  "November",
  "Dezember",
];
export const monat = stand => `${MONATE[+stand.slice(5, 7) - 1]} ${stand.slice(0, 4)}`;

export function alterMonate(stand, heute) {
  return (heute.getFullYear() - +stand.slice(0, 4)) * 12 + heute.getMonth() + 1 - +stand.slice(5, 7);
}

export function veraltet(quellen, staende, heute) {
  return Object.entries(quellen)
    .filter(([k, q]) => q.maxAlterMonate && alterMonate(staende[k], heute) > q.maxAlterMonate)
    .map(([k]) => k);
}
