const locale = {
  en: {
    purgeTitle: "Delete transaction from database", purgeBack: "Back to Data",
    purgeInfo: "Press and hold a row to select several items.",
    purgeBackup: "Download backup before the last deletion", purgeDone: "Entries deleted from the ledger",
    purgeEntry: "Delete transaction from database", purgeBatch: "Delete whole batch from database",
    purgeCancel: "Cancel", purgeSelected: "Delete selected",
    purgeConfirm: "Delete permanently", purgeLinked: "Linked entry", purgeCount: "Entries to delete",
    purgeWarning: "Deletion can change balances and reports. Clear the checkbox for any entry you want to keep.",
    purgeDependencies: "Some selected entries require the highlighted records. Select those records or clear the entries that depend on them.",
    purgeBlocked: "This entry cannot be deleted directly.",
    purgeChanged: "The list changed. Review the deletion again.",
    language: "Language", moneyTab: "Money", reportsTab: "Reports", settingsTab: "Accounts", newExpense: "+ Expense", budgetTab: "Budget", journalTab: "Journal", search: "Search account, type or note", account: "Account", kind: "Type", any: "All", month: "Month", from: "From", to: "To", filter: "Filter", filters: "Filters", reset: "Clear", next: "Load 25 more",
    loading: "Loading journal…", empty: "No journal entries yet.", failed: "Could not load the journal.",
    missing: "This journal item was not found.", retry: "Try again", batch: "Monthly budget batch",
    correct: "Correct entry", corrected: "Entry corrected", reversal: "Reversal for correction", replacement: "Open corrected entry",
    remove: "Delete transaction", removeBatch: "Delete budget batch", deleted: "Deleted", removal: "Deletion reversal",
    confirmRemove: "Delete this transaction and reverse its effect on balances?", confirmBatch: "Delete the entire budget batch?",
    removeFailed: "Could not delete. Reload the Journal and try again.",
    repeat: "Repeat entry", refund: "Record full refund", refundDate: "Refund date", refundSave: "Confirm refund", refunded: "Refund recorded", refundError: "Could not record refund. Check the date.", debit: "Debit", credit: "Credit", units: "Currency balance movement",
    kinds: {"income": "Income", "grossing": "Collect income on Gross", "budget": "Allocate to category",
      "expense": "Expense", "refund": "Refund", "transfer": "Transfer", "exchange": "Currency exchange", "realized fx": "Realized exchange gain / loss", "reserve": "Allocate to reserve", "give debt": "Lend money",
      "collect debt": "Collect debt", "take on debt": "Borrow money", "return debt": "Repay debt",
      "convert to cad": `Convert to ${bookCurrency}`, "opening": "Opening balances", "return to gross": "Return to Gross", "reconcile": "Balance adjustment"}
  },
  ru: {
    purgeTitle: "Удалить транзакцию из базы", purgeBack: "Назад в «Данные»",
    purgeInfo: "Удерживайте строку, чтобы отметить несколько операций.",
    purgeBackup: "Скачать копию перед последним удалением", purgeDone: "Удалено записей из базы",
    purgeEntry: "Удалить транзакцию из базы", purgeBatch: "Удалить весь пакет из базы",
    purgeCancel: "Отмена", purgeSelected: "Удалить выбранное",
    purgeConfirm: "Удалить из базы", purgeLinked: "Связанная запись", purgeCount: "Записей к удалению",
    purgeWarning: "Удаление может изменить остатки и отчёты. Снимите галочки у записей, которые нужно оставить.",
    purgeDependencies: "Некоторые записи нужно удалять вместе. Отметьте подсвеченные записи или снимите галочки с записей, которые от них зависят.",
    purgeBlocked: "Эту запись нельзя удалить отдельно.",
    purgeChanged: "Список записей изменился. Проверьте удаление ещё раз.",
    language: "Язык", moneyTab: "Деньги", reportsTab: "Отчёты", settingsTab: "Счета", newExpense: "+ Расход", budgetTab: "Бюджет", journalTab: "Журнал", search: "Поиск по счёту, типу или комментарию", account: "Счёт", kind: "Тип", any: "Все", month: "Месяц", from: "С", to: "По", filter: "Применить", filters: "Фильтры", reset: "Очистить", next: "Загрузить ещё 25",
    loading: "Загружаем журнал…", empty: "В журнале пока нет операций.", failed: "Не удалось загрузить журнал.",
    missing: "Запись журнала не найдена.", retry: "Повторить", batch: "Пакет месячного бюджета",
    correct: "Исправить операцию", corrected: "Операция исправлена", reversal: "Сторно для исправления", replacement: "Открыть исправленную операцию",
    remove: "Удалить операцию", removeBatch: "Удалить пакет бюджета", deleted: "Удалено", removal: "Сторно при удалении",
    confirmRemove: "Удалить операцию и отменить её влияние на остатки?", confirmBatch: "Удалить весь пакет бюджета?",
    removeFailed: "Не удалось удалить запись. Обновите журнал и попробуйте снова.",
    repeat: "Повторить операцию", refund: "Записать полный возврат", refundDate: "Дата возврата", refundSave: "Подтвердить возврат", refunded: "Возврат проведён", refundError: "Не удалось записать возврат. Проверьте дату.", debit: "Дебет", credit: "Кредит", units: "Движение в валюте",
    kinds: {"income": "Доход", "grossing": "Сбор доходов на Gross", "budget": "Распределение по статье",
      "expense": "Расход", "refund": "Возврат", "transfer": "Перевод", "exchange": "Обмен валюты", "realized fx": "Курсовая прибыль / убыток", "reserve": "Пополнение резерва", "give debt": "Выдача займа",
      "collect debt": "Возврат выданного займа", "take on debt": "Получение займа", "return debt": "Погашение долга",
      "convert to cad": `Обмен на ${bookCurrency}`, "opening": "Начальные остатки", "return to gross": "Возврат на Gross", "reconcile": "Корректировка остатка"}
  }
};

