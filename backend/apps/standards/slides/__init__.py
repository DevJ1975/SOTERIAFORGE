"""Classroom slide decks as single-SCO SCORM 1.2 packages, in the Soteria Forge brand.

`build_deck(spec, images)` returns the ZIP bytes of one module's deck: `imsmanifest.xml`,
a self-contained `index.html` (inline CSS and JS) and `assets/` (Inter, the Forge lockup
and the module's images). The deck finds the SCORM 1.2 API on a parent or opener window,
remembers the slide in `cmi.core.lesson_location`, and sets `cmi.core.lesson_status` to
`completed` when the last slide is reached. Without an LMS it still runs as a plain deck.

The ZIP is deterministic (fixed timestamps and order), so the same content gives the
same SHA-256 and a re-run of the seed command can tell that nothing changed.

`spec` keys: course, n, name, objective, osha, teach [str], images {teach index: [(file
name, caption)]}, hazard, discuss [str], real, next (title or None), closing.
"""

import io
import zipfile
from html import escape
from pathlib import Path

BRAND = Path(__file__).resolve().parent / "brand"
FONTS = ("inter-400.woff2", "inter-700.woff2")
LOGOS = ("forge-lockup-horizontal-on-dark.svg", "forge-lockup-horizontal-on-light.svg")
STAMP = (2026, 1, 1, 0, 0, 0)

# Brand colors (materials/soteria-forge-design-kit/tokens/tokens.css).
CHARCOAL = "#1B1E23"
EMBER = "#DC481B"
EMBER_ON_SOFT = "#B33A12"
EMBER_SOFT = "#FFF1EB"
CREAM = "#F6F3EC"
INK_2 = "#4B5563"
GOLD = "#FFC774"
LINE = "#E6E1D8"
WHITE = "#FFFFFF"

# Every text/background pair the deck uses, for the contrast test. Normal text needs 4.5:1;
# `large` pairs (at least 24 px, or 19 px bold) need 3:1 (WCAG 2.2 AA).
TEXT_PAIRS = [
    (CHARCOAL, CREAM, "normal"),
    (INK_2, CREAM, "normal"),
    (EMBER_ON_SOFT, CREAM, "normal"),
    (EMBER_ON_SOFT, EMBER_SOFT, "normal"),
    (CHARCOAL, WHITE, "normal"),
    (INK_2, WHITE, "normal"),
    (CREAM, CHARCOAL, "normal"),
    (GOLD, CHARCOAL, "normal"),
    (WHITE, EMBER, "large"),
    (EMBER, CHARCOAL, "large"),
]

WARNING_ICON = (
    '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 10v4.5"/><path d="M12 17.2v.1"/></svg>'
)
CHECK_ICON = (
    '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="m5 12.5 4.5 4.5L19 7.5"/></svg>'
)

