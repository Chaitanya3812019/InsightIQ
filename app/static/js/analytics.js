/* Analytics page: KPI cards, Plotly charts, filters, EDA tab, snapshot. */
(function () {
  "use strict";
  var app = document.getElementById("app");
  var datasetId = app.dataset.datasetId;
  var edaLoaded = false;
  var CHARTS = ["revenue_trend", "revenue_vs_profit", "top_products", "category_share", "region_revenue"];

  function $(id) { return document.getElementById(id); }

  function showStatus(message, kind) {
    var box = $("status");
    box.className = "alert alert-" + (kind || "info");
    box.textContent = message;
  }
  function hideStatus() { $("status").className = "alert d-none"; }

  function getFilters() {
    return { start: $("f-start").value, end: $("f-end").value,
             category: $("f-category").value, region: $("f-region").value };
  }
  function queryString(filters) {
    var parts = [];
    Object.keys(filters).forEach(function (key) {
      if (filters[key]) { parts.push(key + "=" + encodeURIComponent(filters[key])); }
    });
    return parts.length ? "?" + parts.join("&") : "";
  }

  function renderKpis(k) {
    var box = $("kpi-cards");
    box.textContent = "";
    IQ.addKpiCard(box, "Total revenue", IQ.money(k.total_revenue),
                  k.date_start ? k.date_start + " to " + k.date_end : "");
    IQ.addKpiCard(box, "Total profit", IQ.money(k.total_profit),
                  k.profit_margin_pct === null ? "" : "Margin " + k.profit_margin_pct + "%");
    IQ.addKpiCard(box, "Total orders", IQ.number(k.total_orders),
                  k.total_units === null ? "" : IQ.number(k.total_units) + " units sold");
    IQ.addKpiCard(box, "Average order value", IQ.money(k.average_order_value),
                  k.unique_customers === null ? "" : IQ.number(k.unique_customers) + " customers");
    var g = k.mom_growth_pct;
    IQ.addKpiCard(box, "Sales growth (MoM)", g === null ? "-" : (g > 0 ? "+" : "") + g + "%",
                  k.latest_month ? "Latest month: " + k.latest_month : "",
                  g === null ? "" : (g >= 0 ? "kpi-up" : "kpi-down"));
    IQ.addKpiCard(box, "Growth since first month", IQ.percent(k.overall_growth_pct), "");
    IQ.addKpiCard(box, "Best month", k.best_month ? k.best_month.month : "-",
                  k.best_month ? IQ.money(k.best_month.revenue) : "");
    IQ.addKpiCard(box, "Weakest month", k.worst_month ? k.worst_month.month : "-",
                  k.worst_month ? IQ.money(k.worst_month.revenue) : "");
  }

  function drawChart(name, figure) {
    var holder = $("chart-" + name);
    var wrapper = holder.closest(".col-12, .col-lg-6");
    if (!figure) { if (wrapper) { wrapper.classList.add("d-none"); } return; }
    if (wrapper) { wrapper.classList.remove("d-none"); }
    IQ.plot(holder, figure);
  }

  function renderProducts(products) {
    var table = $("products-table");
    table.textContent = "";
    var head = IQ.make("tr");
    ["Product", "Revenue", "Share", "Units", "Profit"].forEach(function (t) { head.appendChild(IQ.make("th", null, t)); });
    table.appendChild(IQ.make("thead")).appendChild(head);
    var body = IQ.make("tbody");
    products.forEach(function (p) {
      var row = IQ.make("tr");
      row.appendChild(IQ.make("td", null, p.name));
      row.appendChild(IQ.make("td", null, IQ.money(p.revenue)));
      row.appendChild(IQ.make("td", null, IQ.percent(p.share_pct)));
      row.appendChild(IQ.make("td", null, p.units === undefined ? "-" : IQ.number(p.units)));
      row.appendChild(IQ.make("td", null, p.profit === undefined ? "-" : IQ.money(p.profit)));
      body.appendChild(row);
    });
    table.appendChild(body);
  }

  function loadDashboard() {
    showStatus("Loading...", "info");
    IQ.request("/api/datasets/" + datasetId + "/dashboard" + queryString(getFilters()))
      .then(function (data) {
        hideStatus();
        renderKpis(data.kpis);
        $("empty-msg").classList.toggle("d-none", data.rows > 0);
        CHARTS.forEach(function (name) { drawChart(name, data.charts[name]); });
        renderProducts(data.kpis.top_products);
      })
      .catch(function (error) { showStatus(error.message, "danger"); });
  }

  function renderEda(payload) {
    var eda = payload.eda;
    $("eda-note").textContent = eda.rows + " rows and " + eda.columns +
      " columns in the cleaned dataset. Outliers use the 1.5 x IQR rule.";
    var table = $("eda-numeric");
    table.textContent = "";
    var keys = ["column", "count", "mean", "median", "mode", "std", "min", "q1", "q3", "max", "outliers"];
    var head = IQ.make("tr");
    keys.forEach(function (key) { head.appendChild(IQ.make("th", null, key)); });
    table.appendChild(IQ.make("thead")).appendChild(head);
    var body = IQ.make("tbody");
    eda.numeric.forEach(function (row) {
      var tr = IQ.make("tr");
      keys.forEach(function (key) { tr.appendChild(IQ.make("td", null, row[key] === null ? "-" : String(row[key]))); });
      body.appendChild(tr);
    });
    table.appendChild(body);

    var holder = $("eda-categorical");
    holder.textContent = "";
    eda.categorical.forEach(function (col) {
      var cell = IQ.make("div", "col-md-4");
      cell.appendChild(IQ.make("div", "fw-semibold", col.column + " (" + col.unique + " unique)"));
      var list = IQ.make("ul", "small mb-0");
      col.top.forEach(function (item) { list.appendChild(IQ.make("li", null, item.value + ": " + item.count)); });
      cell.appendChild(list);
      holder.appendChild(cell);
    });

    $("eda-loading").classList.add("d-none");
    $("eda-content").classList.remove("d-none");
    ["correlation", "histogram"].forEach(function (name) {
      var figure = payload.charts[name];
      var node = $("chart-" + name);
      if (figure) { IQ.plot(node, figure); } else { node.textContent = "Not enough data for this chart."; }
    });
  }

  function loadEda() {
    if (edaLoaded) { return; }
    edaLoaded = true;
    IQ.request("/api/datasets/" + datasetId + "/eda").then(renderEda)
      .catch(function (error) { $("eda-loading").textContent = error.message; });
  }

  $("apply-btn").addEventListener("click", loadDashboard);
  $("reset-btn").addEventListener("click", function () {
    $("f-start").value = $("f-start").min;
    $("f-end").value = $("f-end").max;
    $("f-category").value = "";
    $("f-region").value = "";
    loadDashboard();
  });
  $("eda-tab-btn").addEventListener("shown.bs.tab", loadEda);
  $("snapshot-btn").addEventListener("click", function () {
    IQ.request("/api/datasets/" + datasetId + "/snapshot", getFilters())
      .then(function (data) { showStatus(data.message, "success"); })
      .catch(function (error) { showStatus(error.message, "danger"); });
  });
  loadDashboard();
})();
