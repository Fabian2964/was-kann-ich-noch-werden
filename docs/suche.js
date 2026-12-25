// Suche über die amtlichen Berufsbenennungen, auch in weiblicher Form und ohne Umlaute.

export function normal(text) {
  return text
    .toLowerCase()
    .replaceAll("ä", "ae")
    .replaceAll("ö", "oe")
    .replaceAll("ü", "ue")
    .replaceAll("ß", "ss")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

// „Erzieher/in“ -> Erzieher, Erzieherin. „Kaufmann/-frau“ -> Kaufmann, Kauffrau.
export function formen(titel) {
  const weitere = [];
  for (const [, wort, endung] of titel.matchAll(/([\p{L}-]+)\/(-?\p{L}+)/gu)) {
    if (!endung.startsWith("-")) {
      weitere.push(endung.length <= 3 ? wort + endung : endung);
      continue;
    }
    const teil = endung.slice(1);
    if (teil === "frau") weitere.push(wort.replace(/mann$/, "frau"));
    else if (teil === "in") weitere.push(`${wort}in`);
    else {
      const stelle = wort.toLowerCase().lastIndexOf(teil.slice(0, 2).toLowerCase());
      if (stelle > 0) weitere.push(wort.slice(0, stelle) + teil);
    }
  }
  return [titel.replace(/\/-?\p{L}+/gu, ""), ...weitere];
}

export function index(titel, groesse) {
  return titel.map(([name, beruf]) => ({
    name,
    beruf,
    formen: formen(name).map(normal),
    groesse: groesse(beruf),
  }));
}

// Kleiner ist besser: exakt, Anfang des Titels, Anfang eines Worts, irgendwo im Wort.
function rang(formen, frage) {
  let bester = Infinity;
  for (const f of formen) {
    if (f === frage) return 0;
    if (f.startsWith(frage)) bester = Math.min(bester, 1);
    else if (` ${f}`.includes(` ${frage}`)) bester = Math.min(bester, 2);
    else if (frage.split(" ").every(teil => f.includes(teil))) bester = Math.min(bester, 3);
  }
  return bester;
}

export function suche(liste, text, hoechstens = 8) {
  const frage = normal(text);
  if (frage.length < 2) return [];
  return liste
    .map(e => ({ e, r: rang(e.formen, frage) }))
    .filter(x => x.r < Infinity)
    .sort(
      (a, b) =>
        a.r - b.r ||
        b.e.groesse - a.e.groesse ||
        a.e.name.length - b.e.name.length ||
        a.e.name.localeCompare(b.e.name),
    )
    .slice(0, hoechstens)
    .map(x => x.e);
}
