// Soteria Forge core: the page side of a lesson (ForgeHostBridge.cs).
//
// - Unload: the game keeps the page holding the statements it has not delivered plus
//   `terminated`. On `pagehide` they go in one fetch with keepalive, which the browser
//   finishes after the page is gone. Same statement ids as the game's own copies, so a
//   repeat is a no-op on the server.
// - Relaunch: the host page may post {type: 'forge:relaunch', url} with a fresh launch of
//   the same lesson; the game takes it and starts a new session without a reload. Only
//   messages from the parent window are read. The game announces it supports this with
//   {type: 'forge:ready', payload: {relaunch: true}}.
mergeInto(LibraryManager.library, {
  ForgeLessonListen: function () {
    var f = (window.__forgeLesson = window.__forgeLesson || {});
    if (f.listening) return;
    f.listening = true;
    window.addEventListener('pagehide', function () {
      var u = window.__forgeLesson;
      if (!u || !u.batch) return;
      try {
        var headers = Object.assign({ 'Content-Type': 'application/json' }, u.headers || {});
        fetch(u.url, { method: 'POST', keepalive: true, headers: headers, body: u.batch });
      } catch (e) {}
      u.batch = null;
    });
    window.addEventListener('message', function (ev) {
      if (ev.source !== window.parent || window.parent === window) return;
      var d = ev.data;
      if (d && d.type === 'forge:relaunch' && typeof d.url === 'string') window.__forgeLesson.relaunch = d.url;
    });
    try {
      if (window.parent && window.parent !== window)
        window.parent.postMessage({ type: 'forge:ready', payload: { relaunch: true } }, '*');
    } catch (e) {}
  },

  ForgeLessonArmUnload: function (urlPtr, headersPtr, batchPtr) {
    var f = (window.__forgeLesson = window.__forgeLesson || {});
    f.url = UTF8ToString(urlPtr);
    try { f.headers = JSON.parse(UTF8ToString(headersPtr)); } catch (e) { f.headers = {}; }
    var batch = UTF8ToString(batchPtr);
    f.batch = batch.length ? batch : null;
  },

  ForgeLessonTakeRelaunch: function () {
    var f = window.__forgeLesson;
    var url = f && f.relaunch;
    if (!url) return null;
    f.relaunch = null;
    var size = lengthBytesUTF8(url) + 1;
    var buffer = _malloc(size);
    stringToUTF8(url, buffer, size);
    return buffer;
  }
});