const list = document.getElementById("journal-list");
const status = document.getElementById("journal-status");
const params = new URLSearchParams(location.search);
const purgeMode = params.get("mode") === "purge";
const purgeBackup = document.getElementById("purge-backup");
const purgeStatus = document.getElementById("purge-status");
const selectionToolbar = document.getElementById("purge-selection");
const cancelSelection = document.getElementById("purge-cancel-selection");
const deleteSelected = document.getElementById("purge-selected");
const purgeDialog = document.getElementById("purge-confirm");
const selected = new Map();
let selecting = false;
let purgePending = false;
if (purgeMode) {
  document.querySelector(".journal h1").dataset.text = "purgeTitle";
  document.getElementById("purge-back").hidden = false;
  document.getElementById("purge-info").hidden = false;
  document.getElementById("journal-mode").disabled = false;
  document.getElementById("journal-reset").href = "/journal?mode=purge";
  cancelSelection.addEventListener("click", () => {
    selecting = false;
    selected.clear();
    renderPurgeSelection();
  });
  deleteSelected.addEventListener("click", () => requestPurge(Array.from(selected.values())));
}
const focusBatch = params.get("batch");
const firstPage = Number(params.get("page")) || 1;
const moreButton = document.getElementById("journal-more");
const sentinel = document.getElementById("journal-sentinel");
let nextPage = firstPage;
let activeRequest;
let failedPage = false;
const seen = new Set();
const groupKey = group => group.batch_id ? "batch:" + group.batch_id : "entry:" + group.operations[0].id;
document.querySelector('[name="q"]').value = params.get("q") ?? "";
for (const field of ["month", "from", "to"]) {
  document.querySelector('[name="' + field + '"]').value = params.get(field) ?? "";
}
let more = false;
let filterAccounts = [];
let accountsLoaded = false;
const focusEntry = params.get("entry");
const isFocused = group => Boolean(
  (focusBatch && group.batch_id === focusBatch) ||
  (focusEntry && group.operations.some(operation => operation.id === focusEntry))
);
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let groups = [];
let notice = "loading";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function addRefund(details, operation, bookedOn) {
  const t = locale[language];
  if (operation.refunded) {
    details.append(element("p", t.refunded, "meta"));
    return;
  }
  const action = element("details", "", "journal-operation");
  const form = element("form", "", "expense-actions");
  const label = element("label", t.refundDate);
  const input = element("input");
  input.type = "date";
  input.required = true;
  input.min = bookedOn;
  const now = new Date();
  const localDate = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0")].join("-");
  input.value = localDate > bookedOn ? localDate : bookedOn;
  label.append(input);
  const submit = element("button", t.refundSave);
  const message = element("span");
  message.setAttribute("role", "status");
  form.append(label, submit, message);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    submit.disabled = true;
    try {
      const response = await budgetFetch("/api/refund", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({entry: operation.id, booked_on: input.value})
      });
      if (!response.ok) throw new Error("Refund request");
      const data = await response.json();
      location.assign("/journal?entry=" + encodeURIComponent(data.entry));
    } catch {
      message.textContent = locale[language].refundError;
      submit.disabled = false;
    }
  });
  action.append(element("summary", t.refund), form);
  details.append(action);
}

