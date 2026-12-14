const words = {
  en: {language: "Language", add: "New entry", journal: "Journal", title: "Transfer, exchange or debt",
    kind: "Operation", transfer: "Transfer", exchange: "Exchange", lend: "Lend money", collect: "Collect debt",
    borrow: "Borrow money", repay: "Repay debt", from: "From account", to: "To account",
    currency: "Currency", sentCurrency: "Currency sent", amount: "Amount", sentAmount: "Amount sent", receivedCurrency: "Currency received",
    received: "Amount received", cad: `Equivalent in ${bookCurrency}`, date: "Posting date", memo: "Note (optional)",
    transferCad: `${bookCurrency} estimate (used when acquisition cost is unavailable)`,
    save: "Save operation", saving: "Saving…", unavailable: "No matching accounts or currencies. Check Accounts.",
    loading: "Loading accounts…", invalid: "Enter positive amounts with the allowed decimal places for each currency.",
    failed: "Could not save. Check the accounts, currencies and amounts.",
    repeatMissing: "Could not copy the original operation. Check the available accounts and currencies.",
    correct: "Correct entry", saveCorrection: "Save correction"},
  ru: {language: "Язык", add: "Новая операция", journal: "Журнал", title: "Перевод, обмен или долг",
    kind: "Операция", transfer: "Перевод", exchange: "Обмен", lend: "Выдать заём", collect: "Получить возврат займа",
    borrow: "Взять в долг", repay: "Погасить долг", from: "Откуда", to: "Куда",
    currency: "Валюта", sentCurrency: "Валюта списания", amount: "Сумма", sentAmount: "Сумма списания", receivedCurrency: "Валюта зачисления",
    received: "Сумма зачисления", cad: `Эквивалент в ${bookCurrency}`, date: "Дата проводки", memo: "Комментарий (необязательно)",
    transferCad: `Оценка в ${bookCurrency}, если учётная стоимость неизвестна`,
    save: "Сохранить операцию", saving: "Сохраняем…", unavailable: "Нет подходящих счетов или валют. Проверьте настройки счетов.",
    loading: "Загрузка счетов…", invalid: "Введите положительные суммы с допустимой для каждой валюты точностью.",
    failed: "Не удалось сохранить. Проверьте счета, валюты и суммы.",
    repeatMissing: "Не удалось скопировать операцию. Проверьте доступные счета и валюты.",
    correct: "Исправление операции", saveCorrection: "Сохранить исправление"}
};
const routes = {
  transfer: ["wallet", "wallet"], exchange: ["wallet", "wallet"],
  "give debt": ["wallet", "receivable"], "collect debt": ["receivable", "wallet"],
  "take on debt": ["payable", "wallet"], "return debt": ["wallet", "payable"]
};
const form = document.getElementById("movement");
const fields = form.elements;
const params = new URLSearchParams(location.search);
const correction = params.get("correct");
const embedded = params.get("panel") === "1";
const creatingTemplate = params.get("createTemplate") === "1";
const editingTemplate = creatingTemplate ? params.get("templateDraft") : null;
let loadingTemplate = params.has("templateDraft");
enableTemplateEditor(fields, creatingTemplate);
const initial = params.get("kind");
if (Object.hasOwn(routes, initial)) {
  fields.kind.value = initial;
  fields.kind.disabled = Boolean(correction || editingTemplate);
  if (embedded) {
    const choices = initial === "transfer" || initial === "exchange" ?
      [initial] : ["give debt", "collect debt", "take on debt", "return debt"];
    for (const option of Array.from(fields.kind.options)) {
      if (!choices.includes(option.value)) option.remove();
    }
    fields.kind.parentElement.hidden = choices.length === 1;
  }
}
const status = document.getElementById("movement-status");
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let accounts = null;
let requestId = crypto.randomUUID();
let saving = false;
let notice = "loading";
const today = new Date();
fields.booked_on.value = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"),
  String(today.getDate()).padStart(2, "0")].join("-");

function fill(select, values) {
  const previous = select.value;
  select.replaceChildren(...values.map(([value, label]) => new Option(label, value)));
  if (values.some(([value]) => value === previous)) select.value = previous;
}
function updateRoutes() {
  if (!accounts) return;
  const [from, to] = routes[fields.kind.value];
  const exchange = fields.kind.value === "exchange";
  fill(fields.sender, accounts.filter(a => a.kind === from).map(a => [a.id, a.name]));
  fill(fields.recipient, accounts.filter(a => a.kind === to &&
    (exchange || a.id !== fields.sender.value)).map(a => [a.id, a.name]));
  const source = accounts.find(a => a.id === fields.sender.value);
  const target = accounts.find(a => a.id === fields.recipient.value);
  const sourceCodes = source?.currencies ?? [];
  const targetCodes = target?.currencies ?? [];
  let codes = sourceCodes;
  if (source && target && !exchange) {
    codes = sourceCodes.filter(code => targetCodes.includes(code));
  }
  if (exchange) codes = sourceCodes.filter(code => targetCodes.some(other => other !== code));
  fill(fields.currency, codes.map(code => [code, code]));
  fill(fields.received_currency, exchange ?
    targetCodes.filter(code => code !== fields.currency.value).map(code => [code, code]) : []);
  document.getElementById("received-currency").hidden = !exchange;
  document.getElementById("received-amount").hidden = !exchange;
  fields.received.required = exchange;
  const needsCad = fields.currency.value !== bookCurrency && (!exchange || fields.received_currency.value !== bookCurrency);
  document.getElementById("movement-cad").hidden = !needsCad;
  fields.cad.required = needsCad;
  notice = !fields.sender.value || !fields.recipient.value || !fields.currency.value ||
    (exchange && !fields.received_currency.value) ? "unavailable" : null;
  render();
}
function render() {
  const t = {...words[language], ...templateText[language]};
  if (fields.kind.value === "exchange") {
    t.currency = t.sentCurrency;
    t.amount = t.sentAmount;
  }
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(node => {
    const key = node.dataset.text;
    node.textContent = t[correction && key === "title" ? "correct" :
      key === "cad" && fields.kind.value === "transfer" ? "transferCad" : key];
  });
  status.textContent = notice ? t[notice] : "";
  form.querySelector("fieldset").disabled = saving || loadingTemplate || !accounts;
  const save = form.querySelector('button[type="submit"]');
  save.textContent = t[saving ? "saving" : creatingTemplate ? "templateSave" : correction ? "saveCorrection" : "save"];
  save.disabled = saving || notice === "unavailable";
}

