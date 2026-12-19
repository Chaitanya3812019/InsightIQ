/* Dashboard home: headline KPIs and two charts for the chosen dataset. */
(function () {
  "use strict";
  var panel = document.getElementById("home-panel");
  if (!panel) { return; }
  var id = panel.dataset.datasetId;
  var status = document.getElementById("home-status");

  IQ.request("/api/datasets/" + id + "/dashboard")
    .then(function (data) {
      var k = data.kpis;
      status.classList.add("d-none");
      var box = document.getElementById("home-kpis");
      box.textContent = "";
      IQ.addKpiCard(box, "Total revenue", IQ.money(k.total_revenue), k.date_start + " to " + k.date_end);
      IQ.addKpiCard(box, "Total profit", IQ.money(k.total_profit),
                    k.profit_margin_pct === null ? "" : "Margin " + k.profit_margin_pct + "%");
      IQ.addKpiCard(box, "Total orders", IQ.number(k.total_orders), "");
      var g = k.mom_growth_pct;
      IQ.addKpiCard(box, "Sales growth (MoM)", g === null ? "-" : (g > 0 ? "+" : "") + g + "%",
                    k.latest_month ? "Latest month: " + k.latest_month : "",
                    g === null ? "" : (g >= 0 ? "kpi-up" : "kpi-down"));
      if (data.charts.revenue_trend) { IQ.plot(document.getElementById("home-trend"), data.charts.revenue_trend); }
      if (data.charts.top_products) { IQ.plot(document.getElementById("home-products"), data.charts.top_products); }
    })
    .catch(function (error) { status.textContent = error.message; });
})();