CSS = """
@font-face{font-family:"Inter";font-weight:400;font-style:normal;font-display:swap;
  src:url("assets/fonts/inter-400.woff2") format("woff2")}
@font-face{font-family:"Inter";font-weight:700;font-style:normal;font-display:swap;
  src:url("assets/fonts/inter-700.woff2") format("woff2")}
:root{--charcoal:#1B1E23;--ember:#DC481B;--ember-text:#B33A12;--ember-soft:#FFF1EB;
  --cream:#F6F3EC;--ink-2:#4B5563;--gold:#FFC774;--line:#E6E1D8;--white:#FFFFFF;
  --focus:rgba(220,72,27,.45)}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{background:var(--charcoal);color:var(--charcoal);display:flex;flex-direction:column;
  font-family:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.35}
.skip{position:absolute;left:-9999px}
.skip:focus{left:8px;top:8px;z-index:9;background:var(--white);padding:8px 12px;
  color:var(--charcoal)}
.stage{flex:1;min-height:0;display:grid;place-items:center;padding:12px}
.deck{position:relative;width:min(100%,calc((100vh - 96px) * 16 / 9));aspect-ratio:16/9;
  container-type:inline-size}
.slide{position:absolute;inset:0;display:flex;flex-direction:column;overflow:auto;
  padding:4.5cqw 5.5cqw 3.5cqw;border-radius:16px;background:var(--cream);color:var(--charcoal);
  border:1px solid var(--line)}
.slide[hidden]{display:none}
.slide:focus{outline:none}
.slide--dark{background:var(--charcoal);color:var(--cream);border-color:#2E333C}
.kicker{margin:0 0 1.2cqw;font-size:max(13px,1.45cqw);font-weight:700;letter-spacing:.08em;
  text-transform:uppercase;color:var(--ember-text)}
.slide--dark .kicker{color:var(--gold)}
h1,h2{margin:0;font-weight:700;letter-spacing:-.01em}
h1{font-size:max(28px,5.2cqw);line-height:1.08}
h2{font-size:max(22px,3.4cqw);line-height:1.15}
.lead{font-size:max(17px,2.6cqw);margin:1.6cqw 0 0;max-width:62ch}
.body{font-size:max(16px,2.35cqw);margin:0}
.bar{width:7cqw;height:.55cqw;min-height:4px;background:var(--ember);border-radius:4px;
  margin:1.6cqw 0}
.content{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:center}
h2.big{font-size:max(24px,3.9cqw);max-width:30ch}
.foot{display:flex;align-items:center;justify-content:space-between;gap:2cqw;margin-top:2cqw;
  font-size:max(12px,1.25cqw);color:var(--ink-2)}
.slide--dark .foot{color:var(--cream)}
.foot img{height:max(22px,2.6cqw);width:auto;display:block}
.lockup{height:max(36px,5cqw);width:auto;display:block;margin-bottom:3cqw;align-self:flex-start}
.cite{display:inline-flex;align-items:center;gap:.6em;margin-top:2.4cqw;padding:.7cqw 1.4cqw;
  border-radius:999px;background:var(--ember-soft);color:var(--ember-text);font-weight:700;
  font-size:max(14px,1.7cqw);align-self:flex-start}
.rule{display:grid;grid-template-columns:1fr;gap:3cqw;align-items:center}
.rule--fig{grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr)}
.rule .body{font-size:max(18px,2.9cqw);line-height:1.3}
figure{margin:0;background:var(--white);border:1px solid var(--line);border-radius:12px;
  padding:.8cqw;display:flex;flex-direction:column;gap:.8cqw}
figure+figure{margin-top:1.2cqw}
figure img{display:block;width:100%;height:auto;max-height:24cqw;object-fit:contain;
  border-radius:8px}
.figs--one figure img{max-height:34cqw}
figcaption{font-size:max(13px,1.35cqw);color:var(--ink-2)}
.hazard{border-left:.8cqw solid var(--ember);padding-left:2.4cqw}
.icon{width:1.2em;height:1.2em;fill:none;stroke:currentColor;stroke-width:1.8;
  stroke-linecap:round;stroke-linejoin:round;flex:none}
ol.qs{margin:1.6cqw 0 0;padding-left:1.4em;font-size:max(17px,2.5cqw)}
ol.qs li{margin:0 0 1.4cqw;padding-left:.3em}
ol.qs li::marker{color:var(--ember-text);font-weight:700}
.flag{display:inline-flex;align-items:center;gap:.5em;margin-top:2.4cqw;padding:.8cqw 1.6cqw;
  border-radius:999px;background:var(--ember-soft);color:var(--ember-text);font-weight:700;
  font-size:max(14px,1.7cqw);align-self:flex-start}
.note{font-size:max(14px,1.6cqw);max-width:70ch;margin:2cqw 0 0;opacity:1}
.controls{display:flex;align-items:center;justify-content:center;gap:16px;padding:0 12px 14px;
  color:var(--cream);flex-wrap:wrap}
.btn{min-height:44px;min-width:44px;padding:0 20px;border-radius:12px;border:1px solid #3A3F48;
  background:#2E333C;color:var(--white);font:700 19px/1 "Inter",system-ui,sans-serif;cursor:pointer}
.btn--primary{background:var(--ember);border-color:var(--ember)}
.btn:disabled{opacity:.45;cursor:default}
.btn:focus-visible,.skip:focus-visible{outline:3px solid var(--white);outline-offset:2px;
  box-shadow:0 0 0 7px var(--focus)}
.counter{min-width:6ch;text-align:center;font-size:17px;font-variant-numeric:tabular-nums}
.saved{font-size:15px;color:var(--gold)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (prefers-reduced-motion:no-preference){
  .slide:not([hidden]){animation:sf-in .22s ease-out}
  @keyframes sf-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
}
@media (max-width:700px),(max-height:420px){
  .deck{width:100%;aspect-ratio:auto;height:calc(100vh - 96px)}
  .rule--fig{grid-template-columns:1fr}
}
"""