form.addEventListener("input", () => { requestId = crypto.randomUUID(); });
for (const field of ["kind", "sender", "recipient", "currency", "received_currency"]) {
  fields[field].addEventListener("change", updateRoutes);
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (saving || loadingTemplate || notice === "unavailable") return;
  const exchange = fields.kind.value === "exchange";
  const amount = parseMinor(fields.amount.value, fields.currency.value);
  const received = exchange ? parseMinor(fields.received.value, fields.received_currency.value) : null;
  const cad = fields.currency.value === bookCurrency ? amount :
    exchange && fields.received_currency.value === bookCurrency ? received : parseBookAmount(fields.cad.value);
  if (!amount || !cad || (exchange && !received)) {
    notice = "invalid";
    render();
    return;
  }
  const payload = {
    kind: fields.kind.value, request_id: requestId, sender: fields.sender.value, recipient: fields.recipient.value,
    booked_on: fields.booked_on.value, currency: fields.currency.value, amount_minor: amount,
    cad_minor: cad, memo: fields.memo.value,
    ...(correction ? {corrects: correction} : {}),
    ...(exchange ? {received_minor: received, received_currency: fields.received_currency.value} : {})
  };
  saving = true;
  notice = null;
  render();
  try {
    if (creatingTemplate) {
      await saveTemplateDraft(fields.template_name.value, payload, embedded, editingTemplate);
      return;
    }
    const response = await budgetFetch("/api/movement", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
    });
    if (!response.ok) throw new Error("Movement request");
    const data = await response.json();
    (embedded ? window.top : window).location.assign("/journal?entry=" + encodeURIComponent(data.entry));
  } catch {
    notice = "failed";
    saving = false;
    render();
  }
});
render();
async function repeatMovement(entry) {
  const response = await budgetFetch("/api/journal?" + new URLSearchParams({entry}));
  if (!response.ok) throw new Error("Journal request");
  const {groups} = await response.json();
  const group = groups.find(row => row.operations.some(item => item.id === entry));
  const operation = group?.operations.find(item => item.id === entry);
  if (operation?.kind !== fields.kind.value || operation.postings.length !== 2) throw new Error("Movement unavailable");
  if (correction) fields.booked_on.value = group.booked_on;
  const [sent, received] = operation.postings;
  const exchange = operation.kind === "exchange";
  const currency = sent.currency ?? received.currency ?? bookCurrency;
  const sender = accounts.find(account => account.id === sent.account);
  const recipient = accounts.find(account => account.id === received.account);
  const [from, to] = routes[operation.kind];
  if (sender?.kind !== from || recipient?.kind !== to || sent.cad_minor >= 0 ||
      !sender.currencies.includes(currency) || !recipient.currencies.includes(exchange ? received.currency : currency)) {
    throw new Error("Movement options changed");
  }
  fields.sender.value = sender.id;
  updateRoutes();
  fields.recipient.value = recipient.id;
  updateRoutes();
  fields.currency.value = currency;
  updateRoutes();
  if (exchange) {
    fields.received_currency.value = received.currency;
    fields.received.value = minorInput(received.currency_minor, received.currency);
  }
  fields.amount.value = minorInput(Math.abs(sent.currency_minor ?? received.currency_minor ?? sent.cad_minor), currency);
  fields.cad.value = bookInput(-sent.cad_minor);
  fields.memo.value = operation.memo;
  params.delete("repeat");
  history.replaceState(null, "", "/movement?" + params);
  updateRoutes();
}

async function loadTemplateMovement(id) {
  const {name, draft} = await templateDraft(id);
  if (editingTemplate) fields.template_name.value = name;
  if (draft.kind !== fields.kind.value) throw new Error("Template kind");
  for (const key of ["sender", "recipient", "currency", ...(draft.kind === "exchange" ? ["received_currency"] : [])]) {
    if (!Array.from(fields[key].options).some(option => option.value === draft[key])) {
      throw new Error("Template options changed");
    }
    fields[key].value = draft[key];
    updateRoutes();
  }
  fields.amount.value = minorInput(draft.amount_minor, draft.currency);
  fields.cad.value = minorInput(draft.cad_minor, bookCurrency);
  if (draft.kind === "exchange") fields.received.value = minorInput(draft.received_minor, draft.received_currency);
  fields.memo.value = draft.memo;
}

fetch("/api/accounts").then(response => {
  if (!response.ok) throw new Error("Accounts request");
  return response.json();
}).then(async data => {
  setCurrencyPrecision(data.precision);
  accounts = data.accounts.filter(account => !account.hidden);
  updateRoutes();
  const entry = correction ?? params.get("repeat");
  if (entry || params.has("templateDraft")) {
    try {
      if (entry) await repeatMovement(entry);
      else await loadTemplateMovement(params.get("templateDraft"));
    } catch {
      notice = "repeatMissing";
      render();
    }
  }
  loadingTemplate = false;
  render();
}).catch(() => {
  loadingTemplate = false;
  notice = "failed";
  render();
});
