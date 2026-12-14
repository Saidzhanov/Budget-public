const strings = {
  en: {
    language: "Language", moneyTab: "Money", reportsTab: "Reports", settingsTab: "Accounts", budgetTab: "Budget", journalTab: "Journal", expenseTab: "+ Expense",
    title: "New Expense", switchExpense: "Expense", switchIncome: "Income", switchMove: "Transfer, exchange or debt", amount: "Amount", account: "Payment account",
    currency: "Currency", conversion: "Conversion", rate: "Exchange rate", rateUnits: `${bookCurrency} per 1 unit of foreign currency`, auto: "Use reference rate", rateLoading: "Looking up the reference rate…", rateMissing: "Reference rate unavailable. Enter a rate manually.", rateSource: "Frankfurter rate dated", rateInvalid: "Enter a positive rate with up to 12 decimal places.", equivalent: `Equivalent in ${bookCurrency}`, category: "Budget category", split: "Split across categories", addSplit: "Add category", splitRemaining: "Unassigned", splitError: "Use distinct categories and allocate the full amount.", remove: "Remove", date: "Posting date",
    memo: "Note (optional)", save: "Save expense", saving: "Saving…", loading: "Loading accounts…",
    repeatMissing: "The original entry could not be copied with the current accounts and currencies.", pick: "Choose a category", invalid: "Enter a positive amount with the currency’s allowed decimal places.",
    failed: "Could not connect. Try again.", rejected: "Could not save. Check the date, currency and accounts.",
    conflict: "This expense has a different saved version. Open the journal to check it.",
    saved: "Expense saved.", open: "View in Journal", another: "Add another expense", retry: "Reload accounts"
  },
  ru: {
    language: "Язык", moneyTab: "Деньги", reportsTab: "Отчёты", settingsTab: "Счета", budgetTab: "Бюджет", journalTab: "Журнал", expenseTab: "+ Расход",
    title: "Новый расход", switchExpense: "Расход", switchIncome: "Доход", switchMove: "Перевод, обмен или долг", amount: "Сумма", account: "Счёт оплаты",
    currency: "Валюта", conversion: "Способ пересчёта", rate: "Курс", rateUnits: `${bookCurrency} за 1 единицу иностранной валюты`, auto: "Подставить справочный курс", rateLoading: "Загружаем справочный курс…", rateMissing: "Справочный курс недоступен. Введите курс вручную.", rateSource: "Курс Frankfurter от", rateInvalid: "Введите положительный курс, до 12 знаков после запятой.", equivalent: `Эквивалент в ${bookCurrency}`, category: "Статья бюджета", split: "Разбить по статьям", addSplit: "Добавить статью", splitRemaining: "Нераспределённая сумма", splitError: "Выберите разные статьи и распределите всю сумму.", remove: "Убрать", date: "Дата проводки",
    memo: "Комментарий (необязательно)", save: "Сохранить расход", saving: "Сохраняем…", loading: "Загружаем счета…",
    repeatMissing: "Не удалось скопировать операцию с текущими счетами и валютами.", pick: "Выберите статью", invalid: "Введите положительную сумму с допустимой для валюты точностью.",
    failed: "Нет связи с сервером. Попробуйте ещё раз.", rejected: "Не удалось сохранить. Проверьте дату, валюту и счета.",
    conflict: "В журнале уже есть другая версия этого расхода. Проверьте запись.",
    saved: "Расход сохранён.", open: "Открыть в журнале", another: "Добавить ещё расход", retry: "Загрузить счета заново"
  }
};