JS = """
(function () {
  "use strict";
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var total = slides.length;
  var counter = document.getElementById("counter");
  var live = document.getElementById("live");
  var saved = document.getElementById("saved");
  var prev = document.getElementById("prev");
  var next = document.getElementById("next");
  var index = 0;

  // SCORM 1.2 API discovery: this window and its parents, then the opener's.
  function scan(win) {
    for (var hops = 0; win && hops < 10; hops++) {
      try { if (win.API) return win.API; } catch (e) { return null; }
      if (!win.parent || win.parent === win) break;
      win = win.parent;
    }
    return null;
  }
  var api = scan(window);
  if (!api) { try { if (window.opener) api = scan(window.opener); } catch (e) { api = null; } }
  var started = false, done = false, finished = false;
  if (api) {
    try { started = String(api.LMSInitialize("")) === "true"; } catch (e) { started = false; }
  }
  function get(key) {
    if (!started) return "";
    try { return String(api.LMSGetValue(key) || ""); } catch (e) { return ""; }
  }
  function set(key, value) {
    if (!started) return false;
    try {
      return String(api.LMSSetValue(key, String(value))) === "true";
    } catch (e) {
      return false;
    }
  }
  function commit() {
    if (!started) return false;
    try { return String(api.LMSCommit("")) === "true"; } catch (e) { return false; }
  }
  var status = get("cmi.core.lesson_status");
  done = status === "completed" || status === "passed";
  if (started && !done && (status === "" || status === "not attempted")) {
    set("cmi.core.lesson_status", "incomplete");
  }

  function complete() {
    if (!done) {
      done = set("cmi.core.lesson_status", "completed") || !started;
    }
    set("cmi.core.exit", "");
    commit();
    saved.textContent = started ? "Module complete." : "End of module.";
  }

  var shown = false;
  function show(target, announce) {
    target = Math.max(0, Math.min(total - 1, target));
    if (shown && target === index) return;
    shown = true;
    index = target;
    for (var k = 0; k < total; k++) {
      slides[k].hidden = k !== index;
    }
    counter.textContent = (index + 1) + " / " + total;
    prev.disabled = index === 0;
    next.disabled = index === total - 1;
    if (announce) {
      live.textContent = "Slide " + (index + 1) + " of " + total + ": " +
        slides[index].getAttribute("data-title");
    }
    set("cmi.core.lesson_location", index);
    if (index === total - 1) complete();
  }

  prev.addEventListener("click", function () { show(index - 1, true); });
  next.addEventListener("click", function () { show(index + 1, true); });
  document.getElementById("deck").addEventListener("click", function (event) {
    if (event.target.closest("a, button, summary")) return;
    if (window.getSelection && String(window.getSelection())) return;
    show(index + (event.shiftKey ? -1 : 1), true);
  });
  document.addEventListener("keydown", function (event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    var onButton = event.target && event.target.tagName === "BUTTON";
    switch (event.key) {
      case "ArrowRight": case "ArrowDown": case "PageDown":
        show(index + 1, true); break;
      case " ":
        if (onButton) return;
        show(index + (event.shiftKey ? -1 : 1), true); break;
      case "ArrowLeft": case "ArrowUp": case "PageUp":
        show(index - 1, true); break;
      case "Home": show(0, true); break;
      case "End": show(total - 1, true); break;
      default: return;
    }
    event.preventDefault();
  });

  function finish() {
    if (!started || finished) return;
    finished = true;
    if (!done) set("cmi.core.exit", "suspend");
    commit();
    try { api.LMSFinish(""); } catch (e) { /* the LMS has gone */ }
  }
  window.addEventListener("pagehide", finish);
  window.addEventListener("beforeunload", finish);

  // Resume where the learner left off; `#s3` opens slide 3 when no LMS is present.
  var resume = parseInt(get("cmi.core.lesson_location"), 10);
  var linked = /^#s(\\d+)$/.exec(window.location.hash);
  if (!(resume >= 0) && linked) resume = parseInt(linked[1], 10) - 1;
  show(resume >= 0 && resume < total ? resume : 0, false);
})();
"""


