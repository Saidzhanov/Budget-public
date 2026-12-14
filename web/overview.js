const strings = {
  en: {
    emptyBalances: "No amounts above one cent for these dates.",
    backToMenu: "Back to Menu",
    nextMonths: "More months →", previousMonths: "← Earlier months",
    language: "Language", budget: "Budget", journal: "Journal", expense: "+ Expense", settings: "Accounts",
    money: "Money", reports: "Reports", date: "Balances on", from: "From", to: "To", apply: "Apply", invalidRange: "Choose a start date on or before the end date.",
    loading: "Loading…", failed: "Could not load results.", wallet: "Money available", receivable: "Owed to us",
    payable: "We owe", reconcile: "Compare with actual balance", actual: "Actual balance", difference: "Difference (actual − recorded)", matches: "Balances match", hidden: "Hidden from new entries", booked: "Book value", estimate: "Value on selected date", unavailable: "Reference rate unavailable",
    saveCheck: "Save reconciliation", reconciled: "Reconciled on selected date", monthReconciled: "End-of-month balances reconciled", todayBalance: "Today", selectedBalance: "Selected date", account: "Account", checkOutdated: "Ledger changed. Reconcile again.", checkFailed: "Could not save. Check the amounts or reload the balances.", adjustmentCad: `Value of the difference in ${bookCurrency} (positive)`,
    income: "Income", expenses: "Expenses", net: "Income minus expenses", realizedFx: "Realized exchange gain / loss",
    noActivity: "No activity for this period.", plan: "Plan and actual", allocated: "Allocated in period", spent: "Spent in period", charts: "Monthly charts", incomeChart: "Income and expenses", planChart: "Allocated and spent", moneyChart: "Balances by month", cashSeries: "Money on hand", netAssets: "Net assets", chartJournal: "View dates in Journal", allocationSeries: "Allocated", spentSeries: "Spent", bookedChart: "Book values as of the last included date in each month"
  },
  ru: {
    emptyBalances: "На эти даты нет сумм больше одной копейки по модулю.",
    backToMenu: "Назад в меню",
    nextMonths: "Ещё месяцы →", previousMonths: "← Предыдущие месяцы",
    language: "Язык", budget: "Бюджет", journal: "Журнал", expense: "+ Расход", settings: "Счета",
    money: "Деньги", reports: "Отчёты", date: "Остатки на дату", from: "С", to: "По", apply: "Применить", invalidRange: "Дата начала должна быть не позже даты окончания.",
    loading: "Загрузка…", failed: "Не удалось загрузить данные.", wallet: "Деньги", receivable: "Нам должны",
    payable: "Мы должны", reconcile: "Сверить с фактическим остатком", actual: "Фактический остаток", difference: "Разница (факт − учёт)", matches: "Остатки совпадают", hidden: "Скрыт из формы ввода", booked: "Учётный остаток", estimate: "Стоимость на выбранную дату",
    saveCheck: "Сохранить сверку", reconciled: "Сверено на выбранную дату", monthReconciled: "Остатки на конец месяца сверены", todayBalance: "Сегодня", selectedBalance: "Выбранная дата", account: "Счёт", checkOutdated: "Проводки изменились. Сверьте остаток ещё раз.", checkFailed: "Не удалось сохранить сверку. Проверьте суммы или обновите остатки.", adjustmentCad: `Стоимость разницы в ${bookCurrency} (положительная сумма)`,
    unavailable: "Справочный курс недоступен", income: "Доходы", expenses: "Расходы",
    net: "Доходы минус расходы", realizedFx: "Курсовая прибыль / убыток", noActivity: "За этот период движения нет.",
    plan: "План и факт", allocated: "Распределено за период", spent: "Потрачено за период", charts: "Графики по месяцам", incomeChart: "Доходы и расходы", planChart: "Распределено и потрачено", moneyChart: "Остатки по месяцам", cashSeries: "Деньги на счетах", netAssets: "Чистые активы", chartJournal: "Открыть даты в журнале", allocationSeries: "Распределено", spentSeries: "Потрачено", bookedChart: "Учётная стоимость на последнюю включённую дату месяца"
  }
};

