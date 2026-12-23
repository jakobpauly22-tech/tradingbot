"use strict";
// Oberfläche des Tageslaufs. Zeigt nur fertige Daten aus dem Hauptprogramm; Texte kommen ausschließlich als Textknoten in die Seite.
const NS = "http://www.w3.org/2000/svg";
const TOENE = ["#0B5A6B", "#2F7F8F", "#5A9FAC", "#86BCC6", "#3E6B57", "#6C9A85", "#9DBFB0", "#7A6A3E", "#A8965F", "#C9BC90"];
const $ = id => document.getElementById(id);
let D = null, siegel = "", stand = "", gezeigteNotiz = null, tot = false, neuLaden = false;
let gewaehltesBuch = null, nurWichtig = false, gezeigtesErgebnis = Number(sessionStorage.getItem("ergebnis")) || null;

// Fensterkennung übersteht F5, ein zweites Fenster bekommt eine eigene und wird abgewiesen
const fenster = sessionStorage.getItem("fenster") || crypto.randomUUID();
sessionStorage.setItem("fenster", fenster);

function el(art, eigenschaften = {}, ...kinder) {
  const e = document.createElement(art);
  for (const [n, w] of Object.entries(eigenschaften)) {
    if (w === null || w === undefined || w === false) continue;
    if (n === "klick") e.addEventListener("click", w);
    else if (n === "klasse") e.className = w;
    else e.setAttribute(n, w === true ? "" : w);
  }
  e.append(...kinder.flat().filter(k => k !== null && k !== undefined && k !== false).map(k => typeof k === "string" ? k.replace(/ (?=[%€$×])/g, "\u00a0") : k));   // Einheit bleibt bei der Zahl
  return e;
}
function svg(art, eigenschaften = {}, ...kinder) {
  const e = document.createElementNS(NS, art);
  for (const [n, w] of Object.entries(eigenschaften)) e.setAttribute(n, w);
  e.append(...kinder);
  return e;
}
const karte = (...k) => el("section", {klasse: "karte"}, ...k);
const knopf = (text, klick, klasse = "") => el("button", {type: "button", klasse: "knopf " + klasse, klick}, text);

// --- Verbindung ---------------------------------------------------------------------------------------------------------
async function holen() {
  const r = await fetch("/daten", {headers: {"X-Fenster": fenster, "X-Stand": stand}, cache: "no-store"});
  if (r.status === 403 || r.status === 409) { ausgesperrt(await r.text()); return; }
  if (!r.ok) throw new Error("daten");
  siegel = r.headers.get("X-Siegel") || siegel;
  if (r.status === 200) { stand = r.headers.get("X-Stand") || ""; D = await r.json(); zeichnen(); }
}
async function auftrag(name, inhalt = {}) {
  let x;
  try {
    const r = await fetch("/auftrag", {method: "POST", headers: {"Content-Type": "application/json", "X-Siegel": siegel, "X-Fenster": fenster},
      body: JSON.stringify({auftrag: name, inhalt}), cache: "no-store"});
    x = r.ok ? await r.json() : {ok: false, text: await r.text()};
  } catch { x = {ok: false, text: "Keine Antwort vom Programm."}; }
  if (!x.ok && x.text) notiz(x.text, false);
  await holen().catch(() => {});
  return x;
}
async function takt() {
  let pause = 1500;
  try { await holen(); fehlversuche = 0; } catch { if (++fehlversuche >= 4) ausgesperrt("Das Programm ist beendet. Du kannst dieses Fenster schließen."); }
  if (D && D.vorgang) pause = 500;
  if (!tot) setTimeout(takt, pause);
}
let fehlversuche = 0;
function ausgesperrt(text) {
  tot = true; D = null;
  for (const i of ["vorgang", "offen", "notiz"]) $(i).hidden = true;
  $("schritte").replaceChildren();
  $("seite").replaceChildren(karte(el("h1", {}, "Hier geht es nicht weiter"), el("p", {}, text)));
}

// --- Rahmen ---------------------------------------------------------------------------------------------------------------
function ort() { const [seite, wert, offen] = decodeURIComponent(location.hash.slice(1)).split("/"); return {seite: seite || "buecher", wert, offen: offen === "offen"}; }
function notiz(text, ok = true) {
  const n = $("notiz");
  n.textContent = text; n.className = "notiz" + (ok ? "" : " schlecht"); n.hidden = false;
  clearTimeout(notiz.uhr); notiz.uhr = setTimeout(() => { n.hidden = true; }, ok ? 6000 : 12000);
}
function begriff(name, text = name) {
  const t = D.erklaerungen[name];
  if (!t) return text;
  const b = el("button", {type: "button", klasse: "begriff", "aria-describedby": "erklaerung"}, text);
  const zeigen = () => {
    const k = $("erklaerung"), r = b.getBoundingClientRect();
    k.textContent = t; k.hidden = false;
    const breite = document.documentElement.clientWidth;
    k.style.left = Math.max(12, Math.min(r.left, breite - k.offsetWidth - 12)) + "px";
    const oben = r.bottom + k.offsetHeight + 12 < innerHeight ? r.bottom + 8 : r.top - k.offsetHeight - 8;
    k.style.top = Math.max(8, Math.min(oben, innerHeight - k.offsetHeight - 8)) + "px";     // nie über den Rand
  };
  const weg = () => { $("erklaerung").hidden = true; };
  b.addEventListener("click", e => { e.stopPropagation(); zeigen(); });
  b.addEventListener("mouseenter", zeigen); b.addEventListener("focus", zeigen);
  b.addEventListener("mouseleave", weg); b.addEventListener("blur", weg);
  return b;
}
function frage(titel, inhalt, ja, tun, klasse = "haupt") {
  const d = $("frage"), zurueck = knopf("Abbrechen", () => d.close());
  const los = knopf(ja, () => { los.disabled = true; d.close(); tun(); }, klasse);
  d.replaceChildren(el("h2", {}, titel), ...[inhalt].flat(), el("div", {klasse: "knopfzeile"}, zurueck, los));
  d.showModal(); zurueck.focus();
}
const SEITEN = {buecher: seiteBuecher, buch: seiteBuch, vorschlaege: seiteVorschlaege, freigeben: seiteFreigeben, protokoll: seiteProtokoll};
const SCHRITTE = [["buecher", () => "1. Bücher"], ["vorschlaege", () => `2. Vorschläge (${D.vorschlaege.length})`], ["freigeben", () => "3. Freigeben"], ["protokoll", () => "Protokoll"]];

