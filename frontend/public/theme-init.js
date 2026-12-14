// Applies the saved colour theme before first paint, so there is no flash.
(function () {
  try {
    var pref = localStorage.getItem('ir-theme') || 'system'
    var dark = pref === 'dark' || (pref === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  } catch (e) { document.documentElement.dataset.theme = 'light' }
})()
