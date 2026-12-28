"use strict";
const $ = (s) => document.querySelector(s);
const log = $("#log"),
  field = $("textarea"),
  trace = $("#trace");
let busy = false,
  pending = false,
  examples = [],
  demo = false;
function el(parent, tag, text = "", cls = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  parent.append(n);
  return n;
}
async function request(path, body) {
  const r = await fetch(
    path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const d = await r.json();
  if (!r.ok) throw Error(d.error || "Requête refusée.");
  return d;
}
function lock(value) {
  busy = value;
  document
    .querySelectorAll("button,textarea")
    .forEach(
      (n) =>
        (n.disabled =
          busy ||
          (pending &&
            !n.closest(".actions") &&
            n.id !== "reset" &&
            n.id !== "reload")),
    );
}
function bottom() {
  log.scrollTop = log.scrollHeight;
}
function bubble(msg, who = "") {
  const row = el(log, "div", "", who === "me" ? "row me" : "row");
  if (who !== "me") el(row, "span", "S", "avatar");
  el(row, "div", msg, "bubble " + who);
  bottom();
  return row;
}
function showTrace(d = {}) {
  trace.replaceChildren();
  const t = d.trace,
    m = d.metrics;
  if (t) {
    el(trace, "code", t.name);
    el(trace, "small", t.etat + (demo ? " · Simulation" : ""));
    const panel = el(trace, "details");
    el(
      panel,
      "summary",
      t.result ? "Paramètres et résultat" : "Paramètres proposés",
    );
    el(
      panel,
      "pre",
      JSON.stringify({ arguments: t.args, resultat: t.result }, null, 2),
    );
  } else
    el(
      trace,
      "p",
      d.reply
        ? "Aucune fonction exécutée."
        : "L’appel de fonction et son résultat apparaîtront ici.",
    );
  if (m)
    el(
      trace,
      "small",
      [
        m.appels + " appel(s)",
        m.latence_s + " s",
        (m.tokens ?? "—") + " tokens",
        (m.tokens_s ?? "—") + " tok/s",
      ].join(" · "),
    );
}
function choice(parent, msg, title) {
  const b = el(parent, "button", title || msg);
  b.onclick = () => {
    field.value = msg;
    $("#shortcuts").open = false;
    field.focus();
  };
}
function welcome() {
  log.replaceChildren();
  showTrace();
  bubble(
    "Bonjour ! Je peux vous aider à résoudre un problème sur Scola, vérifier votre offre ou suivre un ticket. Que souhaitez-vous faire ?",
  );
  const g = el(log, "div", "", "suggestions");
  examples
    .slice(0, 4)
    .forEach((v, i) =>
      choice(
        g,
        v,
        [
          "Résoudre l’erreur E104",
          "Consulter mon offre",
          "Suivre le ticket #101",
          "Créer un ticket",
        ][i],
      ),
    );
  log.scrollTop = 0;
}
async function check() {
  const d = await request("/status");
  demo = d.demo;
  examples = d.examples;
  const b = $("#status"),
    n = $("#notice");
  b.className = demo ? "demo" : d.error ? "error" : "";
  b.textContent = demo
    ? "Simulation"
    : d.error
      ? "Vérifier Ollama"
      : "Ollama connecté";
  n.hidden = !demo && !d.error;
  n.className = d.error ? "error" : "";
  n.textContent =
    d.error ||
    "Simulation guidée sans IA • Utilisez les exemples. Les tickets de cette session sont temporaires.";
  $("#model").textContent = demo
    ? "Réponses prédéfinies"
    : d.model + " " + (d.quant || "");
  $("#role").textContent = d.readonly ? "Lecture seule" : "Compte de test";
  $("#examples").replaceChildren();
  examples.forEach((v) => choice($("#examples"), v));
}
async function tickets() {
  const a = await request("/account");
  $("#name").textContent = a.nom;
  $("#count").textContent = a.tickets.length;
  const list = $("#tickets");
  list.replaceChildren();
  for (const item of a.tickets) {
    const b = el(list, "button", "#" + item.id, "ticket");
    el(
      b,
      "span",
      item.statut,
      "tag" + (item.statut === "Résolu" ? "" : " active"),
    );
    el(b, "p", item.description);
    b.title = item.description;
    b.onclick = () => {
      if (demo && item.id !== 101) {
        bubble(
          "Aperçu local #" +
            item.id +
            " · " +
            item.statut +
            "\n" +
            item.description,
        );
        return;
      }
      field.value = "Où en est le ticket " + item.id + " ?";
      field.focus();
    };
  }
}
function confirmPlan(d) {
  pending = true;
  const card = el(log, "div", "", "pending"),
    a = d.trace.args;
  el(
    card,
    "b",
    a.ticket_id
      ? "Ajouter une note au ticket #" + a.ticket_id
      : "Créer un ticket",
  );
  el(card, "p", a.description || a.message);
  el(card, "small", "Confirmation valable 3 minutes");
  const buttons = el(card, "div", "", "actions");
  for (const ok of [true, false]) {
    const b = el(
      buttons,
      "button",
      ok ? "Confirmer" : "Annuler",
      ok ? "primary" : "light",
    );
    b.onclick = () => {
      if (busy) return;
      buttons.remove();
      pending = false;
      el(card, "small", ok ? "Confirmation envoyée" : "Annulation demandée");
      send("/decision", { token: d.pending, accord: ok });
    };
  }
}
function fail(e) {
  bubble(
    e.message === "Failed to fetch"
      ? "Serveur local indisponible. Vérifiez les tickets avant de réessayer."
      : e.message,
    "error",
  );
}
async function send(path, body) {
  if (busy) return;
  lock(true);
  $("#shortcuts").open = false;
  const wait = bubble("Traitement en cours…");
  const start = Date.now();
  const timer = setInterval(() => {
    const seconds = Math.floor((Date.now() - start) / 1000);
    wait.querySelector(".bubble").textContent =
      "Traitement local en cours · " +
      seconds +
      " s" +
      (seconds >= 20
        ? "\nSur processeur, une réponse peut prendre plusieurs minutes."
        : "");
  }, 1000);
  try {
    const d = await request(path, body);
    wait.remove();
    bubble(d.reply);
    showTrace(d);
    if (d.pending) confirmPlan(d);
    if (d.receipt) {
      el(log, "div", d.receipt, "receipt");
      await tickets();
    }
    if (d.warning) bubble(d.warning, "error");
    if (d.trace?.result) {
      const details = el(log, "details", "", "receipt");
      el(details, "summary", "Résultat vérifié · " + d.trace.name);
      el(details, "pre", JSON.stringify(d.trace.result, null, 2));
    }
  } catch (e) {
    wait.remove();
    showTrace();
    fail(e);
  } finally {
    clearInterval(timer);
    lock(false);
    bottom();
    if (!pending) field.focus();
  }
}
$("form").onsubmit = (e) => {
  e.preventDefault();
  const msg = field.value.trim();
  if (!msg || pending || busy) return;
  field.value = "";
  $(".suggestions")?.remove();
  bubble(msg, "me");
  send("/chat", { message: msg });
};
field.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("form").requestSubmit();
  }
};
$("#reset").onclick = async () => {
  lock(true);
  try {
    await request("/reset", {});
    pending = false;
    field.value = "";
    welcome();
    $("#shortcuts").open = false;
  } catch (e) {
    fail(e);
  } finally {
    lock(false);
  }
};
$("#reload").onclick = () =>
  tickets()
    .then(() => lock(busy))
    .catch(fail);
$("#status").onclick = () => check().catch(fail);
lock(true);
Promise.all([check(), tickets()])
  .then(welcome)
  .catch(fail)
  .finally(() => lock(false));