function zeichnen() {
  if (!D || tot) return;
  $("erklaerung").hidden = true;
  $("band").hidden = !D.kopf.band; $("band").replaceChildren(D.kopf.band, D.vorschau ? vorschauWahl() : "");
  $("datum").textContent = D.kopf.datum + ", " + D.kopf.konto;
  const o = ort(), aktiv = o.seite === "buch" ? "buecher" : o.seite;
  $("schritte").replaceChildren(...SCHRITTE.map(([s, t]) => el("a", {href: "#" + s, "aria-current": s === aktiv ? "step" : null}, t())));
  $("offen").hidden = !D.noch_offen.length;
  $("offen").textContent = "Noch nicht freigegeben, Frist heute 24 Uhr: " + D.noch_offen.join("; ") + ".";
  auswahlBereinigen();
  if (D.ergebnis && D.ergebnis.nr !== gezeigtesErgebnis) {     // nach dem Senden, auch in einem neu geöffneten Fenster
    gezeigtesErgebnis = D.ergebnis.nr; sessionStorage.setItem("ergebnis", String(gezeigtesErgebnis));
    if (o.seite !== "freigeben") { location.hash = "freigeben"; return; }
  }
  const v = $("vorgang");
  v.hidden = !D.vorgang;
  if (D.vorgang) v.replaceChildren(D.vorgang.text, D.vorgang.gesamt ? el("progress", {max: D.vorgang.gesamt, value: D.vorgang.fertig}) : "");
  if (D.notiz && D.notiz.nr !== gezeigteNotiz) {
    if (gezeigteNotiz !== null && D.notiz.ok) notiz(D.notiz.text);
    gezeigteNotiz = D.notiz.nr;
  } else if (gezeigteNotiz === null) gezeigteNotiz = D.notiz ? D.notiz.nr : 0;
  const tippt = document.activeElement && ["INPUT", "SELECT"].includes(document.activeElement.tagName) && $("seite").contains(document.activeElement);
  if (tippt && zeichnen.ort === location.hash) return;      // Eingaben nicht unter den Fingern austauschen
  const offene = new Set([...document.querySelectorAll("details[open]")].map(d => d.dataset.name));
  const oben = scrollY, gleich = zeichnen.ort === location.hash;
  $("seite").replaceChildren(...(SEITEN[o.seite] || seiteBuecher)(o.wert).flat().filter(Boolean));
  if (gleich) { document.querySelectorAll("details").forEach(d => { if (offene.has(d.dataset.name)) d.open = true; }); scrollTo(0, oben); }
  else scrollTo(0, 0);
  if (o.offen && !gleich) document.querySelectorAll("details").forEach(d => { d.open = true; });      // Bilder der Vorschau
  zeichnen.ort = location.hash;
}
function klapp(name, ...kinder) { const d = el("details", {}, el("summary", {}, name), ...kinder); d.dataset.name = name; return d; }
function kasten(h) { return h ? el("div", {klasse: h.art === "fehler" ? "fehler" : h.art === "info" ? "gut" : "hinweis"}, el("b", {}, h.text), h.genauer ? klapp("Genauer", el("p", {}, h.genauer)) : null,
  h.einzeln && h.einzeln.length ? klapp("Genauer", ...h.einzeln.map(([n, t]) => el("p", {}, el("b", {}, n + ": "), t))) : null) : null; }

function vorschauWahl() {                                    // nur in der Vorschau (tools/oberflaeche_vorschau.py)
  const s = el("select", {"aria-label": "Zustand der Vorschau"}, D.vorschau.zustaende.map(([k, t]) => el("option", {value: k, selected: k === D.vorschau.zustand}, t)));
  s.addEventListener("change", () => { auswahl.clear(); auswahlSpeichern(); gezeigtesErgebnis = null; auftrag("vorschau", {zustand: s.value}); });
  return s;
}

// --- Verlauf ----------------------------------------------------------------------------------------------------------------
const tage = t => Date.parse(t + "T00:00:00Z") / 864e5;
const kurz = t => { const d = new Date(t + "T00:00:00Z"); return d.getUTCDate() + ". " + ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."][d.getUTCMonth()]; };
const pz = x => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toLocaleString("de-DE") + " %";
function linie(punkte, x, y, farbe, breite) {
  return svg("polyline", {points: punkte.map(p => x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1)).join(" "), fill: "none", stroke: farbe, "stroke-width": breite,
    "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke"});
}
function diagramm(b) {
  const alle = D.buecher.filter(x => x.linie.length > 1), werte = [...alle.flatMap(x => x.linie), ...b.linie_welt];
  if (!werte.length) return el("p", {klasse: "leise"}, "Es gibt noch keinen Verlauf.");
  const zeiten = werte.map(p => tage(p[0])), von = Math.min(...zeiten), bis = Math.max(...zeiten, von + 1);
  let unten = Math.min(0, ...werte.map(p => p[1])), oben = Math.max(0, ...werte.map(p => p[1]));
  const spanne = Math.max(oben - unten, 0.5), schritt = [0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50].find(s => spanne / s <= 5) || 100;
  unten -= spanne * 0.06; oben += spanne * 0.06;
  const x = t => (tage(t) - von) / (bis - von) * 760, y = w => 220 - (w - unten) / (oben - unten) * 220;
  const striche = [];
  for (let i = Math.ceil(unten / schritt); i * schritt <= oben; i++) striche.push(+(i * schritt).toFixed(2));
  const bild = svg("svg", {viewBox: "0 0 760 220", preserveAspectRatio: "none", role: "img", "aria-label": `Verlauf ${b.name} ${b.rendite}, Welt-ETF ${b.welt}`},
    ...striche.map(w => svg("line", {x1: 0, x2: 760, y1: y(w), y2: y(w), stroke: w ? "#E3E9EB" : "#8C9BA3", "stroke-width": 1, "vector-effect": "non-scaling-stroke", ...(w ? {} : {"stroke-dasharray": "4 4"})})),
    ...alle.filter(z => z.id !== b.id).map(z => linie(z.linie, x, y, "#C3CFD4", 1.5)),
    linie(b.linie_welt, x, y, "#D08A1D", 2.5), linie(b.linie, x, y, "#0B5A6B", 3.5));
  const skala = el("div", {klasse: "skala", "aria-hidden": "true"}, striche.map(w => { const s = el("span", {}, w ? pz(w) : "Start"); s.style.top = (y(w) / 220 * 100) + "%"; return s; }));
  const achse = el("div", {klasse: "zeitachse", "aria-hidden": "true"});
  const daten = [...new Set(werte.map(p => p[0]))].sort();
  [0, 1 / 3, 2 / 3, 1].forEach((a, i) => {
    const t = daten[Math.round(a * (daten.length - 1))], s = el("span", {}, kurz(t));
    if (i === 3) s.style.right = "0"; else s.style.left = (x(t) / 760 * 100) + "%";
    if (i === 0 || i === 3 || daten.length > 8) achse.append(s);
  });
  return el("div", {klasse: "bild"}, el("div", {}, bild, achse), skala);
}
function funke(b) {
  if (b.linie.length < 2) return el("span", {klasse: "klein"}, "–");
  const w = b.linie.map(p => p[1]), u = Math.min(...w), o = Math.max(...w, u + 0.01), n = b.linie.length - 1;
  return svg("svg", {viewBox: "0 0 160 40", class: "funke", "aria-hidden": "true"}, svg("polyline", {points: w.map((v, i) => (i / n * 160).toFixed(1) + "," + (38 - (v - u) / (o - u) * 36).toFixed(1)).join(" "),
    fill: "none", stroke: b.echt ? "#D08A1D" : "#0B5A6B", "stroke-width": 2}));
}

