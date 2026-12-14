const words = {
  en: {
    dataExports: "Exports and backups", dataManagement: "Restore and reset", dataDeletion: "Transaction deletion",
    purgeDescription: "Permanently remove selected transactions. Review linked entries before confirming.",
    csvDescription: "Table of journal postings for Excel or analysis.",
    archiveDescription: "Complete JSON archive for moving or restoring Budget.",
    backupDescription: "Complete SQLite database ready to restore.",
    previousBackupDescription: "The ledger as it was just before the last restore.",
    preResetDescription: "The ledger as it was just before the last reset.",
    restoreDescription: "Replace the current budget with a JSON or SQLite file.",
    resetDescription: "Start a new budget and choose its book currency.",
    bookCurrencyLabel: "Book currency", changeBookCurrency: "Change book currency",
    bookCurrencyLocked: "Book currency can be changed only while the journal is empty.",
    bookCurrencyHelp: "This currency is used for totals, reports, and budget targets. Existing targets keep their nominal amounts, rounded to the new precision.",
    resetBudget: "Reset entire budget", resetConfirm: "Delete all accounts, transactions, templates, targets and currencies? You will choose the new book currency next.",
    resetWarning: "This removes all existing budget data and starts a new ledger with the chosen currency.",
    confirmReset: "I confirm the full reset", resetDone: "New budget ready. Add your accounts in Menu → Accounts.",
    preResetBackup: "Download backup before reset",
    filters: "Filters",
    filterName: "Search by name", allTypes: "All types", noMatchingAccounts: "No matching accounts.",
    purge: "Delete transaction from database",
    previousBackup: "Download pre-restore backup", restoreFile: "Budget archive or SQLite backup",
    restoreAction: "Restore backup", restoreConfirm: "Replace the current ledger with this backup? The server will save a copy of the current ledger first.",
    restoreDone: "Backup restored. Reopen other Budget tabs to refresh their data.",
    restoreInvalid: "The file could not be restored. Check that it is a Budget backup under 64 MiB.",
    language: "Language", moneyTab: "Money", reportsTab: "Reports", budgetTab: "Budget", journalTab: "Journal", expenseTab: "+ Expense",
    menuTitle: "Menu", settingsTab: "Accounts", archive: "Export Budget archive", data: "Data", csv: "Download journal CSV", backup: "Download SQLite backup",
    name: "Account name", type: "Account type",
    wallet: "Wallet or bank account", payable: "Credit card or payable", receivable: "Receivable",
    income: "Income category", budget: "Expense category", reserve: "Reserve", gross: "Gross", fx: "Exchange gain / loss", equity: "Balance adjustments",
    hide: "Hide from new entries", currencies: "Currencies for new entries", edit: "Edit", cancel: "Cancel",
    update: "Save changes", hidden: "Hidden", norm: `Monthly target (${bookCurrency})`, add: "Add account", saved: "Account saved.",
    duplicate: "That account name already exists.", invalid: "Check the name and monthly target.",
    templates: "Templates", norms: "Budget targets", backToMenu: "Back to Menu",
    deleteAccount: "Delete", confirmDeleteAccount: "Delete account", accountDeleted: "Account deleted.",
    accountDeleteBlocked: "This account is used by a transaction, template, or reconciliation.",
    normHelp: `Monthly targets in ${bookCurrency} for expense categories and reserves. Suggestions average the last six completed months, including months without spending.`,
    suggestNorm: "Suggest target", normSaved: "Target saved.",
    currencyDirectory: "Currencies", currencyCode: "Three-letter code", currencyDigits: "Decimal places", currencyAdd: "Add currency",
    currencySaved: "Currency added. Enable it on the accounts that use it.", currencyInvalid: "Check the new code and number of decimal places.",
    currencyRemove: "Delete", currencyRemoved: "Currency deleted.", currencyRemoveFailed: "Could not delete. The currency may now be in use.",
    currencyConfirm: "Delete currency",
    failed: "Could not connect to the server."
  },
  ru: {
    dataExports: "Выгрузки и копии", dataManagement: "Восстановление и сброс", dataDeletion: "Удаление транзакций",
    purgeDescription: "Удаление выбранных транзакций из базы с проверкой связанных проводок перед подтверждением.",
    csvDescription: "Таблица проводок для Excel или анализа.",
    archiveDescription: "Полный архив JSON для переноса или восстановления Budget.",
    backupDescription: "Полная копия базы SQLite для восстановления.",
    previousBackupDescription: "Бюджет до последнего восстановления.",
    preResetDescription: "Бюджет до последнего сброса.",
    restoreDescription: "Заменяет текущий бюджет содержимым файла JSON или SQLite.",
    resetDescription: "Очищает бюджет и позволяет выбрать валюту учёта заново.",
    bookCurrencyLabel: "Валюта учёта", changeBookCurrency: "Изменить валюту учёта",
    bookCurrencyLocked: "Валюту учёта можно изменить только при пустом журнале.",
    bookCurrencyHelp: "В этой валюте хранятся итоги, отчёты и нормы. Числовые значения норм сохраняются с округлением до точности новой валюты.",
    resetBudget: "Полностью сбросить бюджет", resetConfirm: "Удалить все счета, операции, шаблоны, нормы и валюты? Далее нужно будет выбрать валюту нового бюджета.",
    resetWarning: "Все прежние данные бюджета будут удалены. Новый бюджет начнётся с выбранной валюты.",
    confirmReset: "Подтверждаю полный сброс", resetDone: "Новый бюджет готов. Добавьте счета в разделе «Меню → Счета».",
    preResetBackup: "Скачать копию до сброса",
    filters: "Фильтры",
    filterName: "Поиск по названию", allTypes: "Все типы", noMatchingAccounts: "Подходящих счетов нет.",
    purge: "Удалить транзакцию из базы",
    previousBackup: "Скачать копию до восстановления", restoreFile: "Архив Budget или резервная копия SQLite",
    restoreAction: "Восстановить из копии", restoreConfirm: "Заменить текущую базу содержимым этого файла? Сервер сначала сохранит копию текущей базы.",
    restoreDone: "База восстановлена. Обнови остальные вкладки Budget.",
    restoreInvalid: "Не удалось восстановить базу. Проверь, что это резервная копия Budget размером до 64 МиБ.",
    language: "Язык", moneyTab: "Деньги", reportsTab: "Отчёты", budgetTab: "Бюджет", journalTab: "Журнал", expenseTab: "+ Расход",
    menuTitle: "Меню", settingsTab: "Счета", archive: "Экспорт архива Budget", data: "Данные", csv: "Выгрузить журнал в CSV", backup: "Скачать копию SQLite",
    name: "Название счёта", type: "Тип счёта",
    wallet: "Кошелёк или банковский счёт", payable: "Кредитка или кредиторский счёт", receivable: "Дебиторский счёт",
    income: "Статья доходов", budget: "Статья расходов", reserve: "Резерв", gross: "Gross", fx: "Курсовые разницы", equity: "Корректировки остатков",
    hide: "Скрыть при вводе", currencies: "Валюты для новых операций", edit: "Изменить", cancel: "Отмена",
    update: "Сохранить изменения", hidden: "Скрыт", norm: `Месячная норма (${bookCurrency})`, add: "Добавить счёт",
    saved: "Счёт сохранён.", duplicate: "Счёт с таким названием уже есть.",
    templates: "Шаблоны", norms: "Нормы", backToMenu: "Назад в меню",
    deleteAccount: "Удалить", confirmDeleteAccount: "Удалить счёт", accountDeleted: "Счёт удалён.",
    accountDeleteBlocked: "Счёт используется в операции, шаблоне или сверке.",
    normHelp: `Месячные нормы в ${bookCurrency} для статей расходов и резервов. Рекомендация учитывает средний расход за шесть полных месяцев, включая месяцы без расходов.`,
    suggestNorm: "Предложить норму", normSaved: "Норма сохранена.",
    currencyDirectory: "Валюты", currencyCode: "Трёхбуквенный код", currencyDigits: "Знаков после запятой", currencyAdd: "Добавить валюту",
    currencySaved: "Валюта добавлена. Включите её для нужных счетов.", currencyInvalid: "Проверьте код и число знаков после запятой.",
    currencyRemove: "Удалить", currencyRemoved: "Валюта удалена.", currencyRemoveFailed: "Не удалось удалить. Возможно, валюту уже используют.",
    currencyConfirm: "Удалить валюту",
    invalid: "Проверьте название и месячную норму.", failed: "Нет связи с сервером."
  }
};
const form = document.getElementById("account-form");
const accountAdd = document.getElementById("account-add");
const accountCreate = document.getElementById("account-create");
const fields = form.elements;
const picker = document.getElementById("language");
let language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let accounts = [];
let currencies = {};
let precision = {};
let unused = [];
let bookCurrencyEditable = false;
let currencyNotice = null;
let notice = null;
let saving = false;
let editing = null;
const currencyForm = document.getElementById("currency-form");
const bookDialog = document.getElementById("book-currency-dialog");
const bookEditor = document.getElementById("book-currency-form");
const bookStatus = document.getElementById("book-currency-status");
const bookSave = document.getElementById("book-currency-save");
const bookCancel = document.getElementById("book-currency-cancel");
const editBook = document.getElementById("book-currency-edit");
let resetMode = false;
const sectionName = new URLSearchParams(location.search).get("section");
const sections = Array.from(document.querySelectorAll("[data-section]"));
const currentSection = sections.find(item => item.dataset.section === sectionName);
const directorySearch = document.getElementById("directory-search");
const directoryKind = document.getElementById("directory-kind");
const directoryEmpty = document.getElementById("directory-empty");
const directoryList = sectionName === "accounts" ? document.getElementById("account-list")
  : sectionName === "norms" ? document.getElementById("norm-list") : null;
