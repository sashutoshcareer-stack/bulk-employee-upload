"use strict";

const root = document.documentElement;
const preference = matchMedia("(prefers-color-scheme: dark)");
let theme = preference.matches ? "dark" : "light";
try {
  theme = localStorage.getItem("theme") || theme;
} catch {
  /* Storage may be disabled. */
}
root.dataset.theme = theme;

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("theme");
  function refresh() {
    const dark = root.dataset.theme === "dark";
    button.title = dark ? "Switch to light theme" : "Switch to dark theme";
    button.setAttribute("aria-label", button.title);
    button.querySelector("use").setAttribute("href", dark ? "#i-sun" : "#i-moon");
  }
  button.onclick = () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      /* Keep the in-memory choice. */
    }
    refresh();
  };
  refresh();
});