// --- 1. Bücher ----------------------------------------------------------------------------------------------------------------
function lagezeile() {
  const l = D.lage;
  return l.art === "ok" ? el("p", {klasse: "leise"}, l.text) : kasten(l);
}
function seiteBuecher() {
  const b = D.buecher.find(x => x.id === gewaehltesBuch) || D.buecher.find(x => !x.echt) || D.buecher[0];
  const kopf = el("div", {klasse: "reihe"}, el("div", {}, el("h1", {}, "So laufen deine Bücher"), D.lage.art === "ok" ? lagezeile() : null), D.vorschlaege.length ? el("a", {href: "#vorschlaege", klasse: "knopf haupt"}, D.vorschlaege.length === 1 ? "Einen Vorschlag ansehen" : D.vorschlaege.length + " Vorschläge ansehen") : null);
  const teile = [kopf, D.lage.art === "ok" ? null : lagezeile(), ...D.fehler.map(f => el("div", {klasse: "hinweis"}, f)),
    ...D.buchhinweise.map(kasten)];
  if (b) teile.push(karte(el("div", {klasse: "reihe"},
    el("div", {klasse: "legende"}, el("span", {klasse: "strich"}), el("span", {klasse: "gross"}, b.name), el("span", {klasse: "gross " + b.rendite_richtung}, b.rendite)),
    el("div", {klasse: "legende leise"}, el("span", {klasse: "strich welt"}), "Welt-ETF seit Start des Buchs, ohne Kosten", el("b", {}, b.welt))), diagramm(b)));
  teile.push(el("section", {klasse: "karte rollen", "aria-label": "Alle Bücher"}, el("table", {},
    el("thead", {}, el("tr", {}, ...["Buch", "Verlauf", "Wert", "Seit Start", "Unterschied zum Welt-ETF", "Größter Rückgang", "Freie Kasse", ""].map((t, i) =>
      el("th", {scope: "col", klasse: i < 2 ? "links" : null}, t ? begriff(t, t === "Unterschied zum Welt-ETF" ? "Zum Welt-ETF" : t) : "")))),
    el("tbody", {}, D.buecher.map(x => el("tr", {klasse: x === b ? "gewaehlt" : null},
      el("th", {scope: "row"}, el("button", {type: "button", klasse: "zeilenknopf", "aria-pressed": String(x === b), klick: () => { gewaehltesBuch = x.id; zeichnen(); }}, el("b", {}, x.name), el("span", {klasse: "klein"}, x.kurz))),
      el("td", {klasse: "links"}, funke(x)),
      el("td", {}, x.wert, x.wert_alt ? el("div", {klasse: "klein"}, "vom " + x.wert_tag) : null),
      el("td", {klasse: "fett " + x.rendite_richtung}, x.rendite), el("td", {klasse: x.unterschied_richtung}, x.unterschied),
      el("td", {}, x.rueckgang), el("td", {}, x.kasse), el("td", {}, el("a", {href: "#buch/" + x.id, "aria-label": x.name + " ansehen"}, "Ansehen"))))))));
  teile.push(el("p", {klasse: "klein"}, "Klick auf ein Buch zeigt seinen Verlauf. ", D.alte_werte.join(" ")));
  const s = D.seit;
  teile.push(el("div", {klasse: "drei"},
    karte(el("h2", {}, "Seit dem letzten Lauf"), ...s.zeilen.map(z => el("p", {}, z)), ...s.luecken.map(z => el("p", {klasse: "minus"}, z)), s.leer ? el("p", {}, s.leer) : null, s.kopf ? el("p", {klasse: "klein"}, s.kopf) : null),
    karte(el("h2", {}, "Am nächsten am ", begriff("Stop")), ...(D.stops.length ? D.stops.map(p => el("div", {klasse: "zeile"}, el("span", {}, p.titel, el("div", {klasse: "klein"}, p.buch)), el("b", {klasse: p.gerissen ? "minus" : null}, p.gerissen ? "unter dem Stop" : p.luft))) : [el("p", {}, "Kein Buch hält gerade einen Titel mit Stop.")])),
    karte(el("h2", {}, "Als Nächstes"), ...D.termine.map(t => el("div", {klasse: "termin"}, el("b", {}, t.tag), el("span", {}, t.text))))));
  teile.push(karte(klapp("Zustand im Einzelnen", el("div", {klasse: "ampel"}, D.ampel.flatMap(a => [el("span", {klasse: "punkt " + a.farbe, role: "img", "aria-label": a.farbe}), el("b", {}, a.name), el("span", {}, a.text)]))),
    D.risiko ? klapp("Risiko über alle Bücher", el("p", {klasse: "klein"}, "Stichtag " + D.risiko.stichtag), ...D.risiko.bloecke.map(([n, z]) => el("div", {}, el("h3", {}, n), paare(z)))) : null));
  return teile;
}
function paare(z) { return el("div", {klasse: "rollen"}, el("table", {}, el("tbody", {}, z.map(([a, w]) => el("tr", {}, el("th", {scope: "row"}, a), el("td", {}, w)))))); }