if (currentSection) {
  currentSection.hidden = false;
  document.getElementById("settings-directory").hidden = true;
  document.getElementById("settings-back").hidden = false;
  document.getElementById("settings-heading").dataset.text = currentSection.dataset.title;
}
if (directoryList) {
  const filters = document.getElementById("directory-filters");
  directoryList.before(filters);
  directoryList.after(directoryEmpty);
  filters.hidden = false;
  directorySearch.addEventListener("input", filterDirectory);
  directoryKind.addEventListener("change", filterDirectory);
}

function filterDirectory() {
  if (!directoryList) return;
  const query = directorySearch.value.trim().toLocaleLowerCase(language);
  const kind = directoryKind.value;
  const count = Number(Boolean(query)) + Number(Boolean(kind));
  const heading = directorySearch.closest("details").querySelector("summary");
  heading.textContent = words[language].filters + (count ? " (" + count + ")" : "");
  if (count === 1) {
    const value = document.createElement("span");
    value.className = "journal-filter-value";
    value.textContent = " · " + (kind ? directoryKind.selectedOptions[0].textContent : directorySearch.value.trim());
    heading.append(value);
  }
  let matches = false;
  for (const row of directoryList.children) {
    row.hidden = Boolean((kind && row.dataset.kind !== kind) ||
      !row.dataset.name.toLocaleLowerCase(language).includes(query));
    if (!row.hidden) matches = true;
  }
  directoryEmpty.hidden = matches || !accounts.length;
}

