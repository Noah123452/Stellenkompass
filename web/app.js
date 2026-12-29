"use strict";
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safe = (u) => (/^https?:\/\//i.test(u || "") ? u : "");
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem("skm." + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("skm." + k, JSON.stringify(v)); } catch { /* privater Modus */ } },
};
const PAGE = 15;
const F0 = { q: "", sort: "match", match: 50, tage: 0, ort: "Berlin", km: 40 };
const S = {
  data: null, view: store.get("view", "entdecken"), firma: null, f: { ...F0, ...store.get("filter", {}) },
  saved: store.get("saved", {}), applied: store.get("applied", {}), hidden: new Set(store.get("hidden", [])), feedback: store.get("feedback", {}),
  mitBeworben: store.get("mitBeworben", false), known: null, list: [], shown: 0,
};
// Wieder gezeigte Stellen gehören nicht mehr zu "Passt nicht"
for (const id of Object.keys(S.feedback)) if (!S.hidden.has(id)) delete S.feedback[id];
store.set("feedback", S.feedback);
const COLORS = ["#1F6FEB", "#0E8A5F", "#C2185B", "#5B3CC4", "#B4580B", "#0F7C8C"];
const TEILE = [["titel", "Jobtitel"], ["faehigkeiten", "Fähigkeiten"], ["erfahrungslevel", "Erfahrungslevel"], ["ort", "Ort"], ["branche", "Branche"], ["luecken", "Lücken"], ["rahmen", "Rahmenbedingungen"]];
const datum = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("de-DE");

function logo(name) {
  const w = name.replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean);
  const m = !w.length ? "?" : w[0].length <= 4 && w[0] === w[0].toUpperCase() ? w[0] : w.slice(0, 2).map((x) => x[0].toUpperCase()).join("");
  let h = 0; for (const c of name) h = (h * 31 + c.charCodeAt(0)) | 0;
  return `<span class="logo" aria-hidden="true" style="color:${COLORS[Math.abs(h) % 6]};font-size:${m.length > 2 ? 11 : 14}px">${esc(m)}</span>`;
}
function age(iso) {
  if (!iso) return "";
  const d = Math.round((Date.now() - new Date(iso + "T00:00:00")) / 864e5);
  return d <= 0 ? "heute" : d === 1 ? "gestern" : d < 30 ? `vor ${d} Tagen` : datum(iso);
}

const karte = (j) => "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(j.karte || [j.company, (j.place || "").split(" · ")[0]].filter(Boolean).join(", "));
function card(j) {
  const r = j.r, saved = !!S.saved[j.id], app = S.applied[j.id];
  const tags = [
    j.neu && `<span class="t neu">Neu</span>`, app && `<span class="t ok">Beworben am ${esc(datum(app))}</span>`,
    j.weg && `<span class="t weg">Nicht mehr in der Liste</span>`,
    j.model && `<span class="t">${esc(j.model)}</span>`, j.salary && `<span class="t">${esc(j.salary)}</span>`,
  ].filter(Boolean).join("");
  const punkte = r ? [["Hinweise", r.warn], ["Passt", r.hits], ["Fehlt", r.miss]].filter(([, l]) => l.length).map(([n, l]) => `<p><strong>${n}:</strong> ${esc(l.map((x) => x.replace(/\.$/, "")).join(", "))}</p>`).join("") : "";
  const go = safe(j.applyUrl) || safe(j.url) || safe(j.careerUrl);
  const zwei = safe(j.applyUrl) && safe(j.url) && j.url !== j.applyUrl ? `<a class="btn" href="${esc(j.url)}" target="_blank" rel="noopener">Anzeige</a>`
    : safe(j.careerUrl) && go !== j.careerUrl ? `<a class="btn" href="${esc(j.careerUrl)}" target="_blank" rel="noopener">Karriereseite</a>` : "";
  return `<article data-id="${esc(j.id)}">
    <div class="kopf">${logo(j.company)}<div><strong>${esc(j.company)}</strong><span>${esc([j.place, age(j.posted)].filter(Boolean).join(" · "))}</span></div>${r ? `<b class="m ${r.score >= 65 ? "hi" : r.score >= 50 ? "mid" : ""}" aria-label="${r.score} von 100 Punkten, ${esc(r.status)}">${r.score}</b>` : ""}</div>
    <h2>${esc(j.title)}</h2>
    ${tags ? `<div class="tags">${tags}</div>` : ""}
    ${j.text ? `<p class="text">${esc(j.text)}</p>` : ""}
    <div class="links"><button type="button" class="link" data-a="lesen">Ganze Beschreibung lesen</button>
    <a class="link" href="${esc(karte(j))}" target="_blank" rel="noopener">Google Maps</a></div>
    ${r ? `<details><summary>Wertung: ${esc(r.status)}</summary><dl>${TEILE.map(([k, n]) => `<div><dt>${n}</dt><dd>${String(Math.round(r.teile[k])).replace("-", "−")}</dd></div>`).join("")}</dl>${punkte}</details>` : ""}
    <div class="row">${go ? `<a class="btn dark" href="${esc(go)}" target="_blank" rel="noopener">${safe(j.applyUrl) ? "Zur Bewerbung" : "Zur Anzeige"}</a>` : ""}${zwei}</div>
    <div class="akt">${app ? "" : `<button type="button" data-a="saved" aria-pressed="${saved}">${saved ? "Gemerkt" : "Merken"}</button>`}<button type="button" data-a="applied" aria-pressed="${!!app}">Beworben</button>${app ? "" : `<button type="button" data-a="hide">Passt nicht</button>`}</div>
  </article>`;
}

