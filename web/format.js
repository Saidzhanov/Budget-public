let currencyPrecision = {};
const bookCurrency = document.body.dataset.bookCurrency ?? "CAD";
const bookDigits = Number(document.body.dataset.bookDigits ?? "2");
const currencyDigits = code => code === bookCurrency ? bookDigits : currencyPrecision[code] ?? 2;
const setCurrencyPrecision = precision => { currencyPrecision = precision ?? {}; };
const minorInput = (minor, currency) => (minor / 10 ** currencyDigits(currency)).toFixed(currencyDigits(currency));
const bookInput = value => minorInput(value, bookCurrency);
const budgetFetch = (path, options) => fetch(path, options?.method === "POST"
  ? {...options, headers: {...options.headers, "X-Budget-Book-Currency": bookCurrency}}
  : options);

function formatAmount(minor, currency, language) {
  const digits = currencyDigits(currency);
  return new Intl.NumberFormat(language === "ru" ? "ru-RU" : "en-CA", {
    minimumFractionDigits: digits, maximumFractionDigits: digits
  }).format(minor / 10 ** digits) + " " + currency;
}

function parseMinor(raw, currency) {
  if (raw.trim() === "") return 0;
  const digits = currencyDigits(currency);
  const match = /^(\d{1,12})(?:[.,](\d*))?$/.exec(raw.trim());
  if (!match || (match[2]?.length ?? 0) > digits) return null;
  const number = Number(match[1]) * 10 ** digits + Number((match[2] || "").padEnd(digits, "0"));
  return number <= 999_999_999_999 ? number : null;
}

const parseBookAmount = raw => parseMinor(raw, bookCurrency);

// Keep the native calendar and ISO form values while displaying dates in the
// application's Russian format, independently of the browser's region.
function localizeDateInput(date) {
  if (date.parentElement.classList.contains("local-date")) return;
  const nativeValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
  const wrapper = document.createElement("span");
  wrapper.className = "local-date";
  const text = document.createElement("input");
  text.type = "text";
  text.inputMode = "numeric";
  text.placeholder = "ДД.ММ.ГГГГ";
  text.maxLength = 10;
  const caption = date.closest("label")?.querySelector("span");
  if (date.id && caption) {
    caption.id ||= date.id + "-label";
    text.setAttribute("aria-labelledby", caption.id);
  }
  const calendar = document.createElement("button");
  calendar.type = "button";
  calendar.className = "local-date-picker";
  calendar.setAttribute("aria-label", "Открыть календарь");
  date.tabIndex = -1;
  date.setAttribute("aria-hidden", "true");
  date.classList.add("local-date-native");
  date.before(wrapper);
  wrapper.append(text, date, calendar);

  const sync = () => {
    text.value = date.value.split("-").reverse().join(".");
    text.setCustomValidity("");
  };
  // The transaction forms assign dates programmatically when resetting or loading drafts.
  Object.defineProperty(date, "value", {
    configurable: true,
    get() { return nativeValue.get.call(date); },
    set(value) {
      nativeValue.set.call(date, value);
      sync();
    }
  });
  text.addEventListener("input", () => {
    const raw = text.value.trim();
    const parts = /^(\d{2})\.?(\d{2})\.?(\d{4})$/.exec(raw);
    nativeValue.set.call(date, parts ? parts.slice(1).reverse().join("-") : "");
    text.setCustomValidity(raw && (!date.value || !date.validity.valid) ? "Введите дату в формате ДД.ММ.ГГГГ." : "");
  });
  text.addEventListener("change", () => {
    if (!text.validity.valid) return;
    sync();
    date.dispatchEvent(new Event("change", {bubbles: true}));
  });
  date.addEventListener("input", sync);
  date.addEventListener("change", sync);
  date.addEventListener("invalid", event => {
    event.preventDefault();
    text.setCustomValidity("Проверьте дату.");
    text.reportValidity();
  });
  date.form?.addEventListener("reset", () => queueMicrotask(sync));
  calendar.addEventListener("click", () => date.showPicker());
  sync();
}

document.addEventListener("DOMContentLoaded", () => {
  if (localStorage.getItem("budget.language") !== "ru" || !HTMLInputElement.prototype.showPicker) return;
  const dates = 'input[type="date"]';
  document.querySelectorAll(dates).forEach(localizeDateInput);
  new MutationObserver(records => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (!(node instanceof Element) || !node.isConnected) continue;
        if (node.matches(dates)) localizeDateInput(node);
        node.querySelectorAll(dates).forEach(localizeDateInput);
      }
    }
  }).observe(document.body, {childList: true, subtree: true});
});