function startEdit(account) {
  editing = account;
  notice = null;
  form.reset();
  fields.name.value = account.name;
  fields.kind.value = account.kind;
  fields.hidden.checked = account.hidden;
  renderCurrencyChoices(account.available_currencies, account.currencies);
  form.hidden = false;
  renderAccounts();
  fields.name.focus();
}

function renderCurrencyChoices(choices, selected = choices) {
  document.getElementById("currency-checks").replaceChildren(...choices.map(code => {
    const label = document.createElement("label");
    label.className = "check-line";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.name = "currency";
    input.value = code;
    input.checked = selected.includes(code);
    label.append(input, code);
    return label;
  }));
}

function closeAccountForm() {
  const edited = editing?.id;
  editing = null;
  form.reset();
  form.hidden = true;
  accountCreate.append(form);
  return edited;
}

function cancelEdit() {
  if (saving) return;
  const edited = closeAccountForm();
  notice = null;
  renderAccounts();
  focusAccountAction(edited);
}

function focusAccountAction(id) {
  const edit = Array.from(document.querySelectorAll("[data-edit-account]"))
    .find(button => button.dataset.editAccount === id);
  (edit ?? accountAdd).focus();
}

accountAdd.addEventListener("click", () => {
  if (saving) return;
  if (!form.hidden && !editing) {
    cancelEdit();
    return;
  }
  closeAccountForm();
  notice = null;
  renderCurrencyChoices(currencies[fields.kind.value] ?? []);
  form.hidden = false;
  renderAccounts();
  fields.name.focus();
});

