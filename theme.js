(() => {
  const key = "forever-crm-theme";
  const root = document.documentElement;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  let toggle;

  function applyTheme(theme) {
    const dark = theme === "dark";
    root.dataset.theme = dark ? "dark" : "light";
    themeColor.content = dark ? "#101827" : "#0b2948";
    if (toggle) {
      toggle.setAttribute("aria-checked", String(dark));
      toggle.title = dark ? "Kunduzgi rejimga o‘tish" : "Tungi rejimga o‘tish";
    }
  }

  // Apply the saved choice before the first paint, including on the offline page.
  try {
    applyTheme(localStorage.getItem(key));
  } catch {
    applyTheme("light");
  }

  document.addEventListener("DOMContentLoaded", () => {
    toggle = document.getElementById("theme-switch");
    if (!toggle) return;
    applyTheme(root.dataset.theme);
    toggle.addEventListener("click", () => {
      applyTheme(root.dataset.theme === "dark" ? "light" : "dark");
      try {
        localStorage.setItem(key, root.dataset.theme);
      } catch {
        // The switch still works when storage is disabled.
      }
    });
  });

  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) applyTheme(event.newValue);
  });
})();