function addDeletion(container, target, t) {
  const action = element("button", target.batch ? t.removeBatch : t.remove, "secondary");
  action.type = "button";
  const message = element("p", "", "meta");
  message.setAttribute("role", "status");
  action.addEventListener("click", async () => {
    if (!window.confirm(target.batch ? t.confirmBatch : t.confirmRemove)) return;
    action.disabled = true;
    try {
      const response = await budgetFetch("/api/journal/delete", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(target)
      });
      if (!response.ok) throw new Error("Delete request");
      await loadJournal();
    } catch {
      message.textContent = t.removeFailed;
      action.disabled = false;
    }
  });
  container.append(action, message);
}

function renderPurgeSelection() {
  const t = locale[language];
  selectionToolbar.hidden = !selecting;
  cancelSelection.disabled = purgePending;
  deleteSelected.disabled = purgePending || !selected.size;
  deleteSelected.textContent = t.purgeSelected + " (" + selected.size + ")";
  list.querySelectorAll(".purge-checkbox").forEach(box => {
    box.hidden = !selecting;
    box.checked = selected.has(box.closest(".journal-group").dataset.key);
  });
}

function installSelection(summary, key, target, heading) {
  const checkbox = element("input", "", "purge-checkbox");
  checkbox.type = "checkbox";
  checkbox.hidden = !selecting;
  checkbox.checked = selected.has(key);
  checkbox.setAttribute("aria-label", heading);
  const setSelected = checked => {
    if (checked) selected.set(key, target);
    else selected.delete(key);
    renderPurgeSelection();
  };
  checkbox.addEventListener("click", event => event.stopPropagation());
  checkbox.addEventListener("change", () => setSelected(checkbox.checked));
  summary.prepend(checkbox);
  summary.classList.add("purge-selectable");
  let timer;
  let suppressClick = false;
  let origin;
  const cancelPress = () => {
    clearTimeout(timer);
    origin = null;
  };
  summary.addEventListener("pointerdown", event => {
    if (event.target === checkbox || event.button !== 0 || purgePending) return;
    origin = [event.clientX, event.clientY];
    suppressClick = false;
    timer = setTimeout(() => {
      suppressClick = true;
      selecting = true;
      setSelected(true);
    }, 500);
  });
  summary.addEventListener("pointermove", event => {
    if (origin && Math.hypot(event.clientX - origin[0], event.clientY - origin[1]) > 10) cancelPress();
  });
  for (const event of ["pointerup", "pointercancel", "pointerleave"]) {
    summary.addEventListener(event, cancelPress);
  }
  summary.addEventListener("contextmenu", event => event.preventDefault());
  summary.addEventListener("click", event => {
    if (suppressClick || selecting) {
      event.preventDefault();
      if (!suppressClick && !purgePending) setSelected(!selected.has(key));
      suppressClick = false;
    }
  });
}