function toggleForm(editor, open, focus = true) {
  const trigger = document.querySelector('[aria-controls="' + editor.id + '"]');
  editor.hidden = !open;
  trigger.setAttribute("aria-expanded", String(open));
  if (focus) (open ? editor.querySelector("input") : trigger).focus();
}

for (const editor of [currencyForm]) {
  document.querySelector('[aria-controls="' + editor.id + '"]').addEventListener("click", () => {
    toggleForm(editor, editor.hidden);
  });
  editor.querySelector("[data-close-form]").addEventListener("click", () => toggleForm(editor, false));
}

function settingsRow(title, detail) {
  const row = document.createElement("li");
  row.className = "card settings-row";
  const line = document.createElement("div");
  line.className = "settings-row-line";
  const info = document.createElement("div");
  info.className = "settings-row-info";
  const name = document.createElement("strong");
  name.textContent = title;
  const meta = document.createElement("p");
  meta.className = "meta";
  meta.textContent = detail;
  info.append(name, meta);
  const actions = document.createElement("div");
  actions.className = "settings-row-actions";
  line.append(info, actions);
  row.append(line);
  return {row, meta, actions};
}

function renderAccounts() {
  const t = words[language];
  document.documentElement.lang = language;
  picker.value = language;
  document.querySelectorAll("[data-text]").forEach(node => node.textContent = t[node.dataset.text]);
  document.getElementById("settings-status").textContent = notice ? t[notice] : "";
  document.getElementById("hide-field").hidden = !editing;
  document.getElementById("account-currencies").hidden = !(editing?.available_currencies ?? currencies[fields.kind.value])?.length;
  accountAdd.setAttribute("aria-expanded", String(!form.hidden && !editing));
  accountAdd.disabled = saving;
  document.getElementById("account-save").textContent = editing ? t.update : t.add;
  fields.kind.disabled = Boolean(editing);
  document.getElementById("account-list").replaceChildren(...accounts.map(account => {
    const {row, actions} = settingsRow(account.name, t[account.kind] + (account.hidden ? " · " + t.hidden : ""));
    row.dataset.name = account.name;
    row.dataset.kind = account.kind;
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "secondary";
    edit.dataset.editAccount = account.id;
    edit.setAttribute("aria-controls", form.id);
    edit.setAttribute("aria-expanded", String(editing?.id === account.id));
    edit.textContent = t.edit;
    edit.disabled = saving;
    edit.addEventListener("click", () => editing?.id === account.id ? cancelEdit() : startEdit(account));
    if (!["gross", "fx", "equity"].includes(account.kind)) actions.append(edit);
    if (account.can_delete) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "secondary";
      remove.textContent = t.deleteAccount;
      remove.setAttribute("aria-label", t.confirmDeleteAccount + " " + account.name);
      remove.disabled = saving;
      remove.addEventListener("click", () => removeAccount(account));
      actions.append(remove);
    }
    if (editing?.id === account.id) row.append(form);
    return row;
  }));
  form.querySelector("fieldset").disabled = saving;
  document.getElementById("currency-status").textContent = currencyNotice ? t[currencyNotice] : "";
  editBook.disabled = !bookCurrencyEditable;
  document.getElementById("book-currency-locked").hidden = bookCurrencyEditable || !Object.keys(precision).length;
  const orderedCurrencies = Object.entries(precision).sort(([left], [right]) =>
    Number(right === bookCurrency) - Number(left === bookCurrency) || left.localeCompare(right));
  document.getElementById("currency-directory").replaceChildren(...orderedCurrencies.map(([code, digits]) => {
    const primary = code === bookCurrency;
    const {row, actions} = settingsRow(code, t.currencyDigits + " " + digits);
    if (primary) {
      row.classList.add("book-currency-row");
      const badge = document.createElement("span");
      badge.className = "book-currency-badge";
      badge.textContent = t.bookCurrencyLabel;
      actions.append(badge);
    }
    if (unused.includes(code)) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = t.currencyRemove;
      button.setAttribute("aria-label", t.currencyRemove + " " + code);
      button.addEventListener("click", () => removeCurrency(code, button));
      actions.append(button);
    }
    return row;
  }));
  renderNorms();
  if (directoryList) {
    const kind = directoryKind.value;
    const types = [...new Set(Array.from(directoryList.children, row => row.dataset.kind))];
    types.sort((a, b) => t[a].localeCompare(t[b], language));
    directoryKind.replaceChildren(new Option(t.allTypes, ""), ...types.map(type => new Option(t[type], type)));
    if (types.includes(kind)) directoryKind.value = kind;
    filterDirectory();
  }
}