class Deck:
    def __init__(self, spec: dict):
        self.spec = spec
        self.slides: list[tuple[str, str, bool]] = []
        self.label = f"Module {spec['n']:02d} · {spec['name']}"

    def add(self, title: str, body: str, *, dark: bool = False, foot: bool = True) -> None:
        if foot:
            logo = LOGOS[0] if dark else LOGOS[1]
            body += (
                '<div class="foot">'
                f'<img src="assets/brand/{logo}" alt="Soteria Forge" width="136" height="28">'
                f"<span>{escape(self.spec['course'])} · {escape(self.label)}</span></div>"
            )
        self.slides.append((title, body, dark))

    def build(self) -> str:
        s = self.spec
        e = escape
        lockup = (
            f'<img class="lockup" src="assets/brand/{LOGOS[0]}" alt="Soteria Forge" '
            'width="243" height="50">'
        )
        self.add(
            "Title",
            f'{lockup}<div class="content"><p class="kicker">{e(s["course"])}</p>'
            f"<h1>Module {s['n']:02d} · {e(s['name'])}</h1>"
            '<div class="bar"></div>'
            '<p class="lead">Live classroom session. The practical part is done on site, on '
            "the truck, with your trainer.</p></div>",
            dark=True,
            foot=False,
        )
        self.add(
            "Objective",
            '<p class="kicker">Objective</p>'
            f'<div class="content"><h2 class="big">{e(s["objective"])}</h2>'
            f'<p class="cite"><span class="sr">OSHA reference: </span>{e(s["osha"])}</p></div>',
        )
        count = len(s["teach"])
        for i, text in enumerate(s["teach"]):
            figures = s["images"].get(i, [])
            figs = "".join(
                f'<figure><img src="assets/img/{e(name)}.jpg" alt="{e(caption)}" '
                f'width="1600" height="900"><figcaption>{e(caption)}'
                "</figcaption></figure>"
                for name, caption in figures
            )
            kind = "one" if len(figures) == 1 else "many"
            side = f'<div class="figs figs--{kind}">{figs}</div>' if figures else ""
            self.add(
                f"Rule {i + 1} of {count}",
                f'<p class="kicker">Rule {i + 1} of {count}</p>'
                f'<div class="content"><div class="rule{" rule--fig" if figures else ""}">'
                f'<p class="body">{e(text)}</p>{side}</div></div>',
            )
        self.add(
            "Know the hazard",
            f'<p class="kicker">{WARNING_ICON} Know the hazard</p>'
            f'<div class="content"><div class="hazard"><p class="lead">{e(s["hazard"])}</p>'
            "</div></div>",
            dark=True,
        )
        questions = "".join(f"<li>{e(q)}</li>" for q in s["discuss"])
        self.add(
            "Discuss",
            '<p class="kicker">Discuss: live class</p>'
            '<div class="content"><h2>Talk it through with your group</h2>'
            f'<ol class="qs">{questions}</ol></div>',
        )
        self.add(
            "On your truck",
            '<p class="kicker">On your truck</p>'
            f'<div class="content"><h2 class="big">{e(s["real"])}</h2>'
            f'<p class="flag">{CHECK_ICON} Done on site with your trainer, not in class</p>'
            "</div>",
        )
        following = f'<p class="lead">Next: {e(s["next"])}</p>' if s.get("next") else ""
        self.add(
            "End of module",
            f'{lockup}<div class="content"><p class="kicker">End of module</p>'
            f"<h1>Module {s['n']:02d} · {e(s['name'])}</h1>"
            '<div class="bar"></div>'
            f'{following}<p class="note">{e(s["closing"])}</p></div>',
            dark=True,
            foot=False,
        )
        total = len(self.slides)
        sections = "".join(
            f'<section class="slide{" slide--dark" if dark else ""}" id="s{k + 1}" '
            f'role="group" aria-roledescription="slide" aria-label="{k + 1} of {total}: '
            f'{e(title)}" data-title="{e(title)}"{" hidden" if k else ""}>{body}</section>'
            for k, (title, body, dark) in enumerate(self.slides)
        )
        return (
            '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{e(self.label)} · {e(s['course'])}</title>\n"
            f"<style>{CSS}</style>\n</head>\n<body>\n"
            '<a class="skip" href="#controls">Skip to slide controls</a>\n'
            f'<main class="stage"><div class="deck" id="deck" aria-label="{e(self.label)} '
            f'slides">{sections}</div></main>\n'
            '<nav class="controls" id="controls" aria-label="Slide controls">'
            '<button class="btn" id="prev" type="button" aria-label="Previous slide">'
            "&larr; Back</button>"
            f'<span class="counter" id="counter" aria-hidden="true">1 / {total}</span>'
            '<button class="btn btn--primary" id="next" type="button" '
            'aria-label="Next slide">Next &rarr;</button>'
            '<span class="saved" id="saved" role="status"></span></nav>\n'
            '<p class="sr" id="live" aria-live="polite"></p>\n'
            f"<script>{JS}</script>\n</body>\n</html>\n"
        )


