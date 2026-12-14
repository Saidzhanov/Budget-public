const strings = {
  en: {
    language: "Language", moneyTab: "Money", reportsTab: "Reports", settingsTab: "Accounts", newExpense: "+ Expense", budgetTab: "Budget", journalTab: "Journal", openJournal: "View batch in journal", title: "Prepare Monthly Budget", back: "Back to Budget", date: "Posting date",
    available: "Available to allocate", carriedGross: "Already on Gross",
    income: "Income to collect", fill: "Use suggested amounts", confirm: "Confirm allocation",
    grossMustBeZero: "Remaining Gross must be zero",
    budget: "Expense categories", reserve: "Reserves", carry: "Carried forward", norm: "Target",
    deficit: "Past overspending", history: "Last three months", topup: `Allocate (${bookCurrency})`, remaining: "Remaining on Gross",
    over: "Overallocated", loading: "Loading budget…", invalid: "Enter nonnegative amounts with the book currency?s allowed decimal places.",
    changed: "Balances changed. Review the updated amounts before confirming again.",
    saved: "Budget saved. Entries created", empty: "There is nothing to allocate on this date.",
    failed: "Request failed. Check the server connection and try again.", retry: "Reload balances",
    saving: "Saving…", retryDate: "Choose a valid posting date.", rejected: "Could not save this allocation. Reload balances to check the draft.",
    names: {groceries: "Groceries", household: "Household", travel: "Travel"}
  },
  ru: {
    language: "Язык", moneyTab: "Деньги", reportsTab: "Отчёты", settingsTab: "Счета", newExpense: "+ Расход", budgetTab: "Бюджет", journalTab: "Журнал", openJournal: "Открыть пакет в журнале", title: "Подготовить бюджет на месяц", back: "Вернуться к бюджету", date: "Дата проводок",
    available: "Доступно для распределения", carriedGross: "Уже на Gross",
    income: "Доходы к сбору", fill: "Подставить рекомендуемые суммы", confirm: "Подтвердить распределение",
    grossMustBeZero: "Остаток на Gross должен быть нулевым",
    budget: "Статьи расходов", reserve: "Резервы", carry: "Перенос", norm: "Норма",
    deficit: "Прошлый перерасход", history: "Последние три месяца", topup: `Пополнить (${bookCurrency})`, remaining: "Остаток Gross",
    over: "Сверх доступного", loading: "Загружаем бюджет…", invalid: "Введите неотрицательную сумму с допустимым для валюты числом знаков.",
    changed: "Остатки изменились. Проверьте обновлённые суммы перед подтверждением.",
    saved: "Бюджет сохранён. Создано операций", empty: "На эту дату распределять нечего.",
    failed: "Запрос не выполнен. Проверьте связь с сервером и попробуйте ещё раз.", retry: "Обновить остатки",
    saving: "Сохраняем…", retryDate: "Выберите дату проводок.", rejected: "Распределение не сохранилось. Обновите остатки и проверьте черновик.",
    names: {groceries: "Продукты", household: "Дом и быт", travel: "Поездки"}
  }
};

const byId = id => document.getElementById(id);
const dateInput = byId("date");
const confirm = byId("confirm");
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let preview = null;
let batchId = null;
let values = {};
let message = null;
let saving = false;
let loadVersion = 0;
const historyOpen = new Set();

const money = cents => formatAmount(cents, bookCurrency, language);

function showMessage() {
  const box = byId("message");
  box.textContent = message ? strings[language][message.key] +
    (message.count === undefined ? "" : ": " + message.count + ".") : "";
  if (message?.batch) {
    const link = document.createElement("a");
    link.className = "message-link";
    link.href = "/journal?batch=" + encodeURIComponent(message.batch);
    link.textContent = strings[language].openJournal;
    box.append(" ", link);
  }
  if (message?.retry) {
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "secondary";
    retry.textContent = strings[language].retry;
    retry.addEventListener("click", () => loadDraft(true));
    box.append(" ", retry);
  }
}

function allocations() {
  return Object.fromEntries(Object.entries(values).map(([id, raw]) => [id, parseBookAmount(raw)]));
}

function updateToolbar() {
  if (!preview) return;
  const amounts = allocations();
  const invalid = Object.values(amounts).includes(null);
  const left = preview.draft.available -
    Object.values(amounts).reduce((total, amount) => total + (amount ?? 0), 0);
  byId("remaining-label").textContent = strings[language][invalid ? "invalid" : left < 0 ? "over" : "remaining"];
  byId("remaining").textContent = invalid ? "—" : money(Math.abs(left));
  byId("remaining").parentElement.dataset.over = String(left < 0 || invalid);
  confirm.disabled = saving || invalid || left !== 0 ||
    (preview.draft.income.length === 0 && Object.values(amounts).every(amount => amount === 0));
  confirm.textContent = strings[language][saving ? "saving" : !invalid && left !== 0 ? "grossMustBeZero" : "confirm"];
}