const params = new URLSearchParams(location.search);
let correction = params.get("correct");
// Accept bookmarked links to former recurring expenses as manual templates.
let templateId = params.get("templateDraft") ?? params.get("template");
const isIncome = params.get("kind") === "income";
const form = document.getElementById("expense");
const fields = form.elements;
const creatingTemplate = params.get("createTemplate") === "1";
const editingTemplate = creatingTemplate ? templateId : null;
let loadingTemplate = Boolean(templateId);
enableTemplateEditor(fields, creatingTemplate);
const status = document.getElementById("expense-status");
const equivalent = document.getElementById("expense-equivalent");
const submit = document.getElementById("save-expense");
const today = new Date();
const defaultDate = [today.getFullYear(), today.getMonth() + 1, today.getDate()]
  .map(value => String(value).padStart(2, "0")).join("-");
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let options = null;
let requestId = crypto.randomUUID();
let saving = false;
let saved = null;
let notice = "loading";
let quoteVersion = 0;
let quoteStatus = null;
let observation = null;

function renderText() {
  const t = {...strings[language], ...templateText[language]};
  if (isIncome && language === "en") Object.assign(t, {
    title: "New Income", account: "Receiving account", category: "Income category",
    pick: "Choose an income category", save: "Save income", saved: "Income saved.", another: "Add another income"
  });
  if (isIncome && language === "ru") Object.assign(t, {
    title: "Новый доход", account: "Счёт получателя", category: "Статья доходов",
    pick: "Выберите статью доходов", save: "Сохранить доход", saved: "Доход сохранён.", another: "Добавить ещё доход"
  });
  if (correction) Object.assign(t, language === "ru"
    ? {title: "Исправление операции", save: "Сохранить исправление", saved: "Исправление сохранено."}
    : {title: "Correct entry", save: "Save correction", saved: "Correction saved."});
  if (creatingTemplate) t.save = t.templateSave;
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(node => node.textContent = t[node.dataset.text]);
  if (fields.category.options.length) fields.category.options[0].textContent = t.pick;
  status.replaceChildren();
  if (notice) status.append(t[notice]);
  if (saved || (!options && notice === "failed")) {
    const actions = document.createElement("span");
    actions.className = "expense-actions";
    if (saved) {
      const link = document.createElement("a");
      link.className = "message-link";
      link.href = "/journal?entry=" + encodeURIComponent(saved);
      link.textContent = t.open;
      if (params.get("panel") === "1") link.target = "_top";
      actions.append(link);
    }
    const action = document.createElement("button");
    action.type = "button";
    action.className = "secondary";
    action.textContent = saved ? t.another : t.retry;
    action.addEventListener("click", saved ? () => {
      correction = null;
      templateId = null;
      params.delete("correct");
      params.delete("template");
      params.delete("templateDraft");
      params.delete("occurrence");
      history.replaceState(null, "", "/expense" + (params.size ? "?" + params : ""));
      resetExpense();
    } : loadOptions);
    actions.append(action);
    status.append(actions);
  }
  form.hidden = !options || Boolean(saved);
  form.querySelector("fieldset").disabled = saving || loadingTemplate;
  submit.textContent = t[saving ? "saving" : "save"];
  updateSplitStatus();
  document.getElementById("rate-status").textContent = observation
    ? t.rateSource + " " + observation : quoteStatus ? t[quoteStatus] : "";
}

const splitRows = document.getElementById("split-rows");
const splitEnabled = () => !isIncome && fields.split.checked;

function amountInCad() {
  if (fields.currency.value === bookCurrency) return parseBookAmount(fields.amount.value);
  if (fields.mode.value !== "rate") return parseBookAmount(fields.cad.value);
  const amount = parseMinor(fields.amount.value, fields.currency.value);
  const rate = fields.rate.value.trim().replace(",", ".");
  if (!amount || !/^\d{1,7}(?:\.\d{1,12})?$/.test(rate) || Number(rate) <= 0 || Number(rate) > 1_000_000) return null;
  const [integer, decimal = ""] = rate.split(".");
  const scale = 10n ** BigInt(decimal.length + currencyDigits(fields.currency.value));
  const cents = (BigInt(amount) * BigInt(integer + decimal) * 10n ** BigInt(bookDigits) + scale / 2n) / scale;
  return cents <= 999_999_999_999n ? Number(cents) : null;
}

