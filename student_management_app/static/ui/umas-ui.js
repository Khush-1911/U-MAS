/* U-MAS shared UI enhancements (accessibility + responsive helpers).
   Loaded with `defer` from includes/tailwind_head.html on every page.
   Pure progressive enhancement: nothing here changes form data or URLs. */
(function () {
  "use strict";

  function humanize(s) {
    return (s || "").replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim()
      .replace(/^./, function (c) { return c.toUpperCase(); });
  }

  /* 1. Material icon ligatures are decorative: hide them from screen readers
        and give icon-only links/buttons an accessible name. */
  function labelIconControls(root) {
    root.querySelectorAll(".material-symbols-outlined").forEach(function (icon) {
      icon.setAttribute("aria-hidden", "true");
    });
    root.querySelectorAll("a, button").forEach(function (el) {
      if (el.hasAttribute("aria-label") || el.hasAttribute("aria-labelledby")) return;
      var clone = el.cloneNode(true);
      clone.querySelectorAll(".material-symbols-outlined").forEach(function (i) { i.remove(); });
      if (clone.textContent.trim()) return;
      var icon = el.querySelector(".material-symbols-outlined");
      var name = el.getAttribute("title") || (icon && humanize(icon.textContent));
      if (name) el.setAttribute("aria-label", name);
    });
  }

  /* 2. Form controls without a label get one from placeholder / name. */
  function labelFormControls(root) {
    root.querySelectorAll("input, select, textarea").forEach(function (el) {
      var type = (el.getAttribute("type") || "").toLowerCase();
      if (type === "hidden" || type === "submit" || type === "button") return;
      if (el.hasAttribute("aria-label") || el.hasAttribute("aria-labelledby")) return;
      if (el.closest("label")) return;
      if (el.id) {
        try {
          if (document.querySelector('label[for="' + CSS.escape(el.id) + '"]')) return;
        } catch (e) { /* CSS.escape unsupported */ }
      }
      var name = el.getAttribute("placeholder") || el.getAttribute("title") || humanize(el.getAttribute("name"));
      if (name) el.setAttribute("aria-label", name);
    });
    /* mark required controls for assistive tech */
    root.querySelectorAll("[required]").forEach(function (el) { el.setAttribute("aria-required", "true"); });
  }

  /* 3. Tables scroll horizontally on small screens and are keyboard-scrollable. */
  function makeTablesScrollable(root) {
    root.querySelectorAll("main table, .umas-content table").forEach(function (table) {
      var parent = table.parentElement;
      var scroller = table.closest(".overflow-x-auto, .overflow-auto, .umas-table-scroll, .table-responsive");
      if (!scroller) {
        scroller = document.createElement("div");
        scroller.className = "umas-table-scroll";
        parent.insertBefore(scroller, table);
        scroller.appendChild(table);
      }
      if (!scroller.hasAttribute("tabindex")) scroller.setAttribute("tabindex", "0");
      if (!scroller.hasAttribute("role")) scroller.setAttribute("role", "region");
      if (!scroller.hasAttribute("aria-label")) {
        var cap = table.querySelector("caption");
        var heading = null;
        var section = table.closest("section, .rounded-2xl, .rounded-3xl");
        if (section) heading = section.querySelector("h1, h2, h3, h4");
        scroller.setAttribute("aria-label", (cap && cap.textContent.trim()) || (heading && heading.textContent.trim()) || "Data table");
      }
      table.querySelectorAll("thead th").forEach(function (th) {
        if (!th.hasAttribute("scope")) th.setAttribute("scope", "col");
      });
      /* On phones each row is shown as a labelled list item (umas-mobile.css):
         copy the column header text onto every cell as data-label. */
      if (!table.classList.contains("umas-no-stack")) {
        var heads = Array.prototype.map.call(table.querySelectorAll("thead th"), function (th) {
          return th.textContent.replace(/\s+/g, " ").trim();
        });
        if (heads.length) {
          table.classList.add("umas-stack");
          table.querySelectorAll("tbody tr").forEach(function (tr) {
            var col = 0;
            Array.prototype.forEach.call(tr.children, function (td) {
              if (!td.hasAttribute("colspan") && heads[col] !== undefined && td.getAttribute("data-label") !== heads[col]) {
                td.setAttribute("data-label", heads[col]);
              }
              col += parseInt(td.getAttribute("colspan") || "1", 10);
            });
          });
        }
      }
    });
  }

  /* 4. Responsive sidebar: aria-expanded, focus management, no off-screen tabbing. */
  function enhanceSidebar() {
    var sidebar = document.getElementById("mobileSidebar");
    if (!sidebar) return;
    var toggles = document.querySelectorAll('[onclick*="openMobileSidebar"]');
    var mq = window.matchMedia("(max-width: 767px)");
    var lastFocus = null;

    toggles.forEach(function (t) {
      t.setAttribute("aria-controls", "mobileSidebar");
      t.setAttribute("aria-expanded", "false");
    });

    function isOpen() { return !sidebar.classList.contains("-translate-x-full"); }
    function sync() {
      var hidden = mq.matches && !isOpen();
      if (hidden) sidebar.setAttribute("inert", ""); else sidebar.removeAttribute("inert");
      sidebar.setAttribute("aria-hidden", hidden ? "true" : "false");
      toggles.forEach(function (t) { t.setAttribute("aria-expanded", mq.matches && isOpen() ? "true" : "false"); });
    }

    var origOpen = window.openMobileSidebar;
    var origClose = window.closeMobileSidebar;
    if (typeof origOpen === "function") {
      window.openMobileSidebar = function () {
        lastFocus = document.activeElement;
        origOpen.apply(this, arguments);
        sync();
        var first = sidebar.querySelector(".nav-link.is-active") || sidebar.querySelector("nav a, button");
        if (first) setTimeout(function () { first.focus(); }, 50);
      };
    }
    if (typeof origClose === "function") {
      window.closeMobileSidebar = function () {
        var wasOpen = isOpen();
        origClose.apply(this, arguments);
        sync();
        if (wasOpen && mq.matches && lastFocus && lastFocus.focus) lastFocus.focus();
      };
    }
    /* Close the drawer after choosing a destination on mobile */
    sidebar.querySelectorAll("a[href]").forEach(function (a) {
      a.addEventListener("click", function () { if (mq.matches && window.closeMobileSidebar) window.closeMobileSidebar(); });
    });
    /* Keep Tab focus inside the open drawer */
    sidebar.addEventListener("keydown", function (e) {
      if (e.key !== "Tab" || !mq.matches || !isOpen()) return;
      var items = Array.prototype.filter.call(sidebar.querySelectorAll("a[href], button"), function (el) { return el.offsetParent !== null; });
      if (!items.length) return;
      var first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
    if (mq.addEventListener) mq.addEventListener("change", sync); else if (mq.addListener) mq.addListener(sync);
    sync();
  }

  /* 5. Toggle-style filter tabs expose their pressed state */
  function syncFilterTabs() {
    document.querySelectorAll(".filter-tab").forEach(function (t) {
      t.setAttribute("aria-pressed", t.classList.contains("active") ? "true" : "false");
    });
  }
  document.addEventListener("click", function (e) {
    if (e.target.closest && e.target.closest(".filter-tab")) setTimeout(syncFilterTabs, 0);
  });

  function init() {
    var root = document;
    syncFilterTabs();
    labelIconControls(root);
    labelFormControls(root);
    makeTablesScrollable(root);
    enhanceSidebar();

    /* Re-apply to content added later (modals, AJAX-loaded lists) */
    if (window.MutationObserver) {
      var pending = false;
      new MutationObserver(function () {
        if (pending) return;
        pending = true;
        setTimeout(function () {
          pending = false;
          labelIconControls(root);
          labelFormControls(root);
          makeTablesScrollable(root);
        }, 150);
      }).observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
