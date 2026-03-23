/**
 * CamLaw AI Assistant — Gestion Dark/Light Mode
 */
function toggleTheme() {
  const html   = document.documentElement;
  const isDark = html.classList.contains('dark');
  if (isDark) {
    html.classList.remove('dark');
    localStorage.setItem('camlaw-theme', 'light');
  } else {
    html.classList.add('dark');
    localStorage.setItem('camlaw-theme', 'dark');
  }
}

// Appliquer le thème au chargement (anti-FOUC déjà en <head>)
(function () {
  const saved = localStorage.getItem('camlaw-theme');
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  const theme = saved || (prefersDark ? 'dark' : 'light');
  if (theme === 'dark') {
    document.documentElement.classList.add('dark');
  } else {
    document.documentElement.classList.remove('dark');
  }
})();
