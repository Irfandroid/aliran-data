(function () {
  "use strict";

  var data = window.ALIRAN_DATA;
  if (!data) {
    document.getElementById("hero-meta").textContent = "Dashboard data is missing. Run the pipeline first.";
    return;
  }

  var gbp0 = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP", maximumFractionDigits: 0 });
  var gbp2 = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var intFmt = new Intl.NumberFormat("en-GB");

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function money(value) {
    var number = Number(value || 0);
    return Math.abs(number) >= 100000 ? gbp0.format(number) : gbp2.format(number);
  }

  function compactMoney(value) {
    var number = Number(value || 0);
    if (number >= 1000000) return "£" + (number / 1000000).toFixed(1) + "m";
    if (number >= 1000) return "£" + Math.round(number / 1000) + "k";
    return "£" + Math.round(number);
  }

  function integer(value) {
    return intFmt.format(Number(value || 0));
  }

  function monthLabel(ym) {
    var parts = ym.split("-");
    var names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return names[Number(parts[1]) - 1] + " " + parts[0].slice(2);
  }

  var kpis = data.kpis;
  var pipeline = data.pipeline;

  document.getElementById("hero-meta").textContent =
    integer(data.source.rows_extracted) + " source rows · " + data.source.date_min + " to " + data.source.date_max +
    " · " + pipeline.checks_passed + "/" + pipeline.checks_total + " checks passed · snapshot " + data.generated_at;

  var kpiItems = [
    { label: "Net revenue", value: money(kpis.net_revenue), sub: "gross minus returns" },
    { label: "Orders", value: integer(kpis.orders), sub: integer(kpis.line_items) + " sale lines" },
    { label: "Identified customers", value: integer(kpis.customers), sub: integer(kpis.countries) + " countries incl. guest" },
    { label: "Average order value", value: money(kpis.aov), sub: "net revenue / orders" },
    { label: "Return rate", value: Number(kpis.return_rate_pct).toFixed(2) + "%", sub: money(kpis.returns_value) + " returned" },
    { label: "Products", value: integer(kpis.products), sub: integer(pipeline.accounting.excluded_adjustment_rows) + " adjustment rows excluded" }
  ];
  var kpiGrid = document.getElementById("kpi-grid");
  kpiItems.forEach(function (item) {
    var card = el("dl", "kpi");
    card.appendChild(el("dt", "", item.label));
    var dd = el("dd", "", item.value);
    dd.appendChild(el("span", "kpi-sub", item.sub));
    card.appendChild(dd);
    kpiGrid.appendChild(card);
  });

  function renderRevenueChart(rows) {
    var width = 820, height = 320;
    var pad = { top: 22, right: 18, bottom: 42, left: 62 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;
    var values = rows.map(function (row) { return Number(row.net_revenue); });
    var maxValue = Math.max.apply(null, values);
    var step = maxValue > 1000000 ? 250000 : 100000;
    var top = Math.ceil(maxValue / step) * step;
    var ticks = [];
    for (var v = 0; v <= top; v += step) ticks.push(v);
    function x(index) { return rows.length === 1 ? pad.left + plotW / 2 : pad.left + (index / (rows.length - 1)) * plotW; }
    function y(value) { return pad.top + plotH - (value / top) * plotH; }

    var svgNS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Monthly net revenue from " + rows[0].year_month + " to " + rows[rows.length - 1].year_month + ". Peak " + money(maxValue) + ".");

    ticks.forEach(function (tick) {
      var line = document.createElementNS(svgNS, "line");
      line.setAttribute("x1", pad.left);
      line.setAttribute("x2", width - pad.right);
      line.setAttribute("y1", y(tick));
      line.setAttribute("y2", y(tick));
      line.setAttribute("stroke", "#D3D7D0");
      line.setAttribute("stroke-width", "1");
      line.setAttribute("stroke-dasharray", tick === 0 ? "" : "3 4");
      svg.appendChild(line);
      var label = document.createElementNS(svgNS, "text");
      label.setAttribute("x", pad.left - 10);
      label.setAttribute("y", y(tick) + 3.5);
      label.setAttribute("text-anchor", "end");
      label.textContent = compactMoney(tick);
      svg.appendChild(label);
    });

    var linePath = "";
    var areaPath = "";
    rows.forEach(function (row, index) {
      var px = x(index), py = y(Number(row.net_revenue));
      linePath += (index === 0 ? "M" : " L") + px.toFixed(1) + " " + py.toFixed(1);
      areaPath += (index === 0 ? "M" : " L") + px.toFixed(1) + " " + py.toFixed(1);
      if (index === rows.length - 1) {
        areaPath += " L" + px.toFixed(1) + " " + y(0).toFixed(1) + " L" + x(0).toFixed(1) + " " + y(0).toFixed(1) + " Z";
      }
    });

    var area = document.createElementNS(svgNS, "path");
    area.setAttribute("d", areaPath);
    area.setAttribute("fill", "rgba(180, 91, 60, 0.10)");
    svg.appendChild(area);
    var line = document.createElementNS(svgNS, "path");
    line.setAttribute("d", linePath);
    line.setAttribute("fill", "none");
    line.setAttribute("stroke", "#B45B3C");
    line.setAttribute("stroke-width", "2.5");
    line.setAttribute("stroke-linejoin", "round");
    svg.appendChild(line);

    rows.forEach(function (row, index) {
      var px = x(index), py = y(Number(row.net_revenue));
      var dot = document.createElementNS(svgNS, "circle");
      dot.setAttribute("cx", px);
      dot.setAttribute("cy", py);
      dot.setAttribute("r", "4");
      dot.setAttribute("fill", "#FFFDF8");
      dot.setAttribute("stroke", "#B45B3C");
      dot.setAttribute("stroke-width", "2");
      var title = document.createElementNS(svgNS, "title");
      title.textContent = monthLabel(row.year_month) + ": net " + money(row.net_revenue) + ", gross " + money(row.gross_sales) + ", orders " + integer(row.orders);
      dot.appendChild(title);
      svg.appendChild(dot);
      if (index % 2 === 0 || index === rows.length - 1) {
        var label = document.createElementNS(svgNS, "text");
        label.setAttribute("x", px);
        label.setAttribute("y", height - 16);
        label.setAttribute("text-anchor", "middle");
        label.textContent = monthLabel(row.year_month);
        svg.appendChild(label);
      }
    });

    var container = document.getElementById("revenue-chart");
    container.innerHTML = "";
    container.appendChild(svg);
    document.getElementById("month-count").textContent = rows.length + " months";

    var tbody = document.querySelector("#monthly-table tbody");
    rows.forEach(function (row) {
      var tr = document.createElement("tr");
      [
        monthLabel(row.year_month),
        money(row.gross_sales),
        money(row.returns_value),
        money(row.net_revenue),
        integer(row.orders),
        money(row.aov)
      ].forEach(function (value, index) {
        var td = el("td", index === 0 ? "" : "num", value);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  renderRevenueChart(data.monthly);

  var countryList = document.getElementById("country-list");
  var maxCountry = Math.max.apply(null, data.top_countries.map(function (row) { return Number(row.revenue); }));
  data.top_countries.forEach(function (row) {
    var li = el("li", "bar-item");
    var top = el("div", "bar-top");
    top.appendChild(el("span", "", row.country + " · " + integer(row.customers) + " customers"));
    top.appendChild(el("span", "", money(row.revenue) + " · " + Number(row.share_pct).toFixed(1) + "%"));
    li.appendChild(top);
    var track = el("div", "bar-track");
    var fill = el("div", "bar-fill");
    fill.style.width = Math.max(2, (Number(row.revenue) / maxCountry) * 100) + "%";
    track.appendChild(fill);
    li.appendChild(track);
    countryList.appendChild(li);
  });

  var productBody = document.querySelector("#product-table tbody");
  data.top_products.forEach(function (row, index) {
    var tr = document.createElement("tr");
    tr.appendChild(el("td", "num", String(index + 1)));
    tr.appendChild(el("td", "product-name", row.description || "(no description)"));
    tr.appendChild(el("td", "stock-code", row.stock_code));
    tr.appendChild(el("td", "num", money(row.net_revenue)));
    tr.appendChild(el("td", "num", money(row.gross_revenue)));
    tr.appendChild(el("td", "num", money(row.returns_value)));
    tr.appendChild(el("td", "num", integer(row.units)));
    productBody.appendChild(tr);
  });

  var rfmList = document.getElementById("rfm-list");
  var maxRfm = Math.max.apply(null, data.rfm.map(function (row) { return Number(row.revenue); }));
  data.rfm.forEach(function (row) {
    var item = el("div", "segment");
    item.appendChild(el("strong", "", row.segment));
    item.appendChild(el("span", "segment-meta", integer(row.customers) + " customers · " + Number(row.share_pct).toFixed(1) + "% revenue"));
    var track = el("div", "bar-track");
    var fill = el("div", "bar-fill");
    fill.style.width = Math.max(2, (Number(row.revenue) / maxRfm) * 100) + "%";
    track.appendChild(fill);
    item.appendChild(track);
    rfmList.appendChild(item);
  });

  function renderCohorts(cohorts) {
    var table = el("table", "cohort-table");
    var thead = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Cohort", "Size"].forEach(function (text) {
      var th = document.createElement("th");
      th.textContent = text;
      headRow.appendChild(th);
    });
    cohorts.months.forEach(function (month) {
      var th = document.createElement("th");
      th.className = "num";
      th.textContent = "M" + month;
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    table.appendChild(thead);
    var tbody = document.createElement("tbody");
    cohorts.rows.forEach(function (row) {
      var tr = document.createElement("tr");
      var cohortCell = document.createElement("th");
      cohortCell.scope = "row";
      cohortCell.textContent = monthLabel(row.cohort);
      tr.appendChild(cohortCell);
      tr.appendChild(el("td", "num", integer(row.size)));
      row.values.forEach(function (value, index) {
        var td = el("td", "cell");
        if (value === null) {
          td.classList.add("empty");
          td.textContent = "—";
        } else {
          var pct = Number(value);
          td.textContent = pct.toFixed(0) + "%";
          var alpha = Math.min(0.92, Math.max(0.08, pct / 100));
          td.style.background = "rgba(180, 91, 60, " + alpha.toFixed(2) + ")";
          td.style.color = pct > 55 ? "#FFFDF8" : "#171917";
          td.title = row.cohort + " cohort, month " + index + ": " + pct.toFixed(1) + "%";
        }
        if (index === 0) td.classList.add("m0");
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    var container = document.getElementById("cohort-table");
    container.innerHTML = "";
    container.appendChild(table);
  }

  renderCohorts(data.cohorts);

  document.getElementById("check-summary").textContent =
    pipeline.checks_passed + "/" + pipeline.checks_total + " passed";
  var checkList = document.getElementById("check-list");
  pipeline.checks.forEach(function (check) {
    var li = document.createElement("li");
    li.appendChild(el("span", "badge " + (check.passed ? "pass" : "fail"), check.passed ? "PASS" : "FAIL"));
    var middle = el("span");
    middle.appendChild(el("span", "check-name", check.name));
    middle.appendChild(el("span", "check-desc", check.description));
    li.appendChild(middle);
    li.appendChild(el("span", "check-violations", check.violations + " violations"));
    checkList.appendChild(li);
  });

  var tableList = document.getElementById("table-list");
  data.table_rows.forEach(function (row) {
    var li = document.createElement("li");
    li.appendChild(el("span", "table-name", row.table_name));
    li.appendChild(el("span", "row-count", integer(row.rows) + " rows"));
    tableList.appendChild(li);
  });

  document.getElementById("pipeline-meta").innerHTML =
    "Version " + pipeline.version + "<br>" +
    "Run time " + pipeline.duration_seconds + " s<br>" +
    "Snapshot " + data.generated_at + "<br>" +
    "Source rows " + integer(data.source.rows_extracted) + " · sales " + integer(pipeline.accounting.sales_rows) +
    " · returns " + integer(pipeline.accounting.return_rows);

  document.getElementById("source-line").textContent =
    "Source: " + data.source.citation + " " + data.source.page + " · Currency GBP · Snapshot " + data.generated_at;
  document.getElementById("footer-year").textContent = new Date().getFullYear();
})();