const page = location.pathname === "/money" ? "money" : "reports";
const period = document.getElementById("period");
const reportPeriod = document.getElementById("report-period");
const reportFrom = reportPeriod.elements.from;
const reportTo = reportPeriod.elements.to;
const content = document.getElementById("overview-content");
const status = document.getElementById("overview-status");
const today = new Date();
const day = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"),
  String(today.getDate()).padStart(2, "0")].join("-");
const language = localStorage.getItem("budget.language") === "ru" ? "ru" : "en";
let result = null;
const openMoneyAccounts = new Set();
let notice = null;
let version = 0;
let chartMode = "activity";
let chartMonth = null;
const dates = new URLSearchParams(location.search);
period.value = day;
reportFrom.value = dates.get("from") || day.slice(0, 4) + "-01-01";
reportTo.value = dates.get("to") || day;
document.getElementById("money-period").hidden = page !== "money";
reportPeriod.hidden = page !== "reports";
document.getElementById("reports-back").hidden = page !== "reports";


function node(tag, text, className) {
  const value = document.createElement(tag);
  if (text) value.textContent = text;
  if (className) value.className = className;
  return value;
}
const cad = amount => formatAmount(amount, bookCurrency, language);

function pair(label, value) {
  const row = node("div", "", "overview-pair");
  row.append(node("span", label), node("strong", value));
  return row;
}

function reconcile(account, t) {
  const details = node("details", "", "balance-check");
  details.append(node("summary", t.reconcile));
  for (const [code, check] of Object.entries(account.reconciliation)) {
    const form = node("form", "", "card");
    const label = node("label", t.actual + " (" + code + ")");
    const input = node("input");
    input.inputMode = "decimal";
    input.required = true;
    if (check.actual !== null) input.value = minorInput(check.actual, code);
    const output = node("output", "", "meta");
    output.setAttribute("aria-live", "polite");
    const equivalent = node("label", t.adjustmentCad);
    const cadInput = node("input");
    cadInput.inputMode = "decimal";
    equivalent.append(cadInput);
    const save = node("button", t.saveCheck);
    const resultDay = result.as_of;
    const message = node("p", check.status === "matched" ? t.reconciled : check.status === "outdated" ? t.checkOutdated : "", "meta");
    message.setAttribute("role", "status");
    const readActual = () => {
      const raw = input.value.trim();
      const value = parseMinor(raw.startsWith("-") ? raw.slice(1) : raw, code);
      return !raw || value === null ? null : raw.startsWith("-") ? -value : value;
    };
    function updateDifference() {
      const value = readActual();
      const delta = value === null ? 0 : value - check.amount;
      equivalent.hidden = code === bookCurrency || delta === 0;
      cadInput.required = !equivalent.hidden;
      output.textContent = value === null ? "" : delta ? t.difference + ": " + formatAmount(delta, code, language) : t.matches;
    }
    let requestId = crypto.randomUUID();
    form.addEventListener("input", () => {
      requestId = crypto.randomUUID();
      updateDifference();
    });
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const actual = readActual();
      const amount = equivalent.hidden ? null : parseBookAmount(cadInput.value);
      if (actual === null || (!equivalent.hidden && !amount)) {
        message.textContent = t.checkFailed;
        return;
      }
      save.disabled = input.disabled = cadInput.disabled = true;
      try {
        const response = await budgetFetch("/api/reconcile", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({request_id: requestId, account: account.id, currency: code, booked_on: resultDay,
            actual_minor: actual, fingerprint: check.fingerprint,
            ...(amount ? {cad_delta: Math.sign(actual - check.amount) * amount} : {})})
        });
        if (!response.ok) throw new Error("Reconciliation request");
        await load();
      } catch {
        message.textContent = t.checkFailed;
        save.disabled = input.disabled = cadInput.disabled = false;
      }
    });
    label.append(input, output);
    form.append(label, equivalent, save, message);
    if (check.entry) {
      const link = node("a", t.journal, "message-link");
      link.href = "/journal?" + new URLSearchParams({entry: check.entry});
      form.append(link);
    }
    if (check.status === "matched") details.open = true;
    updateDifference();
    details.append(form);
  }
  return details;
}

