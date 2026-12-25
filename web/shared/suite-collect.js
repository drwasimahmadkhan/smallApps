// Loaded before the apps' logic.js files in a suite page. Each of those files sets window.SmallApp; here every one is kept
// under its slug in window.SmallApps instead of the next one replacing it.
(function () {
  'use strict';
  window.SmallApps = {};
  Object.defineProperty(window, 'SmallApp', { configurable: true, get: () => undefined, set: app => { window.SmallApps[app.meta.slug] = app; } });
})();
