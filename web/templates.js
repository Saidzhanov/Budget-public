const templateText = {
  en: {templateName: "Template name", templateSave: "Save template", add: "Add template",
    title: "Templates", back: "Back to Menu", empty: "No templates yet.", error: "Could not load or change templates.",
    remove: "Delete", confirm: "Delete this template?", expense: "Expense", income: "Income",
    transfer: "Transfer", exchange: "Exchange", "give debt": "Lend", "collect debt": "Collect debt",
    "take on debt": "Borrow", "return debt": "Repay debt"},
  ru: {templateName: "Название шаблона", templateSave: "Сохранить шаблон", add: "Добавить шаблон",
    title: "Шаблоны", back: "Назад в меню", empty: "Шаблонов пока нет.", error: "Не удалось загрузить или изменить шаблоны.",
    remove: "Удалить", confirm: "Удалить этот шаблон?", expense: "Расход", income: "Доход",
    transfer: "Перевод", exchange: "Обмен", "give debt": "Выдать в долг", "collect debt": "Получить возврат долга",
    "take on debt": "Взять в долг", "return debt": "Вернуть долг"}
};

function enableTemplateEditor(fields, creating) {
  document.getElementById("template-name-field").hidden = !creating;
  fields.template_name.required = creating;
  fields.booked_on.closest("label").hidden = creating;
  fields.booked_on.required = !creating;
}

async function fetchTemplates() {
  const response = await budgetFetch("/api/templates");
  if (!response.ok) throw new Error("Templates request");
  return (await response.json()).templates;
}

async function templateDraft(id) {
  const template = (await fetchTemplates()).find(template => template.id === id);
  if (!template) throw new Error("Template unavailable");
  return template;
}

async function saveTemplateDraft(name, payload, embedded, editingId) {
  const {request_id: id, booked_on, ...draft} = payload;
  const response = await budgetFetch("/api/templates", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({id: editingId ?? id, name, draft, editing: Boolean(editingId)})
  });
  if (!response.ok) throw new Error("Template save");
  if (embedded) window.parent.postMessage("budget:template-saved", location.origin);
  else location.assign("/templates");
}

if (document.getElementById("template-directory")) {
  const embedded = new URLSearchParams(location.search).get("panel") === "1";
  const add = document.getElementById("add-template");
  add.hidden = embedded;
  const back = document.getElementById("template-back");
  back.hidden = embedded;
  const list = document.getElementById("template-directory-list");
  const status = document.getElementById("template-directory-status");
  const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
  let items = [];
  let message = null;
  function renderTemplates() {
    const t = templateText[language];
    document.documentElement.lang = language;
    document.querySelector("h1").textContent = t.title;
    back.textContent = t.back;
    add.textContent = t.add;
    status.textContent = message ? t[message] : "";
    list.replaceChildren(...items.map(({id, name, draft}) => {
      const row = document.createElement("li");
      row.className = "card settings-row";
      const line = document.createElement("div");
      line.className = "settings-row-line";
      const info = document.createElement("div");
      info.className = "settings-row-info";
      const link = document.createElement("a");
      link.className = "settings-row-link";
      link.textContent = name;
      const meta = document.createElement("p");
      meta.className = "meta";
      meta.textContent = t[draft.kind] ?? draft.kind;
      const page = ["expense", "income"].includes(draft.kind) ? "expense" : "movement";
      link.href = "/" + page + "?" + new URLSearchParams({
        kind: draft.kind, templateDraft: id, ...(embedded ? {panel: "1"} : {createTemplate: "1"})
      });
      if (!embedded) link.dataset.operationDialog = "editTemplate";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "secondary";
      remove.textContent = t.remove;
      remove.setAttribute("aria-label", t.remove + " " + name);
      remove.addEventListener("click", async () => {
        if (!confirm(t.confirm)) return;
        remove.disabled = true;
        try {
          const response = await budgetFetch("/api/templates/delete", {
            method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({id})
          });
          if (!response.ok) throw new Error("Template delete");
          await loadTemplates();
        } catch {
          message = "error";
          renderTemplates();
        }
      });
      info.append(link, meta);
      const actions = document.createElement("div");
      actions.className = "settings-row-actions";
      if (!embedded) actions.append(remove);
      line.append(info, actions);
      row.append(line);
      return row;
    }));
  }
  async function loadTemplates() {
    try {
      items = await fetchTemplates();
      message = items.length ? null : "empty";
    } catch {
      message = "error";
    }
    renderTemplates();
  }
  renderTemplates();
  loadTemplates();
}