function renderNorms() {
  const t = words[language];
  const list = document.getElementById("norm-list");
  list.replaceChildren(...accounts.filter(account => ["budget", "reserve"].includes(account.kind)).map(account => {
    const {row, meta, actions: rowActions} = settingsRow(account.name, "");
    row.dataset.name = account.name;
    row.dataset.kind = account.kind;
    const updateHeading = () => {
      meta.textContent = formatAmount(account.norm ?? 0, bookCurrency, language) + (account.hidden ? " · " + t.hidden : "");
    };
    updateHeading();
    const form = document.createElement("form");
    form.className = "expense-fields";
    form.id = "norm-editor-" + account.id;
    form.hidden = true;
    const edit = document.createElement("button");
    edit.className = "secondary";
    edit.type = "button";
    edit.textContent = t.edit;
    edit.setAttribute("aria-controls", form.id);
    edit.setAttribute("aria-expanded", "false");
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.inputMode = "decimal";
    input.required = true;
    input.value = bookInput(account.norm ?? 0);
    edit.addEventListener("click", () => {
      form.hidden = !form.hidden;
      edit.setAttribute("aria-expanded", String(!form.hidden));
      if (!form.hidden) input.focus();
    });
    label.append(t.norm, input);
    const actions = document.createElement("div");
    actions.className = "expense-actions";
    const save = document.createElement("button");
    save.textContent = t.update;
    const suggest = document.createElement("button");
    suggest.className = "secondary";
    suggest.type = "button";
    suggest.textContent = t.suggestNorm;
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    async function run(action) {
      save.disabled = suggest.disabled = true;
      status.textContent = "";
      try {
        await action();
      } catch {
        status.textContent = t.failed;
      } finally {
        save.disabled = suggest.disabled = false;
      }
    }
    suggest.addEventListener("click", () => run(async () => {
      const response = await budgetFetch("/api/norms");
      if (!response.ok) throw new Error("Suggestions request");
      const {suggestions} = await response.json();
      input.value = bookInput(suggestions[account.id] ?? 0);
      input.focus();
      input.select();
    }));
    form.addEventListener("submit", event => {
      event.preventDefault();
      const norm = parseBookAmount(input.value);
      if (norm === null) {
        status.textContent = t.invalid;
        return;
      }
      run(async () => {
        const response = await budgetFetch("/api/norms", {
          method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: account.id, norm})
        });
        if (!response.ok) throw new Error("Save norm");
        account.norm = norm;
        updateHeading();
        status.textContent = t.normSaved;
      });
    });
    actions.append(suggest, save);
    form.append(label, actions, status);
    rowActions.append(edit);
    row.append(form);
    return row;
  }));
}

