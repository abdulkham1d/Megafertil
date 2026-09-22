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
