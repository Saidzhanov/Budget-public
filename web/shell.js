(() => {
  if (document.body.classList.contains("operation-embedded")) return;
  const nav = document.querySelector(".app-navigation");
  const picker = document.getElementById("language");
  const labels = {
    en: {money: "Money", budget: "Budget", new: "New entry", journal: "Journal", reports: "Reports", menu: "Menu",
      title: "New transaction", correct: "Correct transaction", repeat: "Repeat transaction",
      close: "Close", expense: "Expense", income: "Income", transfer: "Transfer", exchange: "Exchange", debt: "Debt", templates: "Templates", createTemplate: "New template",
      plan: "Budget", prepareBudget: "Prepare Monthly Budget", editTemplate: "Edit template"},
    ru: {money: "Деньги", budget: "Бюджет", new: "Новая операция", journal: "Журнал", reports: "Отчёты", menu: "Меню",
      title: "Новая операция", correct: "Исправление операции", repeat: "Повтор операции",
      close: "Закрыть", expense: "Расход", income: "Доход", transfer: "Перевод", exchange: "Обмен", debt: "Долг",
      templates: "Шаблоны", createTemplate: "Новый шаблон", plan: "Бюджет", prepareBudget: "Подготовить бюджет на месяц",
      editTemplate: "Редактирование шаблона"}
  };
  const current = ({
    "/": "budget", "/budget/prepare": "budget", "/money": "money", "/expense": "new", "/movement": "new",
    "/journal": new URLSearchParams(location.search).get("mode") === "purge" ? "menu" : "journal",
    "/reports": "menu", "/settings": "menu", "/templates": "menu"
  })[location.pathname];
  const operations = {
    expense: "/expense?panel=1",
    income: "/expense?kind=income&panel=1",
    transfer: "/movement?kind=transfer&panel=1",
    exchange: "/movement?kind=exchange&panel=1",
    debt: "/movement?kind=give+debt&panel=1",
    templates: "/templates?panel=1"
  };
  const icons = {
    expense: "M4 7h16v12H4zM8 13h8",
    income: "M4 7h16v12H4zM8 13h8m-4-4v8",
    transfer: "M3 8h17m-4-4 4 4-4 4M21 16H4m4-4-4 4 4 4",
    exchange: "M4 11a8 8 0 0 1 14-5l2 2m0-5v5h-5M20 13a8 8 0 0 1-14 5l-2-2m0 5v-5h5",
    debt: "M6 3h12v18H6zM9 8h6m-6 4h6m-6 4h4",
    templates: "M8 3h12v14M4 7h12v14H4zM7 11h6m-6 4h6",
    plan: "M4 6h16v14H4zM8 3v6m8-6v6M4 11h16m-12 4h2m4 0h2"
  };
  function operationTile(control, key) {
    const namespace = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(namespace, "svg");
    const path = document.createElementNS(namespace, "path");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("aria-hidden", "true");
    path.setAttribute("d", icons[key]);
    icon.append(path);
    control.className = "secondary operation-tile";
    control.append(icon, document.createElement("span"));
    return control;
  }
  const openLink = nav.querySelector('[data-nav="new"]');
  const dialog = document.createElement("dialog");
  dialog.className = "operation-dialog";
  dialog.setAttribute("aria-labelledby", "operation-title");
  const header = document.createElement("div");
  header.className = "operation-header";
  const title = document.createElement("h2");
  title.id = "operation-title";
  const close = document.createElement("button");
  close.type = "button";
  close.className = "secondary operation-close";
  close.textContent = "×";
  close.addEventListener("click", () => dialog.close());
  header.append(title, close);
  const choices = document.createElement("div");
  choices.className = "operation-choices";
  const budgetAction = operationTile(document.createElement("a"), "plan");
  budgetAction.href = "/budget/prepare";
  const content = document.createElement("div");
  content.className = "operation-content";
  const frames = new Map();
  const buttons = new Map();
  let ledgerChanged = false;
  let operationLink = null;
  let operationMode = "title";
  let activeKey = null;

  function selectOperation(key) {
    activeKey = key;
    if (key === "templates") {
      operationMode = "title";
      frames.get(key)?.remove();
      frames.delete(key);
    }
    if (!frames.has(key)) {
      const frame = document.createElement("iframe");
      if (operationLink) {
        const url = new URL(operationLink.href);
        url.searchParams.set("panel", "1");
        frame.src = url.pathname + url.search;
      } else {
        frame.src = operations[key] + (operationMode === "createTemplate" ? "&createTemplate=1" : "");
      }
      frames.set(key, frame);
      content.append(frame);
    }
    for (const [id, frame] of frames) frame.hidden = id !== key;
    for (const [id, button] of buttons) {
      button.hidden = operationMode === "createTemplate" ? id === "templates" : Boolean(operationLink && id !== key);
      button.setAttribute("aria-pressed", String(id === key));
    }
    update();
  }

  for (const key of Object.keys(operations)) {
    const button = operationTile(document.createElement("button"), key);
    button.type = "button";
    button.addEventListener("click", () => selectOperation(key));
    buttons.set(key, button);
    choices.append(button);
  }
  choices.append(budgetAction);
  dialog.append(header, choices, content);
  document.body.append(dialog);
  openLink.setAttribute("aria-haspopup", "dialog");
  document.addEventListener("click", event => {
    const link = event.target.closest("a[data-operation-dialog]");
    if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || dialog.open) return;
    const params = new URL(link.href).searchParams;
    const kind = params.get("kind");
    const key = Object.hasOwn(operations, kind) ? kind : "debt";
    event.preventDefault();
    operationLink = link;
    operationMode = link.dataset.operationDialog;
    selectOperation(key);
    dialog.showModal();
    buttons.get(key).focus();
  });
  document.getElementById("add-template")?.addEventListener("click", openTemplateCreator);
  openLink.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (dialog.open) return;
    selectOperation("expense");
    dialog.showModal();
    buttons.get("expense").focus();
  });
  dialog.addEventListener("click", event => {
    if (event.target === dialog) {
      const box = dialog.getBoundingClientRect();
      if (event.clientX < box.left || event.clientX > box.right ||
          event.clientY < box.top || event.clientY > box.bottom) dialog.close();
    }
  });
  function openTemplateCreator() {
    content.replaceChildren();
    frames.clear();
    operationMode = "createTemplate";
    selectOperation("expense");
    if (!dialog.open) dialog.showModal();
    buttons.get("expense").focus();
  }
  window.addEventListener("message", event => {
    if (event.origin !== location.origin ||
        !Array.from(frames.values()).some(frame => frame.contentWindow === event.source)) return;
    if (event.data === "budget:operation-saved") ledgerChanged = true;
    if (event.data === "budget:template-saved" && ["createTemplate", "editTemplate"].includes(operationMode)) location.reload();
  });
  dialog.addEventListener("close", () => {
    const trigger = operationLink ?? openLink;
    operationLink = null;
    operationMode = "title";
    activeKey = null;
    if (ledgerChanged) window.dispatchEvent(new Event("budget:changed"));
    ledgerChanged = false;
    content.replaceChildren();
    frames.clear();
    (trigger.isConnected ? trigger : openLink).focus();
  });

  function update() {
    const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
    const t = labels[language];
    nav.setAttribute("aria-label", language === "ru" ? "Основная навигация" : "Main navigation");
    nav.querySelectorAll("a").forEach(link => {
      const key = link.dataset.nav;
      link.lastElementChild.textContent = t[key];
      link.setAttribute("aria-label", t[key]);
      if (key === current) link.setAttribute("aria-current", "page");
    });
    title.textContent = t[operationMode];
    choices.dataset.mode = operationMode;
    budgetAction.lastElementChild.textContent = t.plan;
    budgetAction.setAttribute("aria-label", t.prepareBudget);
    budgetAction.title = t.prepareBudget;
    budgetAction.hidden = operationMode !== "title";
    const budgetDate = document.getElementById("budget-date")?.value;
    budgetAction.href = "/budget/prepare" + (budgetDate ? "?" + new URLSearchParams({date: budgetDate}) : "");
    close.setAttribute("aria-label", t.close);
    for (const [key, button] of buttons) button.lastElementChild.textContent = t[key];
    for (const [key, frame] of frames) frame.title = operationLink && key === activeKey ? t[operationMode] : t[key];
  }
  update();
  picker?.addEventListener("change", () => queueMicrotask(update));
})();