async function requestPurge(targets) {
  if (purgePending || !targets.length) return;
  const t = locale[language];
  purgePending = true;
  purgeStatus.hidden = true;
  renderPurgeSelection();
  try {
    const headers = {"Content-Type": "application/json"};
    const preview = await budgetFetch("/api/journal/purge/preview", {
      method: "POST", headers, body: JSON.stringify({targets})
    });
    if (!preview.ok) throw new Error("Deletion preview");
    const {entries, token} = await preview.json();
    const chosen = new Set(entries.map(entry => entry.id));
    const confirmCount = document.getElementById("purge-confirm-count");
    const dependencyNotice = document.getElementById("purge-confirm-dependencies");
    const confirmAction = document.getElementById("purge-confirm-action");
    const rows = new Map();
    function updateConfirmation() {
      const missing = new Set();
      for (const entry of entries) {
        if (!chosen.has(entry.id)) continue;
        for (const key of entry.requires) if (!chosen.has(key)) missing.add(key);
      }
      for (const [id, row] of rows) {
        row.checkbox.checked = chosen.has(id);
        row.item.dataset.required = String(missing.has(id));
      }
      confirmCount.textContent = t.purgeCount + " · " + chosen.size;
      dependencyNotice.hidden = !missing.size;
      confirmAction.disabled = !chosen.size || Boolean(missing.size);
    }
    document.getElementById("purge-confirm-list").replaceChildren(...entries.map(entry => {
      const kind = entry.id.startsWith("correction:") ? t.reversal : (t.kinds[entry.kind] ?? entry.kind);
      const title = [entry.booked_on, kind, formatAmount(entry.cad_minor, bookCurrency, language), entry.memo].filter(Boolean).join(" · ");
      const item = element("li");
      const label = element("label");
      const checkbox = element("input");
      checkbox.type = "checkbox";
      checkbox.addEventListener("change", () => {
        const ids = entry.batch ? entries.filter(row => row.batch === entry.batch).map(row => row.id) : [entry.id];
        for (const id of ids) {
          if (checkbox.checked) chosen.add(id);
          else chosen.delete(id);
        }
        updateConfirmation();
      });
      label.append(checkbox, element("span", title + (entry.linked ? " · " + t.purgeLinked : "")));
      item.append(label);
      rows.set(entry.id, {item, checkbox});
      return item;
    }));
    updateConfirmation();
    const confirmed = await new Promise(resolve => {
      purgeDialog.returnValue = "cancel";
      purgeDialog.addEventListener("close", () => resolve(purgeDialog.returnValue === "confirm"), {once: true});
      purgeDialog.showModal();
    });
    if (!confirmed || confirmAction.disabled) return;
    const response = await budgetFetch("/api/journal/purge", {
      method: "POST", headers: {...headers, "X-Budget-Purge": "confirm"},
      body: JSON.stringify({targets, token, entries: Array.from(chosen)})
    });
    if (!response.ok) {
      purgeStatus.textContent = response.status === 409 ? t.purgeChanged : t.removeFailed;
    } else {
      const {deleted} = await response.json();
      selected.clear();
      selecting = false;
      purgeStatus.textContent = t.purgeDone + " · " + deleted;
      await loadJournal();
    }
    purgeStatus.hidden = false;
  } catch {
    purgeStatus.textContent = t.removeFailed;
    purgeStatus.hidden = false;
  } finally {
    purgePending = false;
    renderPurgeSelection();
  }
}

function addPurge(container, target, allowed) {
  const t = locale[language];
  if (!allowed) {
    container.append(element("p", t.purgeBlocked, "meta"));
    return;
  }
  const action = element("button", target.batch ? t.purgeBatch : t.purgeEntry, "secondary");
  action.type = "button";
  action.addEventListener("click", () => requestPurge([target]));
  container.append(action);
}

