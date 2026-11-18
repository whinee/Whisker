/**
 * Decides whether a renderer-requested <webview> may attach.
 * A webview is allowed only when its partition belongs to a registered comms or music
 * service and its src shares the origin of that service's registered URL.
 *
 * @param {object} webPreferences Preferences from the will-attach-webview event.
 * @param {object} params Attach parameters from the will-attach-webview event (src).
 * @param {Array<{partition: string, url: string}>} services Registered service definitions.
 * @returns {boolean}
 */
function isAllowedWebview(webPreferences, params, services) {
  const partition = webPreferences && webPreferences.partition;
  const svc = services.find((s) => s.partition === partition);
  if (!svc) return false;
  try {
    return new URL(params && params.src).origin === new URL(svc.url).origin;
  } catch (_) {
    return false;
  }
}

module.exports = { isAllowedWebview };
