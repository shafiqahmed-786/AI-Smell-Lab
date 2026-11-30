/** Inline script executed before first paint: applies the saved theme (default: light) with no flash. */
export const THEME_STORAGE_KEY = "asl-theme";
export const themeScript = `(function(){try{var t=localStorage.getItem("${THEME_STORAGE_KEY}");var d=t==="dark"||(t==="system"&&window.matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;r.dataset.theme=d?"dark":"light";r.style.colorScheme=d?"dark":"light"}catch(e){document.documentElement.dataset.theme="light"}})();`;