function addOperation(details, operation, bookedOn, inBatch = false) {
  const dictionary = locale[language];
  const items = element("ul", "", "postings");
  if (operation.memo) details.append(element("p", operation.memo));
  for (const posting of operation.postings) {
    const item = element("li");
    const account = element("span", posting.name, "posting-account");
    const value = element("span", "", "posting-value");
    if (posting.cad_minor) {
      const side = posting.cad_minor > 0 ? dictionary.debit : dictionary.credit;
      value.append(element("span", side + " " + formatAmount(Math.abs(posting.cad_minor), bookCurrency, language)));
    }
    if (posting.currency !== null) {
      const units = (posting.currency_minor > 0 ? "+" : "") +
        formatAmount(posting.currency_minor, posting.currency, language);
      value.append(element("span", dictionary.units + " " + units, "posting-label"));
    }
    item.append(account, value);
    items.append(item);
  }
  details.append(items);
  if (purgeMode) {
    if (!inBatch) addPurge(details, {entry: operation.id}, operation.purgeable);
    return;
  }
  if (operation.replacement) {
    const link = element("a", dictionary.replacement, "message-link");
    link.href = "/journal?" + new URLSearchParams({entry: operation.replacement});
    details.append(link);
    return;
  }
  if (operation.reversal || operation.deleted) return;
  if (operation.corrected) details.append(element("p", dictionary.corrected, "meta"));
  const actions = element("div", "", "journal-actions");
  if (!inBatch && operation.deletable) addDeletion(actions, {entry: operation.id}, dictionary);
  if (["expense", "income"].includes(operation.kind) && operation.postings.length >= 2) {
    const payment = operation.kind === "expense" ? operation.postings[0] : operation.postings[1];
    if ((operation.kind === "expense" ? payment.cad_minor < 0 : payment.cad_minor > 0)) {
      const repeat = element("a", dictionary.repeat, "secondary");
      repeat.href = "/expense?" + new URLSearchParams({kind: operation.kind, repeat: operation.id});
      repeat.dataset.operationDialog = "repeat";
      repeat.setAttribute("aria-haspopup", "dialog");
      actions.append(repeat);
      if (!operation.corrected && !operation.refunded) {
        const correct = element("a", dictionary.correct, "secondary");
        correct.href = "/expense?" + new URLSearchParams({kind: operation.kind, correct: operation.id});
        correct.dataset.operationDialog = "correct";
        correct.setAttribute("aria-haspopup", "dialog");
        actions.append(correct);
      }
    }
  }
  if (["transfer", "exchange", "give debt", "collect debt", "take on debt", "return debt"].includes(operation.kind)
      && operation.postings.length === 2 && operation.postings[0].cad_minor < 0) {
    const repeat = element("a", dictionary.repeat, "secondary");
    repeat.href = "/movement?" + new URLSearchParams({kind: operation.kind, repeat: operation.id});
    repeat.dataset.operationDialog = "repeat";
    repeat.setAttribute("aria-haspopup", "dialog");
    actions.append(repeat);
    if (!operation.corrected) {
      const correct = element("a", dictionary.correct, "secondary");
      correct.href = "/movement?" + new URLSearchParams({kind: operation.kind, correct: operation.id});
      correct.dataset.operationDialog = "correct";
      correct.setAttribute("aria-haspopup", "dialog");
      actions.append(correct);
    }
  }
  if (actions.childElementCount) details.append(actions);
  if (operation.kind === "expense" && !operation.corrected && operation.postings[0]?.cad_minor < 0) {
    addRefund(details, operation, bookedOn);
  }
}

function operationTitle(operation) {
  const dictionary = locale[language];
  const kind = dictionary.kinds[operation.kind] ?? operation.kind;
  const title = operation.reversal ? (operation.replacement ? dictionary.reversal : dictionary.removal)
    : operation.deleted ? kind + " · " + dictionary.deleted : kind;
  const value = operation.postings.reduce((sum, posting) => sum + Math.max(0, posting.cad_minor), 0);
  return value ? title + " · " + formatAmount(value, bookCurrency, language) : title;
}

function renderFilters(t) {
  const account = document.querySelector('[name="account"]');
  const kind = document.querySelector('[name="kind"]');
  const accountValue = account.options.length ? account.value : params.get("account") ?? "";
  const kindValue = kind.options.length ? kind.value : params.get("kind") ?? "";
  kind.replaceChildren(new Option(t.any, ""), ...Object.entries(t.kinds).map(([key, value]) => new Option(value, key)));
  kind.value = kindValue;
  if (accountsLoaded) {
    const selected = filterAccounts.some(item => item.id === accountValue) ? accountValue : "";
    account.replaceChildren(new Option(t.any, ""), ...filterAccounts.map(item => new Option(item.name, item.id)));
    account.value = selected;
  }
  account.disabled = !accountsLoaded;

  const applied = ["q", "month", "account", "kind", "from", "to"]
    .map(field => [field, params.get(field)?.trim()])
    .filter(([, value]) => value);
  const heading = document.querySelector(".journal-filter-panel > summary");
  heading.textContent = t.filters + (applied.length ? " (" + applied.length + ")" : "");
  if (applied.length === 1) {
    const [field, value] = applied[0];
    let label = value;
    if (field === "account") label = filterAccounts.find(item => item.id === value)?.name ?? value;
    if (field === "kind") label = t.kinds[value] ?? value;
    if (["month", "from", "to"].includes(field)) {
      const date = new Date(value + (field === "month" ? "-01" : "") + "T00:00:00Z");
      if (Number.isFinite(date.getTime())) {
        const format = field === "month" ? {month: "long", year: "numeric"} : {dateStyle: "short"};
        label = new Intl.DateTimeFormat(language, {...format, timeZone: "UTC"}).format(date);
      }
      if (field !== "month") label = t[field] + " " + label;
    }
    heading.append(element("span", " · " + label, "journal-filter-value"));
  }
}

function renderJournal() {
  const dictionary = locale[language];
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(node => node.textContent = dictionary[node.dataset.text]);
  renderFilters(dictionary);
  renderStatus();
  const open = new Map(Array.from(list.querySelectorAll("details[data-key]"), item => [item.dataset.key, item.open]));
  list.replaceChildren();
  appendGroups(groups, open);
}