async function loadAccounts() {
  const response = await budgetFetch("/api/accounts");
  if (!response.ok) throw new Error("Accounts request");
  const data = await response.json();
  ({ accounts, currencies, precision, unused_currencies: unused } = data);
  bookCurrencyEditable = data.book_currency_editable;
  document.getElementById("previous-backup").hidden = !data.pre_restore_backup;
  document.getElementById("pre-reset-backup").hidden = !data.pre_reset_backup;
  setCurrencyPrecision(precision);
  if (!editing) renderCurrencyChoices(currencies[fields.kind.value] ?? []);
}

function setBookDigits() {
  const code = bookEditor.elements.code.value.trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(code)) return;
  const existing = Object.hasOwn(precision, code);
  bookEditor.elements.digits.value = existing ? precision[code] :
    new Intl.NumberFormat(language, {style: "currency", currency: code}).resolvedOptions().maximumFractionDigits;
  bookEditor.elements.digits.readOnly = existing && !resetMode;
}

function openBookDialog(reset) {
  resetMode = reset;
  const t = words[language];
  bookEditor.reset();
  bookEditor.elements.code.value = bookCurrency;
  setBookDigits();
  const codes = new Set([bookCurrency, ...Object.keys(precision), ...(Intl.supportedValuesOf?.("currency") ?? [])]);
  document.getElementById("book-currency-codes").replaceChildren(...Array.from(codes).sort().map(code => new Option(code, code)));
  document.getElementById("book-currency-title").textContent = t[reset ? "resetBudget" : "changeBookCurrency"];
  document.getElementById("book-currency-note").textContent = t[reset ? "resetWarning" : "bookCurrencyHelp"];
  document.getElementById("reset-confirmation").hidden = !reset;
  bookEditor.elements.confirmReset.required = reset;
  bookSave.textContent = t[reset ? "resetBudget" : "update"];
  bookStatus.textContent = "";
  bookDialog.showModal();
}

editBook.addEventListener("click", () => openBookDialog(false));
document.getElementById("reset-budget").addEventListener("click", () => {
  if (window.confirm(words[language].resetConfirm)) openBookDialog(true);
});
bookCancel.addEventListener("click", () => bookDialog.close());
bookEditor.elements.code.addEventListener("input", setBookDigits);
bookEditor.addEventListener("submit", async event => {
  event.preventDefault();
  const t = words[language];
  bookSave.disabled = bookCancel.disabled = true;
  bookStatus.textContent = "";
  try {
    const headers = {"Content-Type": "application/json", ...(resetMode ? {"X-Budget-Reset": "confirm"} : {})};
    const response = await budgetFetch(resetMode ? "/api/data/reset" : "/api/book-currency", {
      method: "POST", headers, body: JSON.stringify({
        code: bookEditor.elements.code.value, digits: Number(bookEditor.elements.digits.value)
      })
    });
    if (!response.ok) {
      bookStatus.textContent = response.status === 409 ? t.bookCurrencyLocked : t.currencyInvalid;
      return;
    }
    if (resetMode) {
      sessionStorage.setItem("budget.reset-complete", "yes");
      location.assign("/settings?section=currencies");
    } else location.reload();
  } catch {
    bookStatus.textContent = t.failed;
  } finally {
    bookSave.disabled = bookCancel.disabled = false;
  }
});

async function removeAccount(account) {
  if (saving || !window.confirm(words[language].confirmDeleteAccount + " «" + account.name + "»?")) return;
  saving = true;
  notice = null;
  renderAccounts();
  try {
    const response = await budgetFetch("/api/accounts/delete", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id: account.id})
    });
    if (response.ok) {
      if (editing?.id === account.id) closeAccountForm();
      notice = "accountDeleted";
    } else {
      notice = response.status === 409 ? "accountDeleteBlocked" : "failed";
    }
    await loadAccounts();
  } catch {
    notice = "failed";
  } finally {
    saving = false;
    renderAccounts();
    focusAccountAction(account.id);
  }
}