function renderMoney(t) {
  const current = new Map(result.current.map(account => [account.id, account]));
  const hasBalance = account => account && (Math.abs(account.booked_cad) > 1 ||
    Object.values(account.units).some(amount => Math.abs(amount) > 1));
  const visibleAccounts = result.accounts.filter(account => hasBalance(account) || hasBalance(current.get(account.id)));
  if (!visibleAccounts.length) {
    content.append(node("p", t.emptyBalances));
    return;
  }
  const nextDay = new Date(result.as_of + "T00:00:00Z");
  nextDay.setUTCDate(nextDay.getUTCDate() + 1);
  const active = result.accounts.filter(account => !account.hidden || account.booked_cad || Object.keys(account.units).length);
  if (nextDay.getUTCDate() === 1 && active.length && active.every(account =>
      Object.entries(account.reconciliation).every(([code, check]) =>
        (!check.amount && code !== bookCurrency && check.actual === null) || check.status === "matched"))) {
    content.append(node("p", t.monthReconciled, "card"));
  }
  const format = (value, code) => formatAmount(value, code, language).slice(0, -(code.length + 1));
  const dateFormat = new Intl.DateTimeFormat(language, {dateStyle: "short", timeZone: "UTC"});
  const shortDate = value => dateFormat.format(new Date(value + "T00:00:00Z"));
  const head = node("div", "", "money-grid money-columns");
  const left = node("span", t.account);
  left.append(node("small", t.booked + ` · ${bookCurrency}`));
  for (const [label, date] of [[t.todayBalance, day], [t.selectedBalance, result.as_of]]) {
    const cell = node("span", label);
    cell.append(node("small", shortDate(date)));
    head.append(cell);
  }
  head.prepend(left);
  content.append(head);

  const gridRow = (row, name, now, then, code) => {
    row.append(name, node("span", format(now, code)), node("span", format(then, code)));
    return row;
  };
  for (const kind of ["wallet", "receivable", "payable"]) {
    const accounts = visibleAccounts.filter(account => account.kind === kind);
    if (!accounts.length) continue;
    content.append(node("h2", t[kind]));
    for (const account of accounts) {
      const todayAccount = current.get(account.id) ?? account;
      const card = node("details", "", "card money-account");
      card.dataset.account = account.id;
      card.open = openMoneyAccounts.has(account.id);
      card.addEventListener("toggle", () => {
        if (!card.isConnected) return;
        if (card.open) openMoneyAccounts.add(account.id);
        else openMoneyAccounts.delete(account.id);
      });
      card.append(gridRow(node("summary", "", "money-grid"), node("strong", account.name),
        todayAccount.booked_cad, account.booked_cad, bookCurrency));
      const nativeUnits = item => item.kind === "payable" ? {[bookCurrency]: item.booked_cad} : item.units;
      const todayUnits = nativeUnits(todayAccount);
      const selectedUnits = nativeUnits(account);
      const codes = [...new Set([...Object.keys(todayUnits), ...Object.keys(selectedUnits)])].sort();
      if (account.hidden) card.append(node("p", t.hidden, "meta"));
      for (const code of codes) {
        card.append(gridRow(node("div", "", "money-grid money-currency"), node("span", code),
          todayUnits[code] ?? 0, selectedUnits[code] ?? 0, code));
      }
      const history = node("a", t.journal, "message-link");
      history.href = "/journal?" + new URLSearchParams({account: account.id, to: result.as_of});
      card.append(history, reconcile(account, t));
      content.append(card);
    }
  }
}

function niceAxis(values) {
  let min = 0;
  let max = 0;
  for (const value of values) {
    min = Math.min(min, value);
    max = Math.max(max, value);
  }
  const interval = Math.max(1, (max - min) / 4);
  const power = 10 ** Math.floor(Math.log10(interval));
  const multiple = [1, 2, 5, 10].find(value => value * power >= interval);
  const step = multiple * power;
  return {floor: Math.floor(min / step) * step, ceiling: Math.max(Math.ceil(max / step) * step, min === 0 ? step : 0), step};
}

const monthLabel = (month, short = false) => new Intl.DateTimeFormat(language, {
  month: short ? "short" : "long", year: short ? "2-digit" : "numeric", timeZone: "UTC"
}).format(new Date(month + "-01T00:00:00Z"));