// --- Ein Buch -------------------------------------------------------------------------------------------------------------------
function seiteBuch(id) {
  const b = D.buecher.find(x => x.id === id) || D.buecher[0];
  if (!b) return [el("p", {}, "Keine Bücher verfügbar.")];
  const ton = i => TOENE[i % TOENE.length];
  const teile = [el("div", {klasse: "gruppe"}, el("a", {href: "#buecher", klasse: "knopf klein-knopf"}, "Alle Bücher"), ...D.buecher.map(x => el("a", {href: "#buch/" + x.id, klasse: "knopf klein-knopf", "aria-current": x === b ? "page" : null}, x.name))),
    el("div", {klasse: "reihe unten"}, el("h1", {}, b.name), el("div", {klasse: "rechtsb"}, el("span", {klasse: "gross"}, b.wert, " "), el("span", {klasse: "gross " + b.rendite_richtung}, b.rendite), el("div", {klasse: "leise"}, b.start), el("div", {klasse: "klein"}, "Welt-ETF im selben Zeitraum " + b.welt))),
    b.wert_alt ? el("div", {klasse: "hinweis"}, `Der Wert ist vom ${b.wert_tag}, für den Tag des Laufs fehlen Kurse.`, klapp("Genauer", el("p", {}, b.wert_alt))) : null, kasten(b.umschichtung), massnahmen(b),
    el("section", {klasse: "karte zwei"},
      el("div", {}, el("h2", {}, "Das Ziel"), el("p", {klasse: "ziel"}, b.ziel), el("h3", {}, "Was wir schon wissen"), ...b.wissen.map(w => el("p", {}, w))),
      el("div", {}, el("h2", {}, "So entscheidet das Buch"), b.regeln.map(([k, v]) => el("div", {klasse: "regel"}, el("b", {}, k), el("span", {}, v))))),
    el("div", {klasse: "karte"}, el("h2", {}, b.vorschlaege ? "Heute" : "Warum heute nichts?"), el("p", {}, b.vorschlaege ? (b.vorschlaege === 1 ? "Ein Vorschlag. " : b.vorschlaege + " Vorschläge. ") : satz(b.grund), b.vorschlaege ? el("a", {href: "#vorschlaege/buch:" + b.id}, "Ansehen") : null))];
  const kopf = el("div", {klasse: "reihe"}, el("h2", {}, "Das hält es gerade"), el("span", {klasse: "leise"}, b.kasse_text));
  if (b.positionen.length) {
    const balken = el("div", {klasse: "balken", "aria-hidden": "true"}), stueck = (f, farbe) => { const i = el("i"); i.style.flex = f + " 1 0"; i.style.background = farbe; balken.append(i); };
    b.positionen.forEach((p, i) => { if (p.anteil_zahl) stueck(p.anteil_zahl, ton(i)); });
    if (b.kasse_anteil) stueck(b.kasse_anteil, "#DDE4E7");
    const spalten = ["Position", "Stück", "Kaufkurs", "Kurs", "Wert", "Anteil", "Seit Kauf", ...(b.technik ? ["Stop", "Luft bis Stop"] : [])];
    teile.push(karte(kopf, b.positionen.some(p => p.anteil_zahl) ? balken : null, el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, spalten.map(t => el("th", {scope: "col"}, begriff(t))))),
      el("tbody", {}, b.positionen.map((p, i) => { const feld = el("span", {klasse: "farbfeld", "aria-hidden": "true"}); feld.style.background = ton(i); return el("tr", {},
        el("th", {scope: "row"}, el("span", {klasse: "mitfeld"}, feld, el("span", {}, el("b", {}, p.titel), el("span", {klasse: "klein"}, p.zusatz + ", gekauft " + p.gekauft)))),
        el("td", {}, p.stueck), el("td", {}, p.kaufkurs), el("td", {klasse: p.kurs === "fehlt" ? "minus" : null}, p.kurs), el("td", {}, p.wert), el("td", {}, p.anteil), el("td", {klasse: p.richtung}, el("b", {}, p.gewinn), el("div", {klasse: "klein"}, p.gewinn_eur)),
        ...(b.technik ? [el("td", {}, p.stop), el("td", {klasse: p.luft_zahl !== null && p.luft_zahl < 0 ? "minus" : null}, p.luft)] : [])); }))))));
  } else teile.push(karte(kopf, el("p", {}, "Das Buch hält gerade nichts, alles liegt in der Kasse.")));
  if (b.meldungen.length) teile.push(meldungenKarte("Nachrichten", b.meldungen.map(t => ({titel: t.titel, block: t.nachrichten})), nachrichten),
    b.meldungen.some(t => t.offiziell) ? meldungenKarte("Offizielle Meldungen", b.meldungen.filter(t => t.offiziell).map(t => ({titel: t.titel, block: t.offiziell})), offiziell) : null);
  if (b.firmen.length) teile.push(karte(el("h2", {}, "Free Cash Flow und DCF der Firmen"), ...b.firmen.map(f => klapp(f.titel, ...cashflow(f)))));
  if (b.offene.length) teile.push(karte(el("h2", {}, "Offene Orders"), ...b.offene.map(o => el("div", {klasse: "zeile"}, el("span", {}, o.text + ", " + o.limit), el("span", {klasse: "leise"}, o.status + (o.order ? ", Nr. " + o.order : ""))))));
  if (b.zusatz.length || b.risiko.length) teile.push(karte(b.zusatz.length ? klapp("Weitere Angaben", paare(b.zusatz)) : null, b.risiko.length ? klapp("Risiko in diesem Buch", paare(b.risiko)) : null));
  return teile;
}
const satz = t => t ? t.charAt(0).toUpperCase() + t.slice(1) + (/[.!?]$/.test(t) ? "" : ".") : "Kein Grund bekannt.";
function massnahmen(b) {
  const teile = [];
  if (b.stopp) teile.push(el("div", {klasse: "fehler"}, el("p", {}, b.stopp.text), b.stopp.quittierbar ? knopf("Stopp quittieren", () => frage("Stopp quittieren?", el("p", {}, `Danach macht ${b.name} wieder Vorschläge.`), "Quittieren", () => auftrag("stopp_quittieren", {buch: b.id}))) : null));
  for (const m of b.bestaetigen) teile.push(el("div", {klasse: "hinweis"}, el("p", {}, m.text), el("div", {klasse: "gruppe"},
    m.bestaetigbar ? knopf("Bestätigen", () => frage("Maßnahme bestätigen?", el("p", {}, m.text), "Bestätigen", () => auftrag("massnahme", {beleg: m.beleg, bestaetigen: true}))) : null,
    knopf(m.bestaetigbar ? "Ablehnen" : "Ablehnen, nicht buchen", () => frage("Maßnahme ablehnen?", el("p", {}, m.text), "Ablehnen", () => auftrag("massnahme", {beleg: m.beleg, bestaetigen: false})))))) ;
  for (const m of b.flex_split) teile.push(el("div", {klasse: "hinweis"}, knopf(m.text, () => frage("Split übernehmen?", el("p", {}, m.text), "Übernehmen", () => auftrag("flex_split", {beleg: m.beleg})))));
  for (const m of b.form8937) {
    const anteil = el("input", {size: 8, maxlength: 20, "aria-label": "Anteil der Mutter in Prozent", placeholder: "Anteil in %"}), quelle = el("input", {size: 34, maxlength: 300, "aria-label": "Quelle", placeholder: "Quelle"});
    teile.push(el("div", {klasse: "hinweis"}, el("p", {}, "Form 8937, falls veröffentlicht: " + m.text), el("div", {klasse: "formular"}, anteil, quelle, knopf("Eintragen", () => auftrag("form8937", {beleg: m.beleg, anteil: anteil.value, quelle: quelle.value})))));
  }
  return teile;
}