document.getElementById("restore-form").addEventListener("submit", async event => {
  event.preventDefault();
  const editor = event.currentTarget;
  const input = editor.elements.backupFile;
  const file = input.files[0];
  const status = document.getElementById("restore-status");
  if (!file || !file.size || file.size > 64 * 1024 * 1024) {
    status.textContent = words[language].restoreInvalid;
    return;
  }
  if (!window.confirm(words[language].restoreConfirm)) return;
  const button = editor.querySelector("button");
  input.disabled = button.disabled = true;
  try {
    const response = await budgetFetch("/api/restore", {
      method: "POST", headers: {"Content-Type": "application/octet-stream", "X-Budget-Restore": "confirm"}, body: file
    });
    if (!response.ok) throw new Error("Restore request");
    editor.reset();
    const restored = await (await budgetFetch("/api/accounts")).json();
    if (restored.book_currency !== bookCurrency) {
      sessionStorage.setItem("budget.restore-complete", "yes");
      location.reload();
      return;
    }
    document.getElementById("previous-backup").hidden = false;
    status.textContent = words[language].restoreDone;
  } catch {
    status.textContent = words[language].restoreInvalid;
  } finally {
    input.disabled = button.disabled = false;
  }
});

async function removeCurrency(code, button) {
  if (!window.confirm(words[language].currencyConfirm + " " + code + "?")) return;
  button.disabled = true;
  try {
    const response = await budgetFetch("/api/currencies/delete", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({code})
    });
    if (!response.ok) throw new Error("Currency delete request");
    if (editing) cancelEdit();
    await loadAccounts();
    currencyNotice = "currencyRemoved";
  } catch {
    currencyNotice = "currencyRemoveFailed";
  }
  renderAccounts();
  document.getElementById("currency-add").focus();
}

currencyForm.addEventListener("submit", async event => {
  event.preventDefault();
  const editor = event.currentTarget;
  const button = editor.querySelector("button");
  button.disabled = true;
  try {
    const response = await budgetFetch("/api/currencies", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({code: editor.elements.code.value, digits: Number(editor.elements.digits.value)})
    });
    if (!response.ok) throw new Error("Currency request");
    await loadAccounts();
    currencyNotice = "currencySaved";
    editor.reset();
    toggleForm(editor, false);
  } catch {
    currencyNotice = "currencyInvalid";
  } finally {
    button.disabled = false;
    renderAccounts();
  }
});

picker.addEventListener("change", () => {
  language = picker.value;
  localStorage.setItem("budget.language", language);
  renderAccounts();
});
fields.kind.addEventListener("change", () => {
  renderCurrencyChoices(currencies[fields.kind.value] ?? []);
  renderAccounts();
});
document.getElementById("account-cancel").addEventListener("click", cancelEdit);
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (saving) return;
  const name = fields.name.value.trim();
  if (!name) {
    notice = "invalid";
    renderAccounts();
    return;
  }
  const data = editing ? {
    name, id: editing.id, hidden: fields.hidden.checked,
    currencies: new FormData(form).getAll("currency")
  } : {name, kind: fields.kind.value, currencies: new FormData(form).getAll("currency")};
  const path = editing ? "/api/accounts/update" : "/api/accounts";
  const edited = editing?.id;
  saving = true;
  notice = null;
  renderAccounts();
  try {
    const response = await budgetFetch(path, {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
    });
    if (response.status === 409) notice = "duplicate";
    else if (!response.ok) notice = "invalid";
    else {
      closeAccountForm();
      notice = "saved";
      await loadAccounts();
    }
  } catch {
    notice = "failed";
  }
  saving = false;
  renderAccounts();
  if (notice === "saved") focusAccountAction(edited);
});

renderAccounts();
if (sectionName === "currencies" && sessionStorage.getItem("budget.reset-complete")) {
  sessionStorage.removeItem("budget.reset-complete");
  currencyNotice = "resetDone";
}
if (sectionName === "data" && sessionStorage.getItem("budget.restore-complete")) {
  sessionStorage.removeItem("budget.restore-complete");
  document.getElementById("restore-status").textContent = words[language].restoreDone;
}
if (currentSection && sectionName !== "language") {
  loadAccounts().catch(() => { notice = "failed"; }).finally(renderAccounts);
}