function render() {
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(element => {
    element.textContent = strings[language][element.dataset.text];
  });
  byId("plan").hidden = !preview;
  byId("toolbar").hidden = !preview;
  dateInput.disabled = saving;
  showMessage();
  if (!preview) return;
  const dictionary = strings[language];
  const { draft } = preview;
  byId("available").textContent = money(draft.available);
  byId("carried-gross").textContent = money(draft.carried_gross);
  byId("income").textContent = money(draft.available - draft.carried_gross);
  const container = byId("lines");
  container.replaceChildren();
  for (const kind of ["budget", "reserve"]) {
    const heading = document.createElement("h2");
    heading.textContent = dictionary[kind];
    container.append(heading);
    for (const line of draft.lines.filter(item => item.target.kind === kind)) {
      const id = line.target.account;
      const row = document.createElement("div");
      row.className = "card line";
      const info = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = dictionary.names[id] ?? line.name;
      info.append(name);
      for (const [label, value] of [[dictionary.carry, line.carried], [dictionary.norm, line.target.monthly_norm]]) {
        const meta = document.createElement("p");
        meta.className = "meta budget-line-value";
        meta.textContent = label + " " + money(value);
        info.append(meta);
      }
      if (line.deficit) {
        const deficit = document.createElement("p");
        deficit.className = "meta deficit";
        deficit.textContent = dictionary.deficit + " " + money(line.deficit);
        info.append(deficit);
      }
      const label = document.createElement("label");
      label.append(dictionary.topup);
      const input = document.createElement("input");
      input.type = "text";
      input.inputMode = "decimal";
      input.value = values[id];
      input.disabled = saving;
      input.setAttribute("aria-label", name.textContent + " — " + dictionary.topup);
      input.setAttribute("aria-invalid", String(parseBookAmount(input.value) === null));
      input.addEventListener("input", () => {
        values[id] = input.value;
        batchId = crypto.randomUUID();
        input.setAttribute("aria-invalid", String(parseBookAmount(input.value) === null));
        updateToolbar();
      });
      label.append(input);
      row.append(info, label);
      if (line.history?.length) {
        const details = document.createElement("details");
        details.className = "budget-history";
        details.open = historyOpen.has(id);
        details.addEventListener("toggle", () => {
          if (details.open) historyOpen.add(id);
          else historyOpen.delete(id);
        });
        const summary = document.createElement("summary");
        summary.textContent = dictionary.history;
        details.append(summary);
        const values = document.createElement("dl");
        for (const item of line.history) {
          const month = document.createElement("dt");
          month.textContent = new Intl.DateTimeFormat(language, {
            month: "short", year: "numeric", timeZone: "UTC"
          }).format(new Date(item.month + "-01T00:00:00Z"));
          const spent = document.createElement("dd");
          spent.textContent = money(item.spent);
          values.append(month, spent);
        }
        details.append(values);
        row.append(details);
      }
      container.append(row);
    }
  }
  byId("fill").disabled = saving;
  updateToolbar();
}

function suggested(lines) {
  return Object.fromEntries(lines.map(line => [line.target.account, bookInput(line.suggested)]));
}

async function loadDraft(preserveValues = false, notice = null) {
  const version = ++loadVersion;
  if (!dateInput.value) {
    preview = null;
    message = {key: "retryDate"};
    render();
    return;
  }
  preview = null;
  message = {key: "loading"};
  render();
  try {
    const response = await budgetFetch("/api/budget/draft?date=" + encodeURIComponent(dateInput.value));
    if (!response.ok) throw new Error("Draft error");
    const data = await response.json();
    if (version !== loadVersion) return;
    preview = data;
    batchId = crypto.randomUUID();
    const defaults = suggested(data.draft.lines);
    values = preserveValues
      ? Object.fromEntries(Object.entries(defaults).map(([id, value]) => [id, values[id] ?? value]))
      : defaults;
    const empty = data.draft.available === 0 && data.draft.income.length === 0;
    message = notice ?? (empty ? {key: "empty"} : null);
  } catch {
    if (version !== loadVersion) return;
    message = {key: "failed", retry: true};
  }
  render();
}

byId("fill").addEventListener("click", () => {
  values = suggested(preview.draft.lines);
  batchId = crypto.randomUUID();
  render();
});
dateInput.addEventListener("change", () => loadDraft());

confirm.addEventListener("click", async () => {
  if (saving || !preview || confirm.disabled) return;
  const request = { ...preview, batch_id: batchId, allocations: allocations() };
  saving = true;
  message = null;
  render();
  try {
    const response = await budgetFetch("/api/budget/confirm", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(request)
    });
    if (response.status === 409) {
      saving = false;
      await loadDraft(true, {key: "changed"});
      return;
    }
    if (!response.ok) {
      message = {key: "rejected", retry: true};
    } else {
      const { entries, batch_id } = await response.json();
      saving = false;
      await loadDraft(false, {key: "saved", count: entries.length, batch: batch_id});
      return;
    }
  } catch {
    message = {key: "failed"};
  }
  saving = false;
  render();
});

const today = new Date();
dateInput.value = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"),
  String(today.getDate()).padStart(2, "0")].join("-");
const selectedDate = new URLSearchParams(location.search).get("date");
if (selectedDate) {
  const fallback = dateInput.value;
  dateInput.value = selectedDate;
  if (!dateInput.value) dateInput.value = fallback;
}
loadDraft();

window.addEventListener("budget:changed", () => loadDraft(true, {key: "changed"}));