// --- Auswahl: nichts ist vorausgewählt, sie gilt nur in diesem Fenster ----------------------------------------------------------------
let auswahl = new Set(JSON.parse(sessionStorage.getItem("auswahl") || "[]"));
function auswahlSpeichern() { sessionStorage.setItem("auswahl", JSON.stringify([...auswahl])); }
function auswahlBereinigen() {
  const frei = new Map(D.vorschlaege.filter(v => v.waehlbar).map(v => [v.id, v]));
  auswahl = new Set([...auswahl].filter(i => frei.has(i)));
  for (const v of frei.values()) if (v.sammel && !auswahl.has(v.id)) for (const w of frei.values()) if (w.buch === v.buch) auswahl.delete(w.id);
  auswahlSpeichern();
}
const gruppe = v => v.sammel ? D.vorschlaege.filter(w => w.buch === v.buch && w.waehlbar) : [v];
function umschalten(v) {
  const g = gruppe(v), an = !auswahl.has(v.id);
  g.forEach(w => an ? auswahl.add(w.id) : auswahl.delete(w.id));
  auswahlSpeichern(); zeichnen();
}
const orders = n => n === 1 ? "1 Order" : n + " Orders";

// --- 2. Vorschläge ----------------------------------------------------------------------------------------------------------------
function seiteVorschlaege(wert) {
  const alle = D.vorschlaege;
  if (!alle.length) return [el("h1", {}, "Heute keine Vorschläge"), ...D.buecher.map(b => el("div", {klasse: "karte"}, el("h2", {}, b.name), el("p", {}, satz(b.grund))))];
  const buecher = [...new Map(alle.map(x => [x.buch, x.buchname]))];
  const link = (h, t, an) => el("a", {href: h, klasse: "knopf klein-knopf", "aria-current": an ? "page" : null}, t);
  if (wert === "alle") seiteVorschlaege.filter = ""; else if (wert && wert.startsWith("buch:")) seiteVorschlaege.filter = wert.slice(5);
  const sicht = seiteVorschlaege.filter ? alle.filter(x => x.buch === seiteVorschlaege.filter) : alle;
  const a = sicht.find(x => x.id === wert) || sicht.find(x => x.id === seiteVorschlaege.letzter) || sicht[0] || alle[0];
  seiteVorschlaege.letzter = a.id;
  return [el("h1", {}, alle.length === 1 ? "Ein Vorschlag" : alle.length + " Vorschläge"),
    buecher.length > 1 ? el("div", {klasse: "gruppe", "aria-label": "Nach Buch filtern"}, link("#vorschlaege/alle", "Alle Bücher", !seiteVorschlaege.filter), buecher.map(([i, n]) => link("#vorschlaege/buch:" + i, n, seiteVorschlaege.filter === i))) : null,
    el("div", {klasse: "teilung"},
      el("div", {klasse: "liste"}, sicht.map(x => el("a", {href: "#vorschlaege/" + x.id, klasse: "eintrag" + (x === a ? " aktiv" : ""), "aria-current": x === a ? "true" : null},
        el("span", {klasse: "zeile"}, el("b", {klasse: x.verkauf ? "minus" : "plus"}, x.art), el("span", {klasse: "leise"}, x.buchname)), el("span", {klasse: "gross"}, x.kurz),
        el("span", {klasse: "zeile"}, el("span", {}, x.stueck + (x.tausch ? "" : " Stück")), el("span", {}, x.wert)), el("span", {klasse: "klein" + (auswahl.has(x.id) ? " an" : "")}, zustand(x))))),
      einVorschlag(a))];
}
function zustand(v) {
  const t = v.status || (v.veto.length ? "Verboten, nicht wählbar" : v.gesperrt ? "Gesperrt" : auswahl.has(v.id) ? "Ausgewählt" : "Noch nicht ausgewählt");
  return t + (v.einspruch ? ", Einspruch notiert" : "");
}
function skala(kurse) {
  const w = kurse.map(k => k.zahl), u = Math.min(...w), o = Math.max(...w), r = (o - u || 1) * 0.12, x = z => (z - u + r) / (o - u + 2 * r) * 100;
  const s = el("div", {klasse: "kursskala"}, el("div", {klasse: "schiene"}));
  const stop = kurse.find(k => k.art === "stop"), kurs = kurse.find(k => k.art === "kurs");
  if (stop && kurs) { const b = el("div", {klasse: "spanne"}); b.style.left = Math.min(x(stop.zahl), x(kurs.zahl)) + "%"; b.style.width = Math.abs(x(kurs.zahl) - x(stop.zahl)) + "%"; s.append(b); }
  for (const oben of [true, false]) {
    let ende = -99, reihe = 0;
    for (const k of kurse.filter(k => (k.art !== "schnitt") === oben).sort((a, b) => a.zahl - b.zahl)) {
      const p = x(k.zahl); reihe = p - ende < 17 ? reihe + 1 : 0; ende = p;
      const m = el("div", {klasse: `marke2 ${k.art} ${oben ? "oben" : "unten"} r${Math.min(reihe, 2)}`}, el("span", {}, k.art === "schnitt" ? begriff(k.name) : begriff(k.name), el("b", {}, k.wert)), el("i"));
      m.style.left = p + "%"; if (p > 88) m.classList.add("rechts"); if (p < 12) m.classList.add("linksb");
      s.append(m);
    }
  }
  if (!s.querySelector(".r1,.r2")) s.classList.add("flach");
  return s;
}
function einVorschlag(v) {
  const g = gruppe(v), an = auswahl.has(v.id), n = g.length;
  const wahl = !v.waehlbar ? null : v.sammel ? (an ? `Buch ${v.buchname} ist ausgewählt, ${orders(n)}` : `Buch ${v.buchname} auswählen, ${orders(n)}`) : (an ? "Ausgewählt zum Freigeben" : "Zum Freigeben auswählen");
  return el("article", {klasse: "karte einer"},
    el("div", {klasse: "reihe unten"}, el("div", {}, el("div", {}, el("b", {klasse: v.verkauf ? "minus" : "plus"}, v.art), el("span", {klasse: "leise"}, ", Buch " + v.buchname)), el("h2", {klasse: "titel"}, v.tausch ? v.titel : v.stueck + " × " + v.titel)),
      el("div", {klasse: "rechtsb"}, el("div", {klasse: "titel"}, v.wert), el("div", {klasse: "leise"}, v.wert_sub))),
    v.veto.length ? el("div", {klasse: "fehler"}, el("b", {}, begriff("Veto"), " des Risk-Managers"), ...v.veto.map(t => el("p", {}, t))) : null,
    v.gesperrt ? el("div", {klasse: "hinweis"}, v.gesperrt) : null,
    v.status ? el("div", {klasse: v.status_art === "gut" ? "gut" : v.status_art === "fehler" ? "fehler" : "hinweis"}, v.status + (v.order ? ", Nr. " + v.order : "") + ".") : null,
    el("section", {}, el("h3", {}, "Warum?"), el("p", {klasse: "ziel"}, v.warum), v.genauer ? klapp("Begründung des Bots", el("p", {}, v.genauer)) : null),
    v.kurse.length > 1 ? skala(v.kurse) : null,
    v.fakten.length ? el("section", {klasse: "fakten"}, v.fakten.map(([k, w, e]) => el("div", {}, el("div", {klasse: "leise"}, begriff(k)), el("div", {klasse: "gross"}, w), el("div", {klasse: "klein"}, e)))) : null,
    el("section", {klasse: "zwei"}, el("div", {}, el("h3", {}, "Was dagegen spricht"), ...(v.dagegen.length ? v.dagegen : ["Nichts Besonderes."]).map(t => el("p", {}, satz(t)))),
      v.falsch ? el("div", {}, el("h3", {}, "Wann war das falsch?"), el("p", {}, satz(v.falsch))) : null),
    v.filter.length ? el("section", {}, el("h3", {}, "Filter"), el("div", {klasse: "ampel"}, v.filter.flatMap(([a, t, f, s, ziel]) => [el("span", {klasse: "punkt " + f, role: "img", "aria-label": f}), el("b", {}, begriff(s, a)),
      el("span", {}, t === "nicht berechenbar" ? begriff(t) : t, ziel ? el("span", {klasse: "klein"}, ", " + ziel) : null)]))) : null,
    v.kennzahlen.length ? klapp("Kennzahlen", el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Kennzahl", "Wert", ...(v.kennzahlen_median ? ["Industry Median"] : []), "Spricht dafür"].map(t => el("th", {scope: "col"}, begriff(t))))),
      el("tbody", {}, v.kennzahlen.map(([a, w, m, u, notiz]) => el("tr", {}, el("th", {scope: "row"}, begriff(a), notiz ? el("div", {klasse: "klein"}, notiz) : null), el("td", {}, w), v.kennzahlen_median ? el("td", {}, m || "–") : null, el("td", {klasse: u === "gut" ? "plus" : u ? "minus" : null}, u === "gut" ? "ja" : u ? "nein" : "–"))))))) : null,
    v.cashflow ? klapp("Free Cash Flow und DCF", ...cashflow(v.cashflow)) : null,
    v.meldungen ? klapp("Nachrichten", ...nachrichten(v.meldungen.nachrichten)) : null,
    v.meldungen && v.meldungen.offiziell ? klapp("Offizielle Meldungen", ...offiziell(v.meldungen.offiziell)) : null,
    v.pruefungen ? klapp("Prüfergebnisse", paare(v.pruefungen)) : null, v.eingangswerte ? klapp("Eingangswerte", paare(v.eingangswerte)) : null,
    v.zahlen.length || v.technisch.length ? klapp("Technisches", ...[...v.zahlen, ...v.technisch].map(t => el("p", {klasse: "klein"}, t))) : null,
    v.einspruch_moeglich && D.einspruch_gruende.length ? einspruch(v) : null,
    el("div", {klasse: "knopfzeile leiste"}, wahl ? knopf(wahl, () => umschalten(v), an ? "an" : "") : null, el("a", {href: "#freigeben", klasse: "knopf haupt"}, "Weiter zum Freigeben")));
}
function nachrichten(n) {                                    // Block eines Titels (oberflaeche/nachrichten.py), Texte von außen: nur Textknoten
  if (n.fehlt) return [el("p", {}, n.fehlt)];
  return [el("p", {klasse: "klein"}, n.satz + " " + n.stand), ...n.zeilen.map(z => el("div", {klasse: "meldung"}, el("b", {}, z.tag),
    el("div", {}, z.text, el("div", {klasse: "klein"}, el("span", {klasse: z.farbe}, z.richtung), `, Stärke ${z.staerke}. ${z.quelle}`)))), n.leer ? el("p", {}, n.leer) : null];
}
function offiziell(n) {                                      // 8-K einer Firma (oberflaeche/offizielle_meldungen.py)
  if (n.fehlt) return [el("p", {}, n.fehlt)];
  return [el("p", {klasse: "klein"}, n.satz + " " + n.stand), ...n.zeilen.map(z => el("div", {klasse: "meldung"}, el("b", {}, z.tag),
    el("div", {}, z.zusatz ? el("div", {klasse: "klein"}, z.zusatz) : null, ...(z.punkte.length ? z.punkte.map(([p, t]) => el("div", {}, el("span", {klasse: "leise"}, p), t ? " " + t : "")) : ["ohne Punkt"])))), n.leer ? el("p", {}, n.leer) : null];
}
function meldungenKarte(name, titel, zeigen) {               // Buchseite: Titel ohne Meldung stehen zusammen in einem Satz
  const da = titel.filter(t => !t.block.fehlt), mit = da.filter(t => t.block.zeilen.length), ohne = da.filter(t => !t.block.zeilen.length), fehlt = titel.filter(t => t.block.fehlt), liste = x => x.map(t => t.titel).join(", ");
  if (!da.length) return karte(el("h2", {}, name), el("p", {}, titel[0].block.fehlt));
  return karte(el("h2", {}, name), el("p", {klasse: "klein"}, da[0].block.satz + " " + da[0].block.stand), ...mit.map(t => klapp(`${t.titel} (${t.block.zeilen.length})`, ...zeigen(t.block).slice(1))),
    ohne.length ? el("p", {klasse: "leise"}, `${da[0].block.zeitraum} keine Meldung: ${liste(ohne)}.`) : null, fehlt.length ? el("p", {klasse: "leise"}, `Keine Angaben: ${liste(fehlt)}.`) : null);
}
function cashflow(c) {                                       // Block einer Firma, fertig gerechnet (oberflaeche/cashflow.py)
  if (c.fehlt) return [el("p", {}, c.fehlt)];
  return [el("p", {klasse: "klein"}, el("b", {}, c.satz), " " + c.stand),
    el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Kennzahl", "Wert", "Industry Median"].map(t => el("th", {scope: "col"}, begriff(t))))),
      el("tbody", {}, c.zeilen.map(([a, w, m, notiz]) => el("tr", {}, el("th", {scope: "row"}, begriff(a), notiz ? el("div", {klasse: "klein"}, notiz) : null), el("td", {}, w), el("td", {}, m || "–")))))),
    ...c.hinweise.map(t => el("p", {klasse: "klein"}, t)),
    ...(!c.dcf ? [] : c.dcf.grund ? [el("p", {}, c.dcf.grund)] : [el("h3", {}, begriff("DCF je Aktie")),
      el("div", {klasse: "fakten"}, c.dcf.werte.map(([k, w, e]) => el("div", {}, el("div", {klasse: "leise"}, begriff(k)), el("div", {klasse: "gross"}, w), e ? el("div", {klasse: "klein"}, e) : null))),
      el("p", {}, c.dcf.satz), ...c.dcf.annahmen.map(([k, t]) => el("p", {klasse: "klein"}, el("b", {}, begriff(k)), ": " + t + "."))])];
}
function einspruch(v) {
  if (v.einspruch) return el("div", {klasse: "hinweis reihe"}, el("span", {}, el("b", {}, "Einspruch notiert: "), v.einspruch.grund + (v.einspruch.text ? ", " + v.einspruch.text : "") + (v.einspruch.spaet ? " (nachträglich)" : "") + "."), knopf("Zurücknehmen", () => auftrag("einspruch_zurueck", {id: v.id})));
  return knopf("Würde ich mit echtem Geld ablehnen", () => {
    const grund = el("select", {"aria-label": "Grund"}, el("option", {value: ""}, "Grund auswählen"), D.einspruch_gruende.map(g => el("option", {}, g))), text = el("input", {size: 40, maxlength: 500, "aria-label": "Begründung", placeholder: "Begründung, wenn nötig"});
    frage("Einspruch notieren", [el("p", {}, D.erklaerungen["Einspruch"]), el("div", {klasse: "formular"}, grund, text)], "Notieren", () => auftrag("einspruch", {id: v.id, grund: grund.value, text: text.value}));
  }, "schmal");
}