function reportCharts(t) {
  const modes = {
    activity: {label: t.incomeChart, series: [["income", t.income, "green"], ["expenses", t.expenses, "terra"]]},
    plan: {label: t.planChart, series: [["allocated", t.allocationSeries, "blue"], ["expenses", t.spentSeries, "green"]]},
    money: {label: t.moneyChart, series: [["money", t.cashSeries, "green"], ["net_assets", t.netAssets, "blue"]]}
  };
  const card = node("section", "", "card report-chart-card");
  card.append(node("h2", t.charts, "chart-heading"));
  const controls = node("div", "", "chart-controls");
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", t.charts);
  const area = node("div");
  const timeline = result.timeline;
  let chartResize;

  function draw() {
    chartResize?.disconnect();
    const scrollLeft = area.querySelector(".chart-scroll")?.scrollLeft ?? 0;
    area.replaceChildren();
    const { series } = modes[chartMode];
    for (const button of controls.children) {
      button.setAttribute("aria-pressed", String(button.dataset.mode === chartMode));
    }
    const legend = node("div", "", "chart-legend");
    for (const [, label, color] of series) {
      const item = node("span");
      const swatch = node("span", "", "chart-swatch chart-" + color);
      swatch.setAttribute("aria-hidden", "true");
      item.append(swatch, label);
      legend.append(item);
    }
    if (chartMode === "money") area.append(node("p", t.bookedChart, "meta"));
    area.append(legend);
    const { floor, ceiling, step } = niceAxis(timeline.flatMap(row => series.map(([key]) => row[key])));
    const position = value => (ceiling - value) / (ceiling - floor) * 100;
    const formatTick = new Intl.NumberFormat(language, { notation: "compact", maximumFractionDigits: 2 });
    const chart = node("div", "", "grouped-chart");
    const axis = node("div", "", "chart-axis");
    axis.setAttribute("aria-hidden", "true");
    const scroll = node("div", "", "chart-scroll");
    scroll.tabIndex = 0;
    scroll.setAttribute("role", "region");
    scroll.setAttribute("aria-label", modes[chartMode].label);
    const plot = node("div", "", "chart-plot");
    plot.style.setProperty("--month-count", timeline.length);
    const groups = node("div", "", "chart-groups");
    for (let tick = ceiling; tick >= floor; tick -= step) {
      const label = node("span", formatTick.format(tick / 10 ** bookDigits));
      const line = node("span", "", tick === 0 ? "chart-grid-line chart-zero" : "chart-grid-line");
      for (const item of [label, line]) item.style.top = position(tick) + "%";
      axis.append(label);
      plot.append(line);
    }
    scroll.append(plot);
    chart.append(axis, scroll);
    plot.append(groups);
    area.append(chart);
    const scrollButton = node("button", "", "secondary chart-scroll-button");
    scrollButton.type = "button";
    let direction = 1;
    function updateScrollButton() {
      const overflow = scroll.scrollWidth - scroll.clientWidth;
      scrollButton.hidden = overflow < 2;
      direction = scroll.scrollLeft >= overflow - 1 ? -1 : 1;
      scrollButton.textContent = direction === 1 ? t.nextMonths : t.previousMonths;
    }
    scrollButton.addEventListener("click", () => scroll.scrollBy({left: direction * scroll.clientWidth, behavior: "smooth"}));
    scroll.addEventListener("scroll", updateScrollButton, {passive: true});
    area.append(scrollButton);
    chartResize = new ResizeObserver(updateScrollButton);
    chartResize.observe(scroll);
    const details = node("div", "", "chart-details");
    details.setAttribute("aria-live", "polite");
    area.append(details);
    function selectMonth(row) {
      chartMonth = row.month;
      groups.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
      groups.querySelector(`[data-month="${row.month}"]`)?.setAttribute("aria-pressed", "true");
      details.replaceChildren(node("strong", monthLabel(row.month)));
      for (const [key, label] of series) details.append(pair(label, cad(row[key])));
      if (chartMode === "activity") details.append(pair(t.realizedFx, cad(row.fx)));
      const link = node("a", t.chartJournal, "message-link");
      link.href = "/journal?" + new URLSearchParams({from: row.from, to: row.to});
      details.append(link);
    }
    for (const row of timeline) {
      const group = node("button", "", "chart-month");
      group.type = "button";
      group.dataset.month = row.month;
      group.setAttribute("aria-pressed", "false");
      group.setAttribute("aria-label", monthLabel(row.month) + ", " +
        series.map(([key, label]) => label + ": " + cad(row[key])).join(", "));
      const bars = node("span", "", "chart-bar-pair");
      bars.setAttribute("aria-hidden", "true");
      for (const [key, , color] of series) {
        const bar = node("span", "", "chart-bar chart-" + color);
        const height = Math.abs(position(row[key]) - position(0));
        bar.style.top = Math.min(position(row[key]), position(0)) + "%";
        bar.style.height = height + "%";
        bars.append(bar);
      }
      group.append(bars, node("span", monthLabel(row.month, true), "chart-month-label"));
      group.addEventListener("click", () => selectMonth(row));
      groups.append(group);
    }
    selectMonth(timeline.find(row => row.month === chartMonth) ?? timeline[0]);
    scroll.scrollLeft = scrollLeft;
  }

  for (const [key, config] of Object.entries(modes)) {
    const button = node("button", config.label, "secondary chart-mode");
    button.type = "button";
    button.dataset.mode = key;
    button.addEventListener("click", () => { chartMode = key; draw(); });
    controls.append(button);
  }
  card.append(controls, area);
  draw();
  return card;
}