function updateSplitStatus() {
  const amount = amountInCad();
  const parts = Array.from(splitRows.querySelectorAll("input"), input => parseBookAmount(input.value) ?? 0);
  document.getElementById("split-remaining").textContent = amount === null ? "" :
    strings[language].splitRemaining + ": " + formatAmount(amount - parts.reduce((a, b) => a + b, 0), bookCurrency, language);
}

function addSplitRow() {
  if (splitRows.children.length >= Math.min(options.categories.length, 20)) return;
  const row = document.createElement("div");
  row.className = "expense-split-row";
  const select = document.createElement("select");
  select.required = true;
  select.setAttribute("aria-label", strings[language].category);
  select.append(new Option(strings[language].pick, ""), ...options.categories.map(c => new Option(c.name, c.id)));
  const amount = document.createElement("input");
  amount.required = true;
  amount.inputMode = "decimal";
  amount.placeholder = "0.00";
  amount.setAttribute("aria-label", strings[language].equivalent);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "secondary";
  remove.dataset.text = "remove";
  remove.textContent = strings[language].remove;
  remove.addEventListener("click", () => {
    if (splitRows.children.length <= 2) return;
    row.remove();
    requestId = crypto.randomUUID();
    updateSplitStatus();
  });
  row.append(select, amount, remove);
  splitRows.append(row);
}

function showSplit() {
  const available = !isIncome && (options?.categories.length ?? 0) > 1;
  document.getElementById("split-toggle").hidden = !available;
  if (!available) fields.split.checked = false;
  const enabled = splitEnabled();
  document.getElementById("single-category").hidden = enabled;
  fields.category.required = !enabled;
  document.getElementById("split-fields").hidden = !enabled;
  if (!enabled) splitRows.replaceChildren();
  else if (!splitRows.children.length) {
    addSplitRow();
    addSplitRow();
  }
  updateSplitStatus();
}

function showConversion() {
  const foreign = fields.currency.value !== bookCurrency;
  const byRate = foreign && fields.mode.value === "rate";
  fields.amount.placeholder = minorInput(0, fields.currency.value || bookCurrency);
  fields.cad.placeholder = bookInput(0);
  document.getElementById("expense-mode").hidden = !foreign;
  document.getElementById("expense-rate").hidden = !byRate;
  equivalent.hidden = !foreign || byRate;
  fields.cad.required = foreign && !byRate;
  fields.rate.required = byRate;
  showSplit();
}

async function requestRate() {
  if (fields.currency.value === bookCurrency || fields.mode.value !== "rate" || !fields.booked_on.value) return;
  const version = ++quoteVersion;
  quoteStatus = "rateLoading";
  observation = null;
  renderText();
  try {
    const query = new URLSearchParams({currency: fields.currency.value, date: fields.booked_on.value});
    const response = await budgetFetch("/api/rate?" + query);
    if (!response.ok) throw new Error("Rate unavailable");
    const quote = await response.json();
    if (version !== quoteVersion) return;
    fields.rate.value = quote.rate;
    updateSplitStatus();
    observation = quote.observed_on;
    requestId = crypto.randomUUID();
    quoteStatus = null;
  } catch {
    if (version !== quoteVersion) return;
    quoteStatus = "rateMissing";
  }
  renderText();
}

function updateCurrency(clear = false) {
  if (clear) {
    quoteVersion++;
    fields.cad.value = "";
    fields.rate.value = "";
    quoteStatus = null;
    observation = null;
  }
  showConversion();
  renderText();
  if (clear) requestRate();
}
function updateAccount() {
  const account = options.accounts.find(item => item.id === fields.account.value);
  const previous = fields.currency.value;
  fields.currency.replaceChildren(...account.currencies.map(code => new Option(code, code)));
  fields.currency.value = account.currencies.includes(previous) ? previous : account.currencies[0];
  updateCurrency(fields.currency.value !== previous);
}

function resetExpense() {
  saved = null;
  notice = null;
  requestId = crypto.randomUUID();
  quoteVersion++;
  quoteStatus = null;
  observation = null;
  form.reset();
  fields.booked_on.value = defaultDate;
  fields.account.value = options.accounts.find(account => account.kind === "wallet")?.id ?? options.accounts[0].id;
  fields.currency.value = bookCurrency;
  updateAccount();
  renderText();
}