// --- 3. Freigeben -------------------------------------------------------------------------------------------------------------------
function ergebnisseite(e) {
  return [el("div", {}, el("h1", {}, e.titel), el("p", {klasse: "leise"}, e.unter)), karte(el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Order", "Limit", "Ergebnis"].map((t, i) => el("th", {scope: "col", klasse: i === 2 ? "links" : null}, t)))),
    el("tbody", {}, e.zeilen.map(z => el("tr", {}, el("th", {scope: "row"}, el("b", {}, z.text), el("div", {klasse: "klein"}, "Buch " + z.buch)), el("td", {}, z.limit),
      el("td", {klasse: "links " + ({gut: "plus", fehler: "minus", unklar: "warnt"}[z.ergebnis_art] || "")}, el("b", {}, z.ergebnis), z.order ? el("div", {klasse: "klein"}, "Nr. " + z.order) : null, z.meldung ? el("div", {klasse: "klein"}, z.meldung) : null)))))),
    e.meldungen.length ? klapp("Alle Meldungen", ...e.meldungen.map(m => el("p", {klasse: "klein"}, m))) : null),
    e.probe ? null : el("div", {klasse: "hinweis"}, el("b", {}, e.read_only ? "Read-Only im Gateway ist noch an: " : "Jetzt noch: "), e.read_only ? "Bitte ausschalten, Status prüfen und noch einmal freigeben." : "Read-Only im Gateway wieder einschalten."),
    el("div", {klasse: "gruppe"}, el("a", {href: "#protokoll", klasse: "knopf"}, "Protokoll öffnen"), beendenKnopf())];
}
function beendenKnopf() {
  return knopf("Lauf beenden", () => D.noch_offen.length ? frage("Wirklich beenden?", [el("p", {}, "Noch nicht freigegeben, Frist heute 24 Uhr: " + D.noch_offen.join("; ") + "."), el("p", {}, "Nach dem Beenden hilft nur ein neuer Tageslauf.")], "Beenden", beenden) : beenden());
}
function beenden() { auftrag("beenden").then(() => ausgesperrt("Der Lauf ist beendet. Du kannst dieses Fenster schließen.")); }
function seiteFreigeben() {
  const f = D.freigabe, g = D.vorschlaege.filter(v => auswahl.has(v.id)), offen = D.vorschlaege.filter(v => v.waehlbar), oben = [f.nicht_neu ? el("div", {klasse: "fehler"}, el("b", {}, f.nicht_neu)) : null, ...(D.ergebnis ? ergebnisseite(D.ergebnis) : [])];
  if (D.ergebnis && !offen.length) return oben;
  const n = g.length, zu = f.gesperrt || !n || !!D.vorgang;
  const buecher = [...new Map(offen.filter(v => v.sammel).map(v => [v.buch, v])).values()], einzeln = offen.filter(v => !v.sammel);
  const zeichen = {gruen: "✓", gelb: "!", rot: "✕"};
  return [...oben, el("div", {}, el(D.ergebnis ? "h2" : "h1", {}, f.titel), el("p", {klasse: "leise"}, f.unter)),
    el("div", {klasse: "teilung gleich"},
      el("section", {klasse: "karte", "aria-label": "Prüfungen"}, f.pruefungen.map(p => el("div", {klasse: "pruefung"}, el("span", {klasse: "zeichen " + p.farbe, role: "img", "aria-label": {gruen: "in Ordnung", gelb: "Hinweis", rot: "sperrt"}[p.farbe]}, zeichen[p.farbe]),
        el("div", {}, el("b", {}, p.name === "Schreibzugriff" ? begriff("Read-Only", p.name) : p.name), el("div", {klasse: "leise"}, p.text)))),
        el("div", {klasse: "formular"}, knopf("Status prüfen", () => auftrag("status"), f.status_pruefen ? "haupt" : ""))),
      el("section", {klasse: "karte", "aria-label": "Auswahl"}, el("h2", {}, n ? "Das wird freigegeben" : "Was soll freigegeben werden?"),
        el("div", {klasse: "wahl"}, buecher.map(v => { const m = gruppe(v).length, an = auswahl.has(v.id); return knopf(an ? `Buch ${v.buchname} ausgewählt, ${orders(m)}` : `Buch ${v.buchname} auswählen, ${orders(m)}`, () => umschalten(v), an ? "an" : ""); }),
          einzeln.map(v => { const an = auswahl.has(v.id), t = `${v.stueck} × ${v.kurz} ${v.verkauf ? "verkaufen" : "kaufen"}, ${v.buchname}`; return knopf(an ? "Ausgewählt: " + t : t, () => umschalten(v), an ? "an" : ""); })),
        n ? el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Order", "Limit", "Betrag"].map(t => el("th", {scope: "col"}, t)))), el("tbody", {}, g.map(v => el("tr", {}, el("th", {scope: "row"}, el("b", {}, v.art), " ", v.tausch ? v.titel : v.stueck + " × " + v.kurz, el("div", {klasse: "klein"}, "Buch " + v.buchname + (v.einspruch ? ", Einspruch notiert" : ""))), el("td", {}, v.limit === "ohne Limit" ? "keins" : v.limit), el("td", {}, v.wert))))))
          : el("p", {klasse: "leise"}, offen.length ? "Es ist noch nichts ausgewählt." : D.vorschlaege.length ? "Gerade lässt sich nichts auswählen." : "Heute gibt es keine Vorschläge."),
        el("p", {klasse: "klein"}, "Ausgeführt wird an der nächsten Börseneröffnung. Der nächste Tageslauf meldet, was wirklich gekauft wurde."),
        (() => { const k = knopf(f.gesperrt ? "Senden gesperrt" : n ? `${orders(n)} freigeben${D.kopf.band ? "" : " und senden"}` : "Erst auswählen", rueckfrage, "haupt breitk"); k.disabled = zu; return k; })(),
        f.gesperrt ? el("p", {klasse: "minus"}, f.unter) : null)),
    D.ergebnis ? null : el("div", {klasse: "gruppe"}, beendenKnopf()), bilanz()];
}
function bilanz() {
  const b = D.bilanz;
  return b ? karte(klapp("Bilanz deiner Einsprüche", el("p", {}, b.text), b.zeilen.length ? el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Buch und Richtung", "Mit Einspruch", "Ohne Einspruch"].map(t => el("th", {scope: "col"}, t)))), el("tbody", {}, b.zeilen.map(([a, m, o]) => el("tr", {}, el("th", {scope: "row"}, a), el("td", {}, m), el("td", {}, o)))))) : null)) : null;
}
async function rueckfrage() {
  const x = await auftrag("pruefen", {ids: [...auswahl]});
  if (!x.ok) return;
  if (!x.kennung) { notiz("Der Bot arbeitet noch. Bitte gleich noch einmal.", false); return; }
  const neu = x.orders.filter(o => !o.schon_freigegeben), schon = x.orders.filter(o => o.schon_freigegeben);
  const zeile = o => el("tr", {}, el("th", {scope: "row"}, el("b", {}, o.text), el("div", {klasse: "klein"}, "Buch " + o.buch)), el("td", {}, o.limit), el("td", {klasse: o.wert === "unbekannt" ? "minus" : null}, o.wert));
  const tafel = l => el("div", {klasse: "rollen"}, el("table", {}, el("thead", {}, el("tr", {}, ["Order", "Limit", "Betrag"].map(t => el("th", {scope: "col"}, t)))), el("tbody", {}, l.map(zeile))));
  frage(`${orders(x.orders.length)} freigeben${D.kopf.band ? "" : " und senden"}?`, [
    D.kopf.band ? el("div", {klasse: "hinweis"}, el("b", {}, D.kopf.band)) : null,
    ...x.hinweise.map(h => el("div", {klasse: "hinweis abstand"}, h)),
    neu.length ? tafel(neu) : null,
    schon.length ? el("div", {klasse: "hinweis abstand"}, el("b", {}, schon.length === 1 ? "Schon freigegeben, noch nicht gesendet: Diese Order wird mitgesendet." : "Schon freigegeben, noch nicht gesendet: Diese Orders werden mitgesendet."), tafel(schon)) : null,
    ...x.teile.map(([a, w]) => el("div", {klasse: "zeile"}, el("span", {}, a), el("span", {}, w))), el("div", {klasse: "zeile gross"}, el("span", {}, "Gesamtbetrag der Orders"), el("span", {}, x.gesamt)),
    x.ohne_betrag ? el("p", {klasse: "minus fett"}, x.ohne_betrag.charAt(0).toUpperCase() + x.ohne_betrag.slice(1) + ".") : null,
    el("p", {klasse: "klein"}, "Unmittelbar vor dem Senden prüft der Bot noch einmal.")].filter(Boolean), D.kopf.band ? "Freigeben" : "Freigeben und senden", () => auftrag("senden", {kennung: x.kennung}));
}

// --- Protokoll ---------------------------------------------------------------------------------------------------------------------------
function seiteProtokoll() {
  const p = D.protokoll, inhalt = el("div", {klasse: "karte protokoll"});
  if (nurWichtig) inhalt.append(...(p.wichtig.length ? p.wichtig.map(([a, t]) => el("div", {klasse: "pzeile"}, el("b", {klasse: a === "fehler" ? "minus" : "warnt"}, a === "fehler" ? "Fehler" : "Hinweis"), el("span", {}, t))) : [el("p", {}, "Keine Hinweise und keine Fehler.")]));
  else inhalt.append(el("pre", {}, p.text));
  const filter = knopf("Nur Hinweise und Fehler", () => { nurWichtig = !nurWichtig; zeichnen(); });
  filter.setAttribute("aria-pressed", String(nurWichtig));
  return [el("div", {klasse: "reihe"}, el("div", {}, el("h1", {}, "Protokoll für Claude"), el("p", {klasse: "leise"}, (p.datei ? "Gespeichert als " + p.datei + ". " : "Nicht gespeichert. ") + p.unter)),
    el("div", {klasse: "gruppe"}, filter, knopf("Protokoll kopieren", () => auftrag("kopieren"), "haupt"))), inhalt];
}

// --- Start ------------------------------------------------------------------------------------------------------------------------
addEventListener("hashchange", () => { zeichnen(); $("seite").focus({preventScroll: true}); });
addEventListener("keydown", e => { if (e.key === "F5" || (e.ctrlKey && e.key.toLowerCase() === "r")) { neuLaden = true; setTimeout(() => { neuLaden = false; }, 1500); } });
addEventListener("beforeunload", e => { if (!neuLaden && !tot && D && (D.noch_offen.length || (D.vorgang && D.vorgang.name === "senden"))) e.preventDefault(); });
takt();