function renderStatus() {
  const dictionary = locale[language];
  status.textContent = notice ? dictionary[notice] : "";
  moreButton.hidden = !more && !failedPage;
  moreButton.disabled = Boolean(activeRequest);
  moreButton.textContent = failedPage ? dictionary.retry : dictionary.next;
}

function appendGroups(items, open = new Map()) {
  const dictionary = locale[language];
  const fragment = document.createDocumentFragment();
  for (const group of items) {
    const key = groupKey(group);
    const card = element("details", "", "card journal-group");
    card.dataset.key = key;
    const focused = isFocused(group);
    card.dataset.focused = String(focused);
    card.open = open.get(card.dataset.key) ?? focused;
    const summary = element("summary");
    const deleted = group.batch_id && group.operations.every(operation => operation.deleted);
    const heading = group.batch_id ? dictionary.batch + (deleted ? " · " + dictionary.deleted : "") : operationTitle(group.operations[0]);
    summary.append(element("span", heading, "journal-summary"));
    const date = new Date(group.booked_on + "T00:00:00Z");
    summary.append(element("time", new Intl.DateTimeFormat(language, {
      dateStyle: "medium", timeZone: "UTC"
    }).format(date), "journal-date"));
    summary.lastElementChild.dateTime = group.booked_on;
    if (purgeMode && group.operations.every(operation => operation.purgeable)) {
      const target = group.batch_id ? {batch: group.batch_id} : {entry: group.operations[0].id};
      installSelection(summary, key, target, heading);
    }
    card.append(summary);

    if (group.batch_id) {
      group.operations.forEach(operation => {
        const details = element("details", "", "journal-operation");
        details.dataset.key = "operation:" + operation.id;
        details.open = open.get(details.dataset.key) ?? false;
        details.append(element("summary", operationTitle(operation)));
        addOperation(details, operation, group.booked_on, true);
        card.append(details);
      });
      if (purgeMode) addPurge(card, {batch: group.batch_id}, group.operations.every(operation => operation.purgeable));
      else if (group.operations.every(operation => operation.deletable)) addDeletion(card, {batch: group.batch_id}, dictionary);
    } else {
      addOperation(card, group.operations[0], group.booked_on);
    }
    fragment.append(card);
  }
  list.append(fragment);
}

async function fetchPage() {
  if (activeRequest || !more && !failedPage && nextPage !== firstPage) return;
  const request = new AbortController();
  activeRequest = request;
  failedPage = false;
  notice = "loading";
  renderStatus();
  try {
    const query = new URLSearchParams(params);
    query.set("page", nextPage);
    const response = await budgetFetch("/api/journal?" + query, {signal: request.signal});
    if (!response.ok) throw new Error("Journal request");
    const data = await response.json();
    if (activeRequest !== request) return;
    if (purgeMode) purgeBackup.hidden = !data.pre_delete_backup;
    setCurrencyPrecision(data.precision);
    const incoming = data.groups.filter(group => {
      const key = groupKey(group);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    groups.push(...incoming);
    appendGroups(incoming);
    more = data.more;
    notice = nextPage === firstPage && (focusBatch || focusEntry) && !groups.some(isFocused) ? "missing" :
      groups.length ? null : "empty";
    nextPage += 1;
  } catch {
    if (activeRequest !== request) return;
    failedPage = true;
    notice = "failed";
  } finally {
    if (activeRequest === request) {
      activeRequest = undefined;
      renderStatus();
    }
  }
}

function loadJournal() {
  activeRequest?.abort();
  activeRequest = undefined;
  nextPage = firstPage;
  groups = [];
  more = failedPage = false;
  seen.clear();
  list.replaceChildren();
  return fetchPage();
}

moreButton.addEventListener("click", fetchPage);
if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(([entry]) => {
    if (entry.isIntersecting && more && !failedPage) fetchPage();
  }, {rootMargin: "0px 0px 120px"});
  observer.observe(sentinel);
}

renderJournal();
loadJournal();

fetch("/api/accounts").then(response => {
  if (!response.ok) throw new Error("Account filters unavailable");
  return response.json();
}).then(data => {
  filterAccounts = data.accounts;
  accountsLoaded = true;
  renderFilters(locale[language]);
}).catch(() => {});
window.addEventListener("budget:changed", loadJournal);
