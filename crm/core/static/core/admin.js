// The navbar Color Scheme select starts on its first option ("Light") when nothing was
// chosen yet, while the page is actually following the operating system (jazzmin's own
// script only restores a stored choice). Show what is in force.
(function () {
  document.addEventListener("DOMContentLoaded", function () {
    var select = document.getElementById("jazzmin-mode-select");
    if (!select) return;
    var stored = null;
    try {
      stored = localStorage.getItem("jazzmin-theme-mode");
    } catch (e) {
      /* private mode: the default below is still right */
    }
    select.value = stored || "auto";
  });
})();

// Phones: the sidebar starts closed. The server renders <body class="sidebar-open"> and
// AdminLTE closes the menu from window.innerWidth, which a phone grows when it zooms out of a
// page that is too wide, so the menu could open over the content. The media query follows the
// layout width (the breakpoint is AdminLTE's own). AdminLTE's listeners run first: it
// registered them earlier, and it re-checks on every resize, so this does too. core/admin.css
// keeps the menu hidden until body.mf-sidebar-ready is set here.
(function () {
  var phone = window.matchMedia("(max-width: 991.98px)");
  function closeOnPhone() {
    if (!phone.matches) return;
    document.body.classList.remove("sidebar-open");
    document.body.classList.add("sidebar-collapse");
  }
  document.addEventListener("DOMContentLoaded", function () {
    closeOnPhone();
    document.body.classList.add("mf-sidebar-ready");
    window.addEventListener("resize", closeOnPhone);
  });
})();

// Phones below 576px: wide tables become one card per row (core/admin.css, .mf-cards). Each
// body cell gets its column's header text as data-label, which the stylesheet shows as the
// line's label; a cell under an empty header (the action checkbox, an inline's hidden id) or
// spanning several columns (an empty-list message, "Add another") gets none. Rows that
// "Add another" creates later are copies of the inline's template row, labelled here too.
// Explicit table roles keep the rows and cells announced as a table once the stylesheet
// has turned them into blocks (some browsers drop the implicit ones).
(function () {
  var TABLES = "#result_list, .inline-group .tabular table, .funnel-recent table";
  var ROLES = { THEAD: "rowgroup", TBODY: "rowgroup", TR: "row", TD: "cell" };

  function columnLabels(table) {
    var row = table.tHead && table.tHead.rows[0];
    if (!row) return [];
    return Array.prototype.reduce.call(
      row.cells,
      function (labels, th) {
        var text = th.textContent.replace(/\s+/g, " ").trim();
        var span = [];
        for (var i = 0; i < th.colSpan; i++) span.push(text);
        return labels.concat(span);
      },
      []
    );
  }

  function setRole(el) {
    var role = el.tagName === "TH" ? (el.closest("thead") ? "columnheader" : "rowheader") : ROLES[el.tagName];
    if (role && !el.hasAttribute("role")) el.setAttribute("role", role);
  }

  function makeCards(table) {
    var labels = columnLabels(table);
    if (!labels.length) return;
    if (!table.hasAttribute("role")) table.setAttribute("role", "table");
    table.querySelectorAll(":scope > thead, :scope > tbody, :scope > * > tr, :scope > * > tr > *").forEach(setRole);
    Array.prototype.forEach.call(table.tBodies, function (tbody) {
      Array.prototype.forEach.call(tbody.rows, function (row) {
        Array.prototype.reduce.call(
          row.cells,
          function (column, cell) {
            var label = cell.colSpan === 1 ? labels[column] : "";
            if (label) cell.setAttribute("data-label", label);
            return column + cell.colSpan;
          },
          0
        );
      });
    });
    table.classList.add("mf-cards");
  }

  // A checkbox is 20px; a tap elsewhere in its cell (the card line, the "select all" button)
  // toggles it, as a label would. Only when the cell holds that one control and nothing else
  // the tap could have meant.
  var cards = window.matchMedia("(max-width: 575.98px)");
  function toggleFromCell(event) {
    if (!cards.matches || event.target.closest("a, button, input, select, textarea, label")) return;
    var cell = event.target.closest(".mf-cards td, .mf-cards th");
    if (!cell) return;
    var controls = cell.querySelectorAll("a, button, select, textarea, input:not([type='hidden'])");
    var box = controls[0];
    if (controls.length !== 1 || box.type !== "checkbox" || box.disabled) return;
    box.click();
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(TABLES).forEach(makeCards);
    document.addEventListener("click", toggleFromCell);
  });
})();

// Stacked inlines (the product's sections): jazzmin renders each field's label with
// for="id_<field>" instead of the inline form's own id (id_sections-0-approved), so the label
// pointed at nothing. A tap on «Утверждён» did not reach its checkbox, and screen readers
// heard no name for the field. Each label is pointed at its field in the same form group. The
// "Add another" template gets the __prefix__ id, which Django's inlines.js renumbers in "for"
// attributes as well.
(function () {
  function relabel(label) {
    var group = label.closest(".form-group");
    var current = document.getElementById(label.htmlFor);
    if (!group || (current && group.contains(current))) return;
    var field = label.htmlFor.replace(/^id_/, "");
    if (!/^\w+$/.test(field)) return;
    var control = group.querySelector("[id$='-" + field + "']:is(input, select, textarea)");
    if (control) label.htmlFor = control.id;
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".inline-group[data-inline-type='stacked'] .form-group label[for]").forEach(relabel);
  });
})();
