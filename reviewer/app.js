"use strict";
const get = id => document.getElementById(id);
const sample = get("memo").value;
let generation = 0;
function invalidate() {
  generation++;
  document.body.classList.add("dirty");
  get("notice").textContent = "Параметры изменились. Проверьте записку заново.";
  get("context").textContent = "";
  get("copy-status").textContent = "";
  if (get("case").valueAsNumber !== 25) get("scenario").value = "original";
  get("scenario").disabled = get("case").valueAsNumber !== 25;
  get("periods").disabled = get("scenario").value !== "original";
  if (get("periods").disabled) get("periods").value = 4;
}
function node(tag, text, cls) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function draw({report, packet}, input) {
  const findings = get("findings");
  findings.replaceChildren();
  const days = report.period_days;
  const horizon = report.required_periods ? days * report.required_periods + " дн." : "не задан";
  get("context").textContent = input.case + " · Период " + days + " дн. · Горизонт проверки " + horizon;
  const total = report.findings.length;
  get("counter").textContent = "Распознано " + (total - (report.counts.unparsed || 0)) + " из " + total;
  for (const f of report.findings) {
    const card = document.createElement("article");
    card.append(node("span", f.label, "status " + f.status), node("p", "«" + f.quote + "»", "quote"),
      node("p", f.explanation, "reason"));
    if (f.evidence.length) {
      const details = document.createElement("details");
      details.append(node("summary", "Данные и контракт"));
      for (const path of f.evidence) {
        const data = path.split("/").slice(1).reduce((obj, k) => obj[k], packet);
        details.append(node("pre", path + "\n" + JSON.stringify(data, null, 2)));
      }
      card.append(details);
    }
    findings.append(card);
  }
  get("revision").textContent = report.revised_memo;
  get("step").textContent = report.next_step;
  document.body.classList.remove("dirty");
  get("notice").textContent = "";
}
async function submit() {
  invalidate();
  const current = generation;
  const input = {case: "case_" + get("case").value.padStart(3, "0"),
    periods: get("periods").valueAsNumber || null, scenario: get("scenario").value, text: get("memo").value};
  get("notice").textContent = "Проверяем…";
  try {
    const response = await fetch("/review", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(input)});
    const data = await response.json();
    if (current !== generation) return;
    if (!response.ok) throw Error(data.error);
    draw(data, input);
  } catch (error) {
    if (current === generation) get("notice").textContent = "Проверка не выполнена. " + error.message;
  }
}
get("editor").addEventListener("input", invalidate);
get("editor").addEventListener("submit", e => {e.preventDefault(); submit();});
get("restore").addEventListener("click", () => {
  get("editor").reset();
  get("memo").value = sample;
  submit();
});
get("copy").addEventListener("click", async () => {
  const text = get("revision").textContent + "\n\n" + get("step").textContent;
  try {
    await navigator.clipboard.writeText(text);
    get("copy-status").textContent = "Текст скопирован.";
  } catch {
    get("copy-status").textContent = "Скопируйте текст вручную.";
  }
});
submit();
