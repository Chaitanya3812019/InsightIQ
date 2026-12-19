/* InsightIQ shared browser helpers: window.IQ */
(function () {
  "use strict";

  var csrf = document.querySelector('meta[name="csrf-token"]').content;
  var currency = document.body.dataset.currency || "";

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined && text !== null) { node.textContent = text; }
    return node;
  }

  function money(value) {
    if (value === null || value === undefined) { return "-"; }
    return currency + " " + Number(value).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  }

  function number(value) {
    if (value === null || value === undefined) { return "-"; }
    return Number(value).toLocaleString("en-IN");
  }

  function percent(value) {
    return value === null || value === undefined ? "-" : value + "%";
  }

  /* fetch() wrapper: sends the CSRF header on POST, turns server errors into Error objects */
  function request(url, body) {
    var options = { headers: { "X-CSRF-Token": csrf } };
    if (body !== undefined) {
      options.method = "POST";
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return fetch(url, options).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) { throw new Error(data.error || "Request failed."); }
        return data;
      });
    });
  }

  function addKpiCard(container, label, value, sub, subClass, colClass) {
    var col = make("div", colClass || "col-6 col-xl-3");
    var card = make("div", "kpi-card");
    card.appendChild(make("div", "kpi-label", label));
    card.appendChild(make("div", "kpi-value", value));
    if (sub) { card.appendChild(make("div", "kpi-sub " + (subClass || ""), sub)); }
    col.appendChild(card);
    container.appendChild(col);
  }

  
  /* Plotly chart renderer with automatic theme support */
  function plot(holder, figure) {
    var dark = document.documentElement.getAttribute("data-theme") === "dark";

    var layout = JSON.parse(JSON.stringify(figure.layout || {}));

    var textColor = dark ? "#e5e7eb" : "#374151";
    var gridColor = dark ? "#374151" : "#e5e7eb";
    var background = dark ? "#1f2937" : "#ffffff";

    layout.paper_bgcolor = background;
    layout.plot_bgcolor = background;
    layout.font = Object.assign({}, layout.font || {}, {
      color: textColor
    });

    layout.xaxis = Object.assign({}, layout.xaxis || {}, {
      color: textColor,
      gridcolor: gridColor,
      zerolinecolor: gridColor
    });

    layout.yaxis = Object.assign({}, layout.yaxis || {}, {
      color: textColor,
      gridcolor: gridColor,
      zerolinecolor: gridColor
    });

    layout.legend = Object.assign({}, layout.legend || {}, {
      font: Object.assign({}, (layout.legend || {}).font || {}, {
        color: textColor
      })
    });

    layout.hoverlabel = Object.assign({}, layout.hoverlabel || {}, {
      bgcolor: dark ? "#374151" : "#ffffff",
      font: { color: dark ? "#ffffff" : "#111827" }
    });
    holder._iqFigure = figure;
    Plotly.react(
      holder,
      figure.data,
      layout,
      { responsive: true, displaylogo: false }
    )
document.addEventListener("iq-theme-change", function () {
    var dark = document.documentElement.getAttribute("data-theme") === "dark";

    var background = dark ? "#1f2937" : "#ffffff";
    var textColor = dark ? "#e5e7eb" : "#374151";
    var gridColor = dark ? "#374151" : "#e5e7eb";

    document.querySelectorAll(".js-plotly-plot").forEach(function (holder) {
        if (!holder._fullLayout) return;

        Plotly.relayout(holder, {
            paper_bgcolor: background,
            plot_bgcolor: background,
            "font.color": textColor,
            "xaxis.color": textColor,
            "yaxis.color": textColor,
            "xaxis.gridcolor": gridColor,
            "yaxis.gridcolor": gridColor,
            "xaxis.zerolinecolor": gridColor,
            "yaxis.zerolinecolor": gridColor
        });
    });
});;
  }


  /* ---- upload page: drag & drop + file name + client-side checks ---- */
  var zone = document.querySelector("[data-dropzone]");
  if (zone) {
    var input = zone.querySelector("input[type=file]");
    var label = zone.querySelector("[data-file-label]");
    var button = document.querySelector("[data-upload-submit]");
    var maxMb = Number(zone.dataset.maxMb || 10);
    var showFile = function () {
      var file = input.files[0];
      if (!file) { label.textContent = "No file chosen"; return; }
      var ext = file.name.split(".").pop().toLowerCase();
      var sizeMb = (file.size / 1048576).toFixed(2);
      if (["csv", "xlsx"].indexOf(ext) === -1) {
        label.textContent = "Not allowed: only .csv and .xlsx files.";
        input.value = "";
      } else if (file.size > maxMb * 1048576) {
        label.textContent = "Too large (" + sizeMb + " MB). Maximum is " + maxMb + " MB.";
        input.value = "";
      } else {
        label.textContent = file.name + " (" + sizeMb + " MB)";
      }
    };
    input.addEventListener("change", showFile);
    ["dragenter", "dragover"].forEach(function (name) {
      zone.addEventListener(name, function (e) { e.preventDefault(); zone.classList.add("drag"); });
    });
    ["dragleave", "drop"].forEach(function (name) {
      zone.addEventListener(name, function (e) { e.preventDefault(); zone.classList.remove("drag"); });
    });
    zone.addEventListener("drop", function (e) {
      if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; showFile(); }
    });
    zone.closest("form").addEventListener("submit", function () {
      if (button) { button.disabled = true; button.textContent = "Uploading..."; }
    });
  }

  /* ---- generic: disable a button after click to prevent double submits ---- */
  document.querySelectorAll("form[data-busy-text]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector("button");
      if (btn) { btn.disabled = true; btn.textContent = form.dataset.busyText; }
    });
  });

  window.IQ = { make: make, money: money, number: number, percent: percent,
                request: request, addKpiCard: addKpiCard, plot: plot };
})();


/* =========================================================
   InsightIQ Theme Manager
   ========================================================= */

(function () {
  "use strict";

  var STORAGE_KEY = "insightiq-theme";
  var choices = document.querySelectorAll("[data-theme-choice]");

  function applyTheme(theme) {
    var selectedTheme = theme;

    if (theme === "system") {
      selectedTheme = window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
    }

    document.documentElement.setAttribute("data-theme", selectedTheme);
    document.dispatchEvent(new Event("iq-theme-change"));
    document.dispatchEvent(new Event("iq-theme-change"));
    /* Re-render existing charts whenever the theme changes */
document.addEventListener("iq-theme-change", function () {
  document.querySelectorAll(".js-plotly-plot").forEach(function (holder) {
    if (holder._iqFigure) {
      plot(holder, holder._iqFigure);
    }
  });
});
    localStorage.setItem(STORAGE_KEY, theme);
  }

  var savedTheme = localStorage.getItem(STORAGE_KEY) || "light";
  applyTheme(savedTheme);

  choices.forEach(function (button) {
    button.addEventListener("click", function () {
      applyTheme(button.dataset.themeChoice);
    });
  });

  var systemPreference = window.matchMedia("(prefers-color-scheme: dark)");

  systemPreference.addEventListener("change", function () {
    if (localStorage.getItem(STORAGE_KEY) === "system") {
      applyTheme("system");
    }
  });
})();

