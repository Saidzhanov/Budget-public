const texts = {
  en: {
    language: "Language", title: "Budget", date: "Balances on",
    account: "Category", today: "Today", selected: "Selected date", income: "Income",
    expense: "Expense",
    reserve: "Savings and reserves", available: "Available", overspent: "Overspent",
    carried: "Carried forward", target: "Monthly target", allocated: "Allocated this month",
    usage: "Remaining budget", spent: "Spent this month", hidden: "Hidden from new entries", journal: "View in Journal",
    returnGross: "Return to Gross", returnAmount: `Amount to return (${bookCurrency})`, returnFailed: "Could not return funds. Check the amount and available balance.",
    empty: "No amounts above one cent for these dates.", loading: "Loading budget…",
    failed: "Could not load the budget. Try selecting the date again."
  },
  ru: {
    language: "Язык", title: "Бюджет", date: "Остатки на дату",
    account: "Статья", today: "Сегодня", selected: "Выбранная дата", income: "Доходы за месяц",
    expense: "Статьи расходов",
    reserve: "Накопления и резервы", available: "Доступно", overspent: "Перерасход",
    carried: "Перенос", target: "Месячная норма", allocated: "Распределено за месяц",
    usage: "Остаток бюджета", spent: "Потрачено за месяц", hidden: "Скрыта при вводе", journal: "Открыть в журнале",
    returnGross: "Вернуть на Gross", returnAmount: `Сумма возврата (${bookCurrency})`, returnFailed: "Не удалось вернуть средства. Проверьте сумму и доступный остаток.",
    empty: "На эти даты нет сумм больше одной копейки по модулю.",
    loading: "Загружаем бюджет…", failed: "Не удалось загрузить бюджет. Попробуйте выбрать дату ещё раз."
  }
};
const dateInput = document.getElementById("budget-date");
const status = document.getElementById("budget-status");
const categories = document.getElementById("budget-categories");
const today = new Date();
const todayText = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"), String(today.getDate()).padStart(2, "0")].join("-");
const params = new URLSearchParams(location.search);
const legacyMonth = params.get("month");
dateInput.value = params.get("date") || todayText;
if (!params.has("date") && /^\d{4}-(0[1-9]|1[0-2])$/.test(legacyMonth ?? "") && legacyMonth !== todayText.slice(0, 7)) {
  const end = new Date(legacyMonth + "-01T00:00:00Z");
  end.setUTCMonth(end.getUTCMonth() + 1, 0);
  dateInput.value = end.toISOString().slice(0, 10);
}
if (!dateInput.value) dateInput.value = todayText;
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let data = null;
let notice = null;
let version = 0;
const openedCategories = new Set();

function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  if (className) item.className = className;
  return item;
}

const cad = amount => formatAmount(amount, bookCurrency, language);

function returnForm(item, t) {
  const details = node("details");
  const form = node("form", "", "expense-actions");
  const label = node("label", t.returnAmount);
  const input = node("input");
  input.inputMode = "decimal";
  input.required = true;
  const submit = node("button", t.returnGross);
  const message = node("span");
  message.setAttribute("role", "status");
  label.append(input);
  form.append(label, submit, message);
  details.append(node("summary", t.returnGross), form);
  let requestId = crypto.randomUUID();
  input.addEventListener("input", () => { requestId = crypto.randomUUID(); });
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const amount = parseBookAmount(input.value);
    if (!amount || amount > item.available) {
      message.textContent = t.returnFailed;
      return;
    }
    input.disabled = submit.disabled = true;
    try {
      const response = await budgetFetch("/api/budget/return", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({request_id: requestId, account: item.id, booked_on: todayText, cad_minor: amount})
      });
      if (!response.ok) throw new Error("Return to Gross");
      const {entry} = await response.json();
      location.assign("/journal?" + new URLSearchParams({entry}));
    } catch {
      message.textContent = t.returnFailed;
      input.disabled = submit.disabled = false;
    }
  });
  return details;
}

const columnAmount = value => node("strong", cad(value).slice(0, -4), value < 0 ? "deficit" : "");