def manifest(spec: dict, files: list[str]) -> str:
    ident = f"forge-forklift-classroom-m{spec['n']:02d}"
    label = escape(f"Module {spec['n']:02d} · {spec['name']}")
    entries = "".join(f'<file href="{escape(name)}"/>' for name in files)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<manifest identifier="{ident}" version="1.0" '
        'xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2" '
        'xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://www.imsproject.org/xsd/imscp_rootv1p1p2 '
        "imscp_rootv1p1p2.xsd http://www.imsglobal.org/xsd/imsmd_rootv1p2p1 "
        'imsmd_rootv1p2p1.xsd http://www.adlnet.org/xsd/adlcp_rootv1p2 adlcp_rootv1p2.xsd">'
        "<metadata><schema>ADL SCORM</schema><schemaversion>1.2</schemaversion></metadata>"
        '<organizations default="org"><organization identifier="org">'
        f"<title>{escape(spec['course'])}</title>"
        f'<item identifier="item" identifierref="sco" isvisible="true"><title>{label}</title>'
        "</item></organization></organizations>"
        '<resources><resource identifier="sco" type="webcontent" adlcp:scormtype="sco" '
        f'href="index.html">{entries}</resource></resources></manifest>\n'
    )


def build_deck(spec: dict, images: dict[str, bytes]) -> bytes:
    """The module's deck as SCORM 1.2 ZIP bytes. `images` maps file name -> JPEG bytes."""
    html = Deck(spec).build()
    files: dict[str, bytes] = {"index.html": html.encode()}
    for name in FONTS:
        files[f"assets/fonts/{name}"] = (BRAND / name).read_bytes()
    for name in LOGOS:
        files[f"assets/brand/{name}"] = (BRAND / name).read_bytes()
    for figures in spec["images"].values():
        for name, _caption in figures:
            files[f"assets/img/{name}.jpg"] = images[name]
    files["imsmanifest.xml"] = manifest(spec, sorted(files)).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ["imsmanifest.xml", *sorted(n for n in files if n != "imsmanifest.xml")]:
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.external_attr = 0o644 << 16
            packed = name.endswith((".jpg", ".woff2"))
            info.compress_type = zipfile.ZIP_STORED if packed else zipfile.ZIP_DEFLATED
            archive.writestr(info, files[name])
    return buffer.getvalue()