function renderReport(t) {
  const total = values => Object.values(values).reduce((sum, value) => sum + value, 0);
  const summary = node("section", "", "card overview-card");
  const journal = node("a", t.journal, "message-link");
  journal.href = "/journal?" + new URLSearchParams({from: result.from, to: result.to});
  summary.append(journal, pair(t.income, cad(total(result.income))), pair(t.expenses, cad(total(result.expenses))),
    pair(t.net, cad(total(result.income) - total(result.expenses))), pair(t.realizedFx, cad(result.realized_fx)));
  if (result.timeline?.length) content.append(reportCharts(t));
  content.append(summary);
  for (const [key, title] of [["income", t.income], ["expenses", t.expenses]]) {
    content.append(node("h2", title));
    const card = node("section", "", "card overview-card");
    const entries = Object.entries(result[key]);
    for (const [name, amount] of entries) card.append(pair(name, cad(amount)));
    if (!entries.length) card.append(node("p", t.noActivity, "meta"));
    content.append(card);
  }
  if (result.plan.length) content.append(node("h2", t.plan));
  for (const row of result.plan) {
    const card = node("section", "", "card overview-card");
    card.append(node("strong", row.name), pair(t.allocated, cad(row.allocated)), pair(t.spent, cad(row.spent)));
    content.append(card);
  }
}

function render() {
  const t = strings[language];
  document.documentElement.lang = language;
  document.querySelectorAll("[data-text]").forEach(el => el.textContent = t[el.dataset.text]);
  document.getElementById("overview-title").textContent = t[page];
  status.textContent = notice ? t[notice] : "";
  content.replaceChildren();
  if (result) {
    if (page === "money") renderMoney(t);
    else renderReport(t);
  }
}

async function load() {
  const latest = ++version;
  const selected = period.value;
  const filters = page === "money"
    ? {date: selected} : {from: reportFrom.value, to: reportTo.value};
  if (page === "money" && !selected) return;
  result = null;
  if (page === "reports" && (!filters.from || !filters.to || filters.from > filters.to)) {
    notice = "invalidRange";
    render();
    return;
  }
  notice = "loading";
  render();
  try {
    const response = await budgetFetch("/api/" + page + "?" + new URLSearchParams(filters));
    if (!response.ok) throw new Error("Overview request");
    const data = await response.json();
    if (page === "money") {
      if (selected === day) data.current = data.accounts;
      else {
        const current = await budgetFetch("/api/money?" + new URLSearchParams({date: day}));
        if (!current.ok) throw new Error("Current balances request");
        data.current = (await current.json()).accounts;
      }
    }
    if (latest !== version) return;
    setCurrencyPrecision(data.precision);
    if (page === "reports") {
      chartMonth = null;
      history.replaceState(null, "", "/reports?" + new URLSearchParams(filters));
    }
    result = data;
    notice = null;
    render();
    return;
  } catch {
    if (latest !== version) return;
    notice = "failed";
  }
  render();
}

period.addEventListener("change", load);
reportPeriod.addEventListener("submit", event => {
  event.preventDefault();
  load();
});
load();

window.addEventListener("budget:changed", load);