function categoryCard(item, current, t) {
  const card = node("details", "", "card money-account");
  card.dataset.category = item.id;
  card.open = openedCategories.has(item.id);
  card.addEventListener("toggle", () => {
    if (!card.isConnected) return;
    if (card.open) openedCategories.add(item.id);
    else openedCategories.delete(item.id);
  });
  const summary = node("summary", "", "money-grid");
  const identity = node("span");
  identity.append(node("strong", item.name));
  if (item.hidden) identity.append(node("span", t.hidden, "meta category-note"));
  summary.append(identity, columnAmount(current.available), columnAmount(item.available));
  if (item.kind === "budget") {
    const funded = item.carried + item.allocated;
    const progress = node("progress", "", "category-progress");
    progress.max = Math.max(funded, 1);
    progress.value = funded > 0 ? Math.max(0, Math.min(item.available, funded)) : 0;
    progress.classList.toggle("low-budget", funded > 0 && item.available >= 0 && item.available / funded < 0.1);
    progress.classList.toggle("over-budget", item.available < 0);
    progress.setAttribute("aria-label", t.usage + ": " + item.name);
    progress.setAttribute("aria-valuetext", cad(item.available) + " / " + cad(funded));
    summary.append(progress);
  }
  const details = node("dl");
  for (const [label, value] of [
    [t.carried, item.carried], [t.target, item.norm], [t.allocated, item.allocated], [t.spent, item.spent]
  ]) details.append(node("dt", label), node("dd", cad(value)));
  const link = node("a", t.journal, "message-link");
  link.href = "/journal?" + new URLSearchParams({account: item.id, month: data.month, to: data.as_of});
  card.append(summary, details, link);
  if (item.available > 0 && data.as_of === todayText) card.append(returnForm(item, t));
  return card;
}

function render() {
  const t = texts[language];
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(item => item.textContent = t[item.dataset.text]);
  status.textContent = notice ? t[notice] : "";
  categories.replaceChildren();
  if (!data) return;
  const columns = node("div", "", "money-grid money-columns");
  const dateFormat = new Intl.DateTimeFormat(language, {dateStyle: "short", timeZone: "UTC"});
  const category = node("span", t.account);
  category.append(node("small", bookCurrency));
  columns.append(category);
  for (const [label, day] of [[t.today, data.today], [t.selected, data.as_of]]) {
    const column = node("span", label);
    column.append(node("small", dateFormat.format(new Date(day + "T00:00:00Z"))));
    columns.append(column);
  }
  categories.append(columns);
  const current = new Map(data.current.map(item => [item.id, item]));
  const currentIncome = new Map(data.current_income.map(item => [item.id, item.received]));
  const income = data.income.filter(item => Math.abs(item.received) > 1 || Math.abs(currentIncome.get(item.id) ?? 0) > 1);
  if (income.length) {
    const group = node("section");
    group.append(node("h2", t.income));
    for (const item of income) {
      const row = node("div", "", "card money-account");
      const line = node("div", "", "money-grid");
      line.append(node("strong", item.name), columnAmount(currentIncome.get(item.id) ?? 0), columnAmount(item.received));
      row.append(line);
      group.append(row);
    }
    categories.append(group);
  }
  for (const [kind, label] of [["budget", t.expense], ["reserve", t.reserve]]) {
    const items = data.categories.filter(item => item.kind === kind &&
      [item, current.get(item.id)].some(row => ["carried", "allocated", "spent", "available"].some(key => Math.abs(row?.[key]) > 1)));
    if (!items.length) continue;
    const group = node("section");
    group.append(node("h2", label));
    for (const item of items) {
      group.append(categoryCard(item, current.get(item.id) ?? item, t));
    }
    categories.append(group);
  }
  if (categories.childElementCount === 1) categories.replaceChildren(node("p", t.empty));
}

async function load() {
  const request = ++version;
  const date = dateInput.value;
  data = null;
  notice = date ? "loading" : null;
  render();
  if (!date) return;
  try {
    const response = await budgetFetch("/api/budget/overview?" + new URLSearchParams({date}));
    if (!response.ok) throw new Error("Overview request");
    const result = await response.json();
    if (request !== version) return;
    data = result;
    notice = null;
  } catch {
    if (request !== version) return;
    notice = "failed";
  }
  render();
}

dateInput.addEventListener("change", load);
load();

window.addEventListener("budget:changed", load);