async function repeatEntry() {
  const source = correction ?? params.get("repeat");
  if (!source) return;
  try {
    const response = await budgetFetch("/api/journal?" + new URLSearchParams({entry: source}));
    if (!response.ok) throw new Error("Journal request");
    const { groups } = await response.json();
    const group = groups.find(item => item.operations.some(operation => operation.id === source));
    const original = group?.operations.find(operation => operation.id === source);
    if (!original || original.kind !== (isIncome ? "income" : "expense")) throw new Error("Entry kind");
    if (correction) fields.booked_on.value = group.booked_on;
    const account = original.postings[isIncome ? 1 : 0];
    const parts = isIncome ? original.postings.slice(0, 1) : original.postings.slice(1);
    const currency = account.currency ?? bookCurrency;
    const selectable = options.accounts.find(item => item.id === account.account)?.currencies;
    if (!selectable?.includes(currency) || !parts.length ||
        (isIncome ? account.cad_minor <= 0 : account.cad_minor >= 0) ||
        (parts.length > 1 && (parts.length > 20 || new Set(parts.map(part => part.account)).size !== parts.length)) ||
        parts.some(part => !options.categories.some(category => category.id === part.account))) {
      throw new Error("Entry accounts");
    }
    fields.account.value = account.account;
    updateAccount();
    fields.currency.value = currency;
    showConversion();
    fields.amount.value = minorInput(Math.abs(account.currency_minor ?? account.cad_minor), currency);
    if (currency !== bookCurrency) fields.cad.value = bookInput(Math.abs(account.cad_minor));
    if (parts.length === 1) {
      fields.category.value = parts[0].account;
    } else {
      fields.split.checked = true;
      showSplit();
      while (splitRows.children.length < parts.length) addSplitRow();
      parts.forEach((part, index) => {
        const row = splitRows.children[index];
        row.querySelector("select").value = part.account;
        row.querySelector("input").value = bookInput(Math.abs(part.cad_minor));
      });
    }
    fields.memo.value = original.memo;
    updateSplitStatus();
    // A repeated entry becomes a new draft once its values have been copied.
    params.delete("repeat");
    history.replaceState(null, "", "/expense" + (params.size ? "?" + params : ""));
  } catch {
    notice = "repeatMissing";
  }
  renderText();
}

async function loadTemplateExpense(id) {
  const {name, draft} = await templateDraft(id);
  if (editingTemplate) fields.template_name.value = name;
  const account = options.accounts.find(item => item.id === draft.account);
  const parts = draft.splits ?? [{category: draft.category}];
  if (draft.kind !== (isIncome ? "income" : "expense") || !account?.currencies.includes(draft.currency) ||
      !parts.every(part => options.categories.some(category => category.id === part.category))) {
    throw new Error("Template options changed");
  }
  fields.account.value = draft.account;
  updateAccount();
  quoteVersion++;
  quoteStatus = null;
  observation = null;
  fields.currency.value = draft.currency;
  fields.mode.value = draft.rate ? "rate" : "cad";
  fields.rate.value = draft.rate ?? "";
  fields.amount.value = minorInput(draft.amount_minor, draft.currency);
  if (draft.cad_minor) fields.cad.value = minorInput(draft.cad_minor, bookCurrency);
  fields.split.checked = Boolean(draft.splits);
  showConversion();
  if (draft.splits) {
    while (splitRows.children.length < parts.length) addSplitRow();
    parts.forEach((part, index) => {
      const row = splitRows.children[index];
      row.querySelector("select").value = part.category;
      row.querySelector("input").value = minorInput(part.cad_minor, bookCurrency);
    });
  } else fields.category.value = draft.category;
  fields.memo.value = draft.memo;
  updateSplitStatus();
}

