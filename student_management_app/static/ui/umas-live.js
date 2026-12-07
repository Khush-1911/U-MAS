/* U-MAS live dashboards.
 *
 * Each dashboard renders its numbers once on the server into
 *   <script id="umas-dashboard-stats" type="application/json"> (json_script)
 * and includes templates/includes/dashboard_live.html, which carries the
 * endpoint URL. This script then:
 *   - fills every [data-stat="key"] element from stats.kpis,
 *   - draws every <canvas data-chart="key"> from stats.charts (Chart.js 2.9),
 *     with a "View as table" fallback under each chart,
 *   - polls the endpoint every 30 s while the tab is visible and redraws,
 *   - fires a "umas:stats" event (detail = stats) for custom widgets.
 *
 * Palette: categorical order validated with the dataviz validator (light
 * surface, CVD-safe adjacent pairs). Colours below 3:1 contrast are always
 * paired with a legend, tooltips and the table view.
 */
(function () {
  "use strict";

  var POLL_MS = 30000;
  var CATEGORICAL = ["#3B2CE0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#9887ef", "#ec4647"];
  var SERIES = {
    "Present": "#008a17",
    "Absent": "#ec4647",
    "Approved leaves": "#f2a600",
    "Sessions taken": "#3B2CE0",
    "Students": "#3B2CE0",
    "Staff": "#3B2CE0"
  };
  var INK = "#46464F", GRID = "rgba(70,70,79,0.10)", SURFACE = "#FFFFFF";
  var MAX_SLICES = 8;

  var dataEl = document.getElementById("umas-dashboard-stats");
  if (!dataEl) return;
  var stats;
  try { stats = JSON.parse(dataEl.textContent); } catch (e) { return; }

  var statusEl = document.getElementById("umas-live");
  var endpoint = statusEl && statusEl.getAttribute("data-endpoint");
  var charts = {};
  var lastFetch = Date.now();
  var timer = null;

  function fmt(n) {
    if (typeof n !== "number") return n == null ? "" : String(n);
    return n.toLocaleString(undefined, { maximumFractionDigits: 1 });
  }

  /* ---------- KPIs ---------- */
  function applyKpis(kpis) {
    document.querySelectorAll("[data-stat]").forEach(function (el) {
      var key = el.getAttribute("data-stat");
      if (!(key in kpis)) return;
      var text = fmt(kpis[key]) + (el.getAttribute("data-suffix") || "");
      if (el.textContent.trim() !== text) {
        var first = el.hasAttribute("data-stat-ready");
        el.textContent = text;
        if (first) {
          el.classList.remove("umas-stat-updated");
          void el.offsetWidth; /* restart the highlight animation */
          el.classList.add("umas-stat-updated");
        }
      }
      el.setAttribute("data-stat-ready", "");
    });
    /* elements that only show when a KPI is non-zero (e.g. unread badges) */
    document.querySelectorAll("[data-stat-show]").forEach(function (el) {
      var v = kpis[el.getAttribute("data-stat-show")];
      if (v === undefined) return;
      el.hidden = !v;
    });
  }

  /* ---------- Charts ---------- */
  function foldSlices(labels, data) {
    if (labels.length <= MAX_SLICES) return { labels: labels, data: data };
    var rows = labels.map(function (l, i) { return { l: l, v: Number(data[i] || 0), i: i }; });
    var keep = rows.slice().sort(function (a, b) { return b.v - a.v; }).slice(0, MAX_SLICES - 1);
    keep.sort(function (a, b) { return a.i - b.i; });
    var kept = {};
    keep.forEach(function (r) { kept[r.i] = true; });
    var other = rows.reduce(function (s, r) { return kept[r.i] ? s : s + r.v; }, 0);
    return {
      labels: keep.map(function (r) { return r.l; }).concat(["Other"]),
      data: keep.map(function (r) { return r.v; }).concat([other])
    };
  }

  function isEmpty(spec) {
    if (!spec.labels.length) return true;
    return spec.datasets.every(function (ds) {
      return ds.data.every(function (v) { return !Number(v); });
    });
  }

  function buildConfig(spec) {
    var round = spec.type === "doughnut" || spec.type === "pie";
    var horizontal = spec.type === "horizontalBar";
    var labels = spec.labels.slice();
    var datasets;

    if (round) {
      var folded = foldSlices(labels, spec.datasets[0] ? spec.datasets[0].data : []);
      labels = folded.labels;
      datasets = [{
        label: spec.datasets[0] ? spec.datasets[0].label : "",
        data: folded.data,
        backgroundColor: labels.map(function (l, i) { return l === "Other" ? "#9A9AA6" : CATEGORICAL[i]; }),
        borderColor: SURFACE,
        borderWidth: 2,
        hoverBorderColor: SURFACE
      }];
    } else {
      datasets = spec.datasets.map(function (ds, i) {
        var color = spec.datasets.length > 1 ? (SERIES[ds.label] || CATEGORICAL[i]) : (SERIES[ds.label] || CATEGORICAL[0]);
        return {
          label: ds.label,
          data: ds.data.slice(),
          backgroundColor: color,
          hoverBackgroundColor: color,
          borderColor: SURFACE,
          borderWidth: spec.stacked ? { top: 2 } : 0,
          maxBarThickness: 28,
          categoryPercentage: 0.7,
          barPercentage: 0.9
        };
      });
    }

    var valueAxis = {
      stacked: !!spec.stacked,
      ticks: { beginAtZero: true, precision: 0, fontColor: INK, maxTicksLimit: 6 },
      gridLines: { color: GRID, zeroLineColor: GRID, drawBorder: false }
    };
    var catAxis = {
      stacked: !!spec.stacked,
      ticks: { fontColor: INK, autoSkip: true, maxRotation: 40, callback: function (v) { v = String(v); return v.length > 22 ? v.slice(0, 21) + "…" : v; } },
      gridLines: { display: false, drawBorder: false }
    };

    var options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 400 },
      legend: {
        display: round || datasets.length > 1,
        position: "bottom",
        labels: { usePointStyle: true, padding: 16, fontColor: INK, boxWidth: 8 }
      },
      tooltips: { mode: round ? "nearest" : "index", intersect: round, backgroundColor: "#1B1B21", titleFontStyle: "600", xPadding: 10, yPadding: 8, cornerRadius: 8 },
      hover: { mode: round ? "nearest" : "index", intersect: round }
    };
    if (round) {
      options.cutoutPercentage = spec.type === "doughnut" ? 62 : 0;
    } else {
      options.scales = horizontal ? { xAxes: [valueAxis], yAxes: [catAxis] } : { xAxes: [catAxis], yAxes: [valueAxis] };
    }
    return { type: spec.type, data: { labels: labels, datasets: datasets }, options: options };
  }

  function sameShape(chart, cfg) {
    return chart.config.type === cfg.type && chart.data.datasets.length === cfg.data.datasets.length;
  }

  function emptyNote(canvas) {
    var box = canvas.parentElement;
    var note = box.querySelector(".umas-chart-empty");
    if (!note) {
      note = document.createElement("p");
      note.className = "umas-chart-empty";
      note.textContent = canvas.getAttribute("data-empty") || "No data recorded yet.";
      box.appendChild(note);
    }
    return note;
  }

  function renderTable(canvas, spec) {
    var host = canvas.closest("[data-chart-card]") || canvas.parentElement.parentElement;
    var details = host.querySelector(":scope > details.umas-chart-table");
    if (!details) {
      details = document.createElement("details");
      details.className = "umas-chart-table";
      details.innerHTML = "<summary>View as table</summary><div class=\"umas-chart-table-body\"></div>";
      host.appendChild(details);
    }
    var table = document.createElement("table");
    table.className = "umas-no-stack";
    var cap = canvas.getAttribute("aria-label");
    if (cap) { var c = document.createElement("caption"); c.className = "sr-only"; c.textContent = cap; table.appendChild(c); }
    var thead = document.createElement("thead"), hr = document.createElement("tr");
    [""].concat(spec.datasets.map(function (d) { return d.label; })).forEach(function (h, i) {
      var th = document.createElement("th"); th.scope = "col"; th.textContent = i ? h : "Item"; hr.appendChild(th);
    });
    thead.appendChild(hr); table.appendChild(thead);
    var tbody = document.createElement("tbody");
    spec.labels.forEach(function (label, r) {
      var tr = document.createElement("tr");
      var th = document.createElement("th"); th.scope = "row"; th.textContent = label; tr.appendChild(th);
      spec.datasets.forEach(function (d) { var td = document.createElement("td"); td.textContent = fmt(Number(d.data[r] || 0)); tr.appendChild(td); });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    var body = details.querySelector(".umas-chart-table-body");
    body.innerHTML = "";
    body.appendChild(table);
    details.hidden = !spec.labels.length;
  }

  function applyCharts(specs) {
    if (typeof window.Chart !== "function") return;
    document.querySelectorAll("canvas[data-chart]").forEach(function (canvas) {
      var key = canvas.getAttribute("data-chart");
      var spec = specs[key];
      if (!spec) return;
      canvas.setAttribute("role", "img");
      var empty = isEmpty(spec);
      emptyNote(canvas).hidden = !empty;
      canvas.style.visibility = empty ? "hidden" : "";
      renderTable(canvas, spec);
      var cfg = buildConfig(spec);
      var chart = charts[key];
      if (chart && sameShape(chart, cfg)) {
        chart.data.labels = cfg.data.labels;
        cfg.data.datasets.forEach(function (ds, i) {
          chart.data.datasets[i].data = ds.data;
          chart.data.datasets[i].label = ds.label;
          chart.data.datasets[i].backgroundColor = ds.backgroundColor;
        });
        chart.update();
      } else {
        if (chart) chart.destroy();
        charts[key] = new window.Chart(canvas.getContext("2d"), cfg);
      }
    });
  }

  /* ---------- Status + polling ---------- */
  function setStatus(state, when) {
    if (!statusEl) return;
    var label = statusEl.querySelector("[data-live-label]");
    statusEl.setAttribute("data-state", state);
    if (!label) return;
    if (state === "error") { label.textContent = "Connection lost — retrying"; return; }
    var t = when ? new Date(when) : new Date();
    label.textContent = "Live · updated " + t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  function apply(next) {
    stats = next;
    applyKpis(stats.kpis || {});
    applyCharts(stats.charts || {});
    setStatus("ok", stats.generated_at);
    document.dispatchEvent(new CustomEvent("umas:stats", { detail: stats }));
  }

  function refresh() {
    if (!endpoint || !window.fetch) return;
    lastFetch = Date.now();
    var url = endpoint + (stats.scope ? (endpoint.indexOf("?") < 0 ? "?" : "&") + "scope=" + encodeURIComponent(stats.scope) : "");
    fetch(url, { credentials: "same-origin", headers: { "Accept": "application/json", "X-Requested-With": "XMLHttpRequest" }, cache: "no-store" })
      .then(function (r) {
        if (r.status === 401 || r.status === 403) { stop(); throw new Error("forbidden"); }
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(apply)
      .catch(function () { setStatus("error"); });
  }

  function start() {
    if (timer || !endpoint) return;
    timer = setInterval(function () { if (!document.hidden) refresh(); }, POLL_MS);
  }
  function stop() { if (timer) { clearInterval(timer); timer = null; } }

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && Date.now() - lastFetch > POLL_MS) refresh();
  });

  window.UMASLive = { refresh: refresh, current: function () { return stats; } };

  apply(stats);
  start();
})();