function kmZwischen([a, b], [c, d]) {
  const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}
const ortVon = (name) => (S.data.orte || []).find((o) => name.startsWith(o[0]));
// km 0 heißt: nur diese Stadt. Stellen ohne bekannte Lage werden bei einem Umkreis nicht versteckt.
function inDerNaehe(j) {
  const { ort, km } = S.f, ziel = ort && ortVon(ort);
  if (S.view === "gemerkt" || !ziel || j.remote) return true;
  const stadt = (j.place || "").split(" · ")[0];
  if (!km || stadt.startsWith(ziel[0])) return stadt.startsWith(ziel[0]) && (!km || !j.geo || kmZwischen(j.geo, ziel.slice(1)) <= km);
  const lage = j.geo || ortVon(stadt)?.slice(1);
  return !lage || kmZwischen(lage, ziel.slice(1)) <= km;
}
function basis() {
  if (S.view !== "gemerkt") return S.data.jobs.filter((j) => j.view === S.view && !S.hidden.has(j.id) && !S.applied[j.id]);
  const live = new Map(S.data.jobs.map((j) => [j.id, j]));
  return Object.values(S.saved).filter((s) => S.mitBeworben || !S.applied[s.id]).map((s) => live.get(s.id) || ({ ...s, weg: true, neu: false }));
}
const offen = () => Object.keys(S.saved).filter((id) => !S.applied[id]).length;
function render(top = true) {
  if (!S.data) return;
  const f = S.f;
  $$(".tabs button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === S.view));
  $("#savedN").textContent = offen() || "";
  const all = basis(), words = f.q.toLowerCase().split(/\s+/).filter(Boolean);
  // Die Jobbörse nennt nur den Tag, "24 Stunden" heißt deshalb: heute oder gestern
  const frisch = (j) => S.view === "gemerkt" || !f.tage || (!!j.posted && Math.round((new Date().setHours(0, 0, 0, 0) - new Date(j.posted + "T00:00:00")) / 864e5) <= f.tage);
  const passt = all.filter((j) => words.every((w) => `${j.title} ${j.company}`.toLowerCase().includes(w)) && frisch(j) && inDerNaehe(j)
    && (S.view === "gemerkt" || !f.match || !j.r || j.r.score >= f.match));
  const strip = $("#firmen"); strip.hidden = S.view !== "wunsch";
  const zahl = (c) => passt.filter((j) => j.companyId === c.id).length;
  const firmen = S.data.konzerne.map((c) => ({ ...c, n: zahl(c) })).sort((a, b) => b.n - a.n || a.name.localeCompare(b.name, "de"));
  strip.innerHTML = [{ id: null, name: "Alle", n: passt.length }, ...firmen].map((c) => `<button type="button" data-id="${esc(c.id ?? "")}" aria-pressed="${S.firma === c.id}">${esc(c.name)} <span>${c.n}</span></button>`).join("");
  S.list = S.view === "wunsch" && S.firma ? passt.filter((j) => j.companyId === S.firma) : passt;
  const wahl = S.view === "wunsch" && S.data.konzerne.find((c) => c.id === S.firma);
  $("#karriere").innerHTML = wahl && safe(wahl.url) ? `<a class="btn" href="${esc(wahl.url)}" target="_blank" rel="noopener">Alle Stellen auf der Karriereseite von ${esc(wahl.name)}</a>` : "";
  const neu = (a, b) => (b.posted || "").localeCompare(a.posted || "");
  S.list.sort(f.sort === "match" ? (a, b) => (b.r?.score ?? -1) - (a.r?.score ?? -1) || neu(a, b) : neu);
  if (S.view === "gemerkt") S.list.sort((a, b) => !!S.applied[a.id] - !!S.applied[b.id]); // Beworbene ans Ende
  const nB = Object.keys(S.saved).length - offen(), bw = $("#beworben");
  bw.hidden = S.view !== "gemerkt" || !nB; bw.setAttribute("aria-pressed", S.mitBeworben); bw.textContent = `Beworbene ${S.mitBeworben ? "ausblenden" : "einblenden"} (${nB})`;
  const nF = Object.keys(S.feedback).length, pn = $("#passtNicht");
  pn.hidden = S.view !== "gemerkt" || !nF; pn.textContent = `Passt nicht: deine Gründe (${nF})`;
  const n = (f.q ? 1 : 0) + (f.match ? 1 : 0) + (f.tage ? 1 : 0) + (f.ort !== F0.ort || f.km !== F0.km ? 1 : 0);
  $("#filterN").textContent = n || "";
  const stand = new Date(S.data.stand).toLocaleString("de-DE", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
  $("#info").textContent = `${S.list.length} ${S.list.length === 1 ? "Stelle" : "Stellen"}${S.view === "gemerkt" || !f.ort ? "" : ` · ${f.ort}${f.km ? ` + ${f.km} km` : ""}`} · Stand ${stand} Uhr`;
  if (top) scrollTo(0, 0);
  const bis = top ? PAGE : Math.max(PAGE, S.shown);
  S.shown = 0; $("#feed").innerHTML = ""; mehr(bis);
}
function mehr(n = PAGE) {
  const next = S.list.slice(S.shown, S.shown + n);
  $("#feed").insertAdjacentHTML("beforeend", next.map(card).join(""));
  S.shown += next.length;
  $("#ende").textContent = S.shown < S.list.length ? "" : S.list.length ? "Das waren alle Stellen."
    : S.view === "gemerkt" && Object.keys(S.saved).length ? "Keine offenen Stellen für diese Auswahl."
    : S.view === "gemerkt" ? "Noch nichts gemerkt. Tippe bei einer Stelle auf „Merken“." : "Keine Stellen für diese Auswahl. Lockere die Filter.";
}
new IntersectionObserver((e) => { if (e[0].isIntersecting && S.shown < S.list.length) mehr(); }, { rootMargin: "1200px" }).observe($("#ende"));

let undo = null;
function toast(msg, fn) {
  const t = $("#toast"); undo = fn; t.firstElementChild.textContent = msg; t.lastElementChild.hidden = !fn;
  t.classList.add("show"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("show"), fn ? 5000 : 2000);
}
$("#toast button").onclick = () => { undo?.(); $("#toast").classList.remove("show"); };

// Ganze Beschreibung: wird erst beim ersten Öffnen geladen, bei gemerkten Stellen dauerhaft gesichert
async function texte() {
  if (S.texte?.stand !== S.data.stand) {
    const res = await fetch("texte.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    S.texte = { stand: S.data.stand, t: await res.json() };
  }
  return S.texte.t;
}
async function textSichern(id) {
  try { const t = (await texte())[id]; if (t && S.saved[id]) { S.saved[id].voll = t; store.set("saved", S.saved); } } catch { /* offline: Kurztext bleibt */ }
}
function formatiert(t) {
  const inline = (s) => esc(s.replace(/\\([^\w\s])/g, "$1")).replace(/\*\*\s*(.+?)\s*\*\*/g, "<strong>$1</strong>").replace(/\*\*|__/g, "");
  let html = "", liste = false;
  for (const roh of t.split("\n")) {
    const z = roh.trim(), punkt = z.match(/^(?:[-*•·–]|\d+\.)\s+(.*)/), kopf = z.match(/^#+\s*(.*)/) || z.match(/^\*\*([^*]{2,80})\*\*:?$/);
    if (!z || /^[-*_\s]+$/.test(z)) continue;
    if (liste && !punkt) { html += "</ul>"; liste = false; }
    if (punkt) { if (!liste) { html += "<ul>"; liste = true; } html += `<li>${inline(punkt[1])}</li>`; }
    else html += kopf ? `<h3>${inline(kopf[1])}</h3>` : `<p>${inline(z)}</p>`;
  }
  return html + (liste ? "</ul>" : "");
}
async function lesen(j) {
  $("#aT").textContent = j.title; $("#aF").textContent = [j.company, j.place, j.salary].filter(Boolean).join(" · ");
  const go = safe(j.applyUrl) || safe(j.url) || safe(j.careerUrl), ziel = $("#aText");
  $("#aLink").hidden = !go; if (go) $("#aLink").href = go;
  $("#aLink").textContent = safe(j.applyUrl) ? "Zur Bewerbung" : "Zur Anzeige";
  merkKnopf(j);
  ziel.textContent = "Beschreibung wird geladen …"; ziel.dataset.id = j.id; open("#anzeige");
  let t = S.saved[j.id]?.voll, fehler = false;
  if (!t) try { t = (await texte())[j.id]; } catch { fehler = true; }
  if (ziel.dataset.id !== j.id) return;
  ziel.innerHTML = t ? formatiert(t) : `<p>${fehler ? "Die Beschreibung konnte nicht geladen werden. Prüfe die Verbindung." : "Zu dieser Stelle gibt es hier keinen Text. Öffne die Anzeige."}</p>`;
}

$("#feed").addEventListener("click", (e) => {
  const b = e.target.closest("[data-a]");
  if (!b) return;
  const el = b.closest("article"), id = el.dataset.id, j = S.list.find((x) => x.id === id), a = b.dataset.a;
  if (a === "lesen") return lesen(j);
  if (a === "hide") {
    $("#gText").value = ""; $("#gF").textContent = `${j.title} · ${j.company}`; $("#grund").dataset.id = id;
    return open("#grund");
  }
  if (a === "applied") {
    const datumAlt = S.applied[id], war = S.saved[id];
    const sichern = () => { store.set("applied", S.applied); store.set("saved", S.saved); render(false); };
    if (datumAlt) delete S.applied[id];
    else {
      const d = new Date(), { neu, ...rest } = j;
      S.applied[id] = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      S.saved[id] ??= rest; // auch merken, damit die Stelle nach dem Löschen der Anzeige auffindbar bleibt
    }
    sichern(); if (S.saved[id]) textSichern(id);
    return toast(datumAlt ? "Nicht mehr als beworben markiert" : "Beworben. Du findest sie unter „Gemerkt“", () => {
      if (datumAlt) S.applied[id] = datumAlt; else { delete S.applied[id]; if (!war) delete S.saved[id]; }
      sichern();
    });
  }
  merken(j);
  $(`article[data-id="${CSS.escape(id)}"] [data-a="saved"]`)?.focus({ preventScroll: true });
});
function merken(j) {
  if (S.saved[j.id]) delete S.saved[j.id];
  else { const { neu, weg, ...rest } = j; S.saved[j.id] = rest; }
  store.set("saved", S.saved);
  if (S.saved[j.id]) textSichern(j.id);
  $("#savedN").textContent = offen() || "";
  if (S.view === "gemerkt") return render(false);
  const el = $(`article[data-id="${CSS.escape(j.id)}"]`); if (el) el.outerHTML = card(j);
}
function merkKnopf(j) {
  const b = $("#aMerken"), an = !!S.saved[j.id];
  b.hidden = !!S.applied[j.id]; b.setAttribute("aria-pressed", an); b.textContent = an ? "✓ Gemerkt" : "Merken";
  b.onclick = () => { merken(j); merkKnopf(j); };
}
$("#beworben").onclick = () => { S.mitBeworben = !S.mitBeworben; store.set("mitBeworben", S.mitBeworben); render(); };
$(".tabs").onclick = (e) => { const v = e.target.closest("button")?.dataset.view; if (v) { S.view = v; store.set("view", v); render(); } };
$("#firmen").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  const x = $("#firmen").scrollLeft; S.firma = b.dataset.id || null; render(); $("#firmen").scrollLeft = x;
};

// Passt nicht: Stelle ausblenden und den Grund nur auf diesem Gerät merken
function passtNicht(grund) {
  const id = $("#grund").dataset.id, j = S.list.find((x) => x.id === id);
  $("#grund").close();
  if (!j) return;
  const war = S.saved[id], alt = S.feedback[id];
  const sichern = () => { store.set("hidden", [...S.hidden]); store.set("saved", S.saved); store.set("feedback", S.feedback); render(false); };
  S.hidden.add(id); delete S.saved[id];
  if (grund) S.feedback[id] = { titel: j.title, firma: j.company, punkte: j.r?.score ?? null, grund, treffer: j.r?.hits ?? [], fehlt: j.r?.miss ?? [], hinweise: j.r?.warn ?? [] };
  sichern();
  toast(grund ? "Ausgeblendet, Grund gemerkt" : "Ausgeblendet", () => {
    S.hidden.delete(id); if (war) S.saved[id] = war;
    if (alt) S.feedback[id] = alt; else delete S.feedback[id];
    sichern();
  });
}
$("#gruende").onclick = (e) => { const g = e.target.dataset.g; if (g) passtNicht(g); };
$("#gForm").onsubmit = (e) => { e.preventDefault(); const t = $("#gText").value.trim(); if (t) passtNicht("Sonstiges: " + t); else $("#gText").focus(); };
$("#gOhne").onclick = () => passtNicht("");
function rueckmeldungen() {
  const l = Object.values(S.feedback);
  return `Stellenkompass: ${l.length} Rückmeldungen „Passt nicht“\n\n` + l.map((x, i) => [
    `${i + 1}. ${x.titel} (${x.firma})`, `   Grund: ${x.grund}`, `   Punkte: ${x.punkte ?? "keine Wertung"}`,
    x.treffer.length && `   Treffer: ${x.treffer.join(", ")}`, x.fehlt.length && `   Fehlt: ${x.fehlt.join(", ")}`, x.hinweise.length && `   Hinweise: ${x.hinweise.join(", ")}`,
  ].filter(Boolean).join("\n")).join("\n\n");
}
function gruendeZeigen() {
  $("#kListe").innerHTML = Object.entries(S.feedback).reverse().map(([id, x]) => `<li><div><strong>${esc(x.titel)}</strong><span>${esc(x.firma)}</span><span>${esc(x.grund)}</span></div><button type="button" class="btn" data-id="${esc(id)}" aria-label="${esc(x.titel)} zurückholen">Zurückholen</button></li>`).join("");
}
$("#passtNicht").onclick = () => {
  gruendeZeigen(); $("#kText").hidden = true;
  $("#kInfo").textContent = "Kopiere die Liste und füge sie im Chat mit Claude ein, um die Wertung zu verbessern. Sie liegt nur auf diesem Gerät.";
  open("#gruendeListe");
};
$("#kListe").onclick = (e) => {
  const id = e.target.closest("button")?.dataset.id;
  if (!id) return;
  const titel = S.feedback[id]?.titel;
  delete S.feedback[id]; S.hidden.delete(id);
  store.set("feedback", S.feedback); store.set("hidden", [...S.hidden]);
  render(false); gruendeZeigen(); $("#kText").hidden = true;
  $("#kInfo").textContent = `Zurückgeholt: ${titel}`;
  if (!Object.keys(S.feedback).length) { $("#gruendeListe").close(); toast("Zurückgeholt. Die Liste ist leer", null); }
};
$("#kopieren").onclick = async () => {
  const text = rueckmeldungen(), feld = $("#kText");
  let ok = true;
  try { await navigator.clipboard.writeText(text); } catch { ok = false; }
  $("#kInfo").textContent = ok ? "Kopiert. Füge den Text jetzt im Chat mit Claude ein." : "Automatisch kopieren ging nicht. Der Text ist unten markiert, kopiere ihn von Hand.";
  feld.value = text; feld.hidden = ok; if (!ok) feld.select();
};

// Filter
const open = (d) => { $(d).showModal(); $(d).querySelector(".sheet").scrollTop = 0; };
$$("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d || e.target.closest("[data-close]")) d.close(); }));
function syncF() {
  $("#q").value = S.f.q; $("#sort").value = S.f.sort; $("#tage").value = S.f.tage; $("#match").value = S.f.match; $("#matchV").textContent = S.f.match ? `ab ${S.f.match}` : "alle";
  $("#ort").innerHTML = `<option value="">Alle Orte</option>` + (S.data?.orte || []).map(([n]) => `<option>${esc(n)}</option>`).join("");
  $("#ort").value = S.f.ort; $("#km").value = S.f.km; $("#kmF").hidden = !S.f.ort;
  $("#wieder").hidden = !S.hidden.size;
}
function setF(p) { Object.assign(S.f, p); store.set("filter", S.f); syncF(); render(); }
$("#filterBtn").onclick = () => { syncF(); open("#filter"); };
$("#q").oninput = (e) => setF({ q: e.target.value });
$("#q").onkeydown = (e) => { if (e.key === "Enter") $("#filter").close(); };
$("#sort").onchange = (e) => setF({ sort: e.target.value });
$("#ort").onchange = (e) => setF({ ort: e.target.value });
$("#km").onchange = (e) => setF({ km: +e.target.value });
$("#tage").onchange = (e) => setF({ tage: +e.target.value });
$("#match").oninput = (e) => setF({ match: +e.target.value });
$("#reset").onclick = () => setF({ ...F0 });
$("#wieder").onclick = () => {
  const h = S.hidden, g = S.feedback;
  const setzen = (hidden, feedback) => { S.hidden = hidden; S.feedback = feedback; store.set("hidden", [...hidden]); store.set("feedback", feedback); syncF(); render(); };
  setzen(new Set(), {}); $("#filter").close();
  toast("Alle ausgeblendeten Stellen sind zurück", () => setzen(h, g));
};

async function laden() {
  try {
    const res = await fetch("jobs.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    if (S.data?.stand === data.stand) return;
    if (!S.known) { S.known = store.get("known", null); S.known = S.known && new Set(S.known); }
    data.jobs.forEach((j) => { j.neu = !!S.known && !S.known.has(j.id); });
    const erst = !S.data; S.data = data;
    store.set("known", data.jobs.map((j) => j.id));
    // Beworbene Stellen, die nicht gemerkt sind (z. B. vorher ausgeblendet), wieder auffindbar machen
    data.jobs.filter((j) => S.applied[j.id] && !S.saved[j.id]).forEach(({ neu, ...rest }) => { S.saved[rest.id] = rest; textSichern(rest.id); });
    store.set("saved", S.saved);
    if (erst) render(); else toast("Neue Stellen sind da", null), render();
  } catch {
    if (!S.data) $("#info").textContent = "Die Stellen konnten nicht geladen werden. Prüfe die Verbindung und lade die Seite neu.";
  }
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && scrollY < 200) laden(); });
laden();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