async function loadOptions() {
  notice = "loading";
  renderText();
  try {
    const response = await budgetFetch("/api/expense/options");
    if (!response.ok) throw new Error("Options request");
    const data = await response.json();
    setCurrencyPrecision(data.precision);
    if (isIncome) {
      data.accounts = data.accounts.filter(account => account.kind === "wallet");
      data.categories = data.income_categories;
    }
    if (!data.accounts.length || !data.categories.length) throw new Error("No accounts");
    options = data;
    fields.account.replaceChildren(...options.accounts.map(account => new Option(account.name, account.id)));
    fields.category.replaceChildren(new Option(strings[language].pick, ""),
      ...options.categories.map(category => new Option(category.name, category.id)));
    resetExpense();
    await repeatEntry();
    if (templateId) {
      try {
        await loadTemplateExpense(templateId);
      } catch {
        notice = "repeatMissing";
      }
    }
  } catch {
    notice = "failed";
  }
  loadingTemplate = false;
  renderText();
}

form.addEventListener("input", event => {
  if (event.target === fields.rate) {
    quoteVersion++;
    quoteStatus = null;
    observation = null;
    renderText();
  }
  requestId = crypto.randomUUID();
  updateSplitStatus();
  if (notice) {
    notice = null;
    renderText();
  }
});
fields.split.addEventListener("change", showSplit);
document.getElementById("add-split").addEventListener("click", addSplitRow);
fields.account.addEventListener("change", updateAccount);
fields.currency.addEventListener("change", () => updateCurrency(true));
fields.mode.addEventListener("change", () => {
  quoteVersion++;
  quoteStatus = null;
  showConversion();
  renderText();
  if (!fields.rate.value) requestRate();
});
fields.booked_on.addEventListener("change", () => {
  quoteVersion++;
  fields.rate.value = "";
  quoteStatus = null;
  observation = null;
  renderText();
  requestRate();
});
document.getElementById("auto-rate").addEventListener("click", requestRate);
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (saving || saved || loadingTemplate) return;
  const amount = parseMinor(fields.amount.value, fields.currency.value);
  const byRate = fields.currency.value !== bookCurrency && fields.mode.value === "rate";
  const rate = fields.rate.value.trim().replace(",", ".");
  const cad = amountInCad();
  if (!amount || (!byRate && !cad)) {
    notice = "invalid";
    renderText();
    (amount ? fields.cad : fields.amount).focus();
    return;
  }
  if (byRate && !cad) {
    notice = "rateInvalid";
    renderText();
    fields.rate.focus();
    return;
  }
  const splits = splitEnabled() ? Array.from(splitRows.children, row => ({
    category: row.querySelector("select").value, cad_minor: parseBookAmount(row.querySelector("input").value)
  })) : null;
  if (splits && (splits.some(row => !row.category || !row.cad_minor) ||
      new Set(splits.map(row => row.category)).size !== splits.length ||
      splits.reduce((sum, row) => sum + row.cad_minor, 0) !== cad)) {
    notice = "splitError";
    renderText();
    return;
  }
  const payload = {
    request_id: requestId, kind: isIncome ? "income" : "expense", amount_minor: amount, currency: fields.currency.value,
    ...(byRate ? {rate} : {cad_minor: cad}),
    booked_on: fields.booked_on.value, account: fields.account.value, category: fields.category.value,
    ...(splits ? {splits} : {}), ...(correction ? {corrects: correction} : {}),
    memo: fields.memo.value
  };
  quoteVersion++;
  quoteStatus = null;
  saving = true;
  notice = null;
  renderText();
  try {
    if (creatingTemplate) {
      await saveTemplateDraft(fields.template_name.value, payload, params.get("panel") === "1", editingTemplate);
      return;
    }
    const response = await budgetFetch("/api/expense", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
    });
    if (response.ok) {
      saved = (await response.json()).entry;
      notice = "saved";
      if (params.get("panel") === "1") window.parent.postMessage("budget:operation-saved", location.origin);
    } else {
      notice = response.status === 409 ? "conflict" : "rejected";
    }
  } catch {
    notice = "failed";
  }
  saving = false;
  renderText();
});

loadOptions();
