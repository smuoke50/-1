"use strict";
(function () {
  var PERMS = {
    NSCameraUsageDescription: "الكاميرا",
    NSMicrophoneUsageDescription: "الميكروفون",
    NSPhotoLibraryUsageDescription: "مكتبة الصور",
    NSPhotoLibraryAddUsageDescription: "حفظ الصور",
    NSLocationWhenInUseUsageDescription: "الموقع أثناء الاستخدام",
    NSLocationAlwaysAndWhenInUseUsageDescription: "الموقع دائماً",
    NSLocationAlwaysUsageDescription: "الموقع دائماً",
    NSContactsUsageDescription: "جهات الاتصال",
    NSCalendarsUsageDescription: "التقويم",
    NSRemindersUsageDescription: "التذكيرات",
    NSBluetoothAlwaysUsageDescription: "البلوتوث",
    NSBluetoothPeripheralUsageDescription: "البلوتوث",
    NSLocalNetworkUsageDescription: "الشبكة المحلية",
    NSFaceIDUsageDescription: "Face ID",
    NSMotionUsageDescription: "الحركة واللياقة",
    NSSpeechRecognitionUsageDescription: "التعرف على الكلام",
    NSAppleMusicUsageDescription: "مكتبة الموسيقى",
    NSUserTrackingUsageDescription: "التتبع بين التطبيقات",
    NSHealthShareUsageDescription: "بيانات الصحة",
    NSHomeKitUsageDescription: "المنزل"
  };
  var FLAGGED = { NSUserTrackingUsageDescription: 1, NSContactsUsageDescription: 1, NSLocationAlwaysAndWhenInUseUsageDescription: 1, NSLocationAlwaysUsageDescription: 1 };

  var state = { data: null, cat: "all", q: "" };
  var $ = function (id) { return document.getElementById(id); };

  // Safe element builder: text is always set with textContent, never innerHTML.
  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      var v = attrs[k];
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else el.setAttribute(k, v);
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c == null || c === false) continue;
      if (Array.isArray(c)) c.forEach(function (x) { if (x) el.appendChild(typeof x === "string" ? document.createTextNode(x) : x); });
      else el.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return el;
  }
  function ext(href, label, cls) { return h("a", { href: href, class: cls || "btn", target: "_blank", rel: "noopener noreferrer", text: label }); }

  function toast(msg) {
    var t = h("div", { class: "toast", role: "status", text: msg });
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 2200);
  }
  function copy(text, okMsg) {
    var done = function () { toast(okMsg); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { toast("انسخ النص يدوياً"); });
    } else toast("انسخ النص يدوياً");
  }

  // Arabic-aware search: strip diacritics, unify alef/yaa/taa marbuta forms.
  function norm(s) {
    return String(s || "").toLowerCase()
      .replace(/[ً-ٰٟـ]/g, "")
      .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه");
  }

  var NUM = new Intl.NumberFormat("ar");
  function fmtSize(b) {
    if (!b) return "—";
    var mb = b / 1048576;
    return mb >= 1024 ? NUM.format(+(mb / 1024).toFixed(2)) + " غ.ب" : NUM.format(Math.round(mb)) + " م.ب";
  }
  function fmtDate(s) {
    if (!s) return "—";
    try { return new Intl.DateTimeFormat("ar", { year: "numeric", month: "long", day: "numeric" }).format(new Date(s)); }
    catch (e) { return s.slice(0, 10); }
  }

  function sourceURL() { return new URL("altstore/source.json", location.href.split("#")[0]).href; }
  function catName(id) {
    var c = (state.data.categories || []).find(function (x) { return x.id === id; });
    return c ? c.name : id;
  }
  function iconFor(app, large) {
    var info = app.appStoreInfo;
    var cls = "icon" + (large ? " lg" : "");
    if (info && info.icon) return h("img", { class: cls, src: info.icon, alt: "", loading: "lazy", referrerpolicy: "no-referrer" });
    var n = 0; for (var i = 0; i < app.id.length; i++) n = (n + app.id.charCodeAt(i)) % 6;
    return h("span", { class: cls + (n ? " m" + (n + 1) : ""), "aria-hidden": "true", text: app.name.charAt(0) });
  }
  function badges(app) {
    var list = [];
    if (app.release) list.push(h("span", { class: "badge", text: "تثبيت جانبي" }));
    else if (app.ipa) list.push(h("span", { class: "badge wait", text: "بانتظار التحقق" }));
    if (app.appStore) list.push(h("span", { class: "badge", text: "App Store" }));
    list.push(h("span", { class: "badge neutral", text: app.license }));
    return h("div", { class: "badges" }, list);
  }

  /* ---------- list ---------- */
  function renderChips() {
    var box = $("chips"); box.textContent = "";
    var cats = [{ id: "all", name: "الكل" }].concat(state.data.categories);
    cats.forEach(function (c) {
      var b = h("button", { type: "button", class: "chip", "aria-pressed": String(state.cat === c.id), text: c.name });
      b.addEventListener("click", function () { state.cat = c.id; renderChips(); renderGrid(); });
      box.appendChild(b);
    });
  }
  function renderGrid() {
    var q = norm(state.q.trim());
    var apps = state.data.apps.filter(function (a) {
      if (state.cat !== "all" && a.category !== state.cat) return false;
      if (!q) return true;
      return norm([a.name, a.subtitle, a.description, a.developer, catName(a.category)].join(" ")).indexOf(q) !== -1;
    });
    var grid = $("grid"); grid.textContent = "";
    $("count").textContent = NUM.format(apps.length) + " تطبيق";
    if (!apps.length) { grid.appendChild(h("li", { class: "empty", text: "لا توجد نتائج. جرّب كلمة أخرى أو تصنيفاً آخر." })); return; }
    apps.forEach(function (a) {
      grid.appendChild(h("li", null,
        h("a", { class: "card", href: "#app-" + a.id },
          iconFor(a),
          h("div", { class: "card-body" },
            h("span", { class: "card-name", dir: "auto", text: a.name }),
            h("span", { class: "card-sub", text: a.subtitle }),
            badges(a)))));
    });
  }

  /* ---------- detail ---------- */
  function fact(label, value) { return h("div", null, h("dt", { text: label }), h("dd", { text: value })); }

  function renderDetail(app) {
    var rel = app.release, info = app.appStoreInfo, repo = app.repoInfo || {};
    var actions = [];
    if (rel) {
      actions.push(h("a", { class: "btn primary", href: "sidestore://source?url=" + encodeURIComponent(sourceURL()), text: "أضف المصدر إلى SideStore" }));
      actions.push(ext(rel.downloadURL, "تحميل IPA"));
    }
    if (info && info.url) actions.push(ext(info.url, "فتح في App Store", rel ? "btn" : "btn primary"));
    actions.push(ext("https://github.com/" + app.repo, "الكود المصدري"));

    var checks = [
      h("li", { text: "مفتوح المصدر بترخيص " + app.license }),
      rel ? h("li", { text: "الملف من صفحة إصدارات " + app.repo + " نفسها" }) : null,
      rel ? h("li", { text: "بصمة SHA-256 محسوبة، والحجم مطابق لما يعلنه GitHub" }) : null,
      rel ? h("li", { text: "إصدار مستقر عمره ٣ أيام على الأقل عند إضافته" }) : null,
      info ? h("li", { text: "منشور في App Store باسم «" + info.trackName + "» من " + (info.seller || "المطوّر") }) : null,
      repo.archived ? h("li", { class: "no", text: "المشروع مؤرشف ولم يعد يُطوَّر" }) : null
    ];

    var installPanel;
    if (rel) {
      var hashCode = h("code", { text: rel.sha256 });
      var copyBtn = h("button", { type: "button", class: "btn small", text: "نسخ البصمة" });
      copyBtn.addEventListener("click", function () { copy(rel.sha256, "نُسخت البصمة"); });
      installPanel = h("section", { class: "panel" },
        h("h2", { text: "الملف الحالي" }),
        h("dl", { class: "facts" },
          fact("الإصدار", rel.version + (rel.tag && rel.tag.replace(/^v/, "") !== rel.version ? " (" + rel.tag + ")" : "")),
          fact("تاريخ النشر", fmtDate(rel.date)),
          fact("الحجم", fmtSize(rel.size)),
          fact("أقل إصدار iOS", rel.minOSVersion || "—"),
          fact("معرّف الحزمة", rel.bundleIdentifier || "—")),
        h("div", { class: "hash" }, h("strong", { text: "بصمة SHA-256" }), hashCode, h("div", null, copyBtn)));
    } else if (app.ipa) {
      installPanel = h("section", { class: "panel" },
        h("h2", { text: "التثبيت الجانبي" }),
        h("p", { text: "لم يُعثر بعد على ملف IPA مستقر ومتحقق منه في إصدارات المشروع. يُعاد الفحص تلقائياً كل أسبوع." + (info ? " يمكنك الآن تثبيته من App Store." : "") }));
    } else {
      installPanel = h("section", { class: "panel" },
        h("h2", { text: "طريقة التثبيت" }),
        h("p", { text: "هذا التطبيق متوفر رسمياً في App Store، وهو الطريق الأفضل لأنه يصلك بالتحديثات تلقائياً." }));
    }

    var permsPanel = null;
    if (rel) {
      var keys = Object.keys(rel.privacy || {});
      permsPanel = h("section", { class: "panel" },
        h("h2", { text: "الصلاحيات التي قد يطلبها" }),
        keys.length
          ? h("ul", { class: "perms" }, keys.map(function (k) {
              return h("li", { class: FLAGGED[k] ? "flag" : null }, h("b", { text: PERMS[k] || k.replace(/^NS|UsageDescription$/g, "") }), h("span", { dir: "auto", text: rel.privacy[k] }));
            }))
          : h("p", { text: "لا يعلن التطبيق عن صلاحيات خاصة." }),
        h("p", { text: "يسألك iOS قبل منح أي صلاحية، ويمكنك سحبها من الإعدادات." }));
    }

    var notes = rel && rel.notes ? h("section", { class: "panel" }, h("h2", { text: "ملاحظات الإصدار" }), h("div", { class: "notes", dir: "auto", text: rel.notes })) : null;

    var root = $("detail"); root.textContent = "";
    root.appendChild(h("div", { class: "section-in" },
      h("a", { class: "back", href: "#apps", text: "→ كل التطبيقات" }),
      h("div", { class: "d-head" }, iconFor(app, true),
        h("div", null,
          h("h1", { dir: "auto", text: app.name }),
          h("p", { class: "d-dev", text: app.developer + " · " + catName(app.category) }),
          badges(app))),
      h("div", { class: "d-actions" }, actions),
      h("div", { class: "d-cols" },
        h("div", { class: "panel" },
          h("h2", { text: app.subtitle }),
          h("p", { text: app.description }),
          h("h2", { text: "لماذا يمكنك الوثوق به" }),
          h("ul", { class: "checks" }, checks),
          h("dl", { class: "facts" },
            fact("المستودع", app.repo),
            fact("آخر نشاط في الكود", fmtDate(repo.pushedAt)),
            repo.stars != null ? fact("النجوم على GitHub", NUM.format(repo.stars)) : null)),
        h("div", { class: "d-cols-side" }, installPanel, permsPanel, notes))));
  }

  /* ---------- routing ---------- */
  function route() {
    var m = /^#app-([a-z0-9-]+)$/.exec(location.hash);
    var app = m && state.data && state.data.apps.find(function (a) { return a.id === m[1]; });
    $("home").hidden = !!app;
    $("detail").hidden = !app;
    if (app) {
      renderDetail(app);
      document.title = app.name + " · مَرسى";
      window.scrollTo(0, 0);
    } else {
      document.title = "مَرسى";
      if (location.hash && location.hash.length > 1) {
        var target = document.getElementById(location.hash.slice(1));
        if (target) target.scrollIntoView();
      }
    }
  }

  function init(data) {
    state.data = data;
    var src = sourceURL();
    $("source-url").value = src;
    $("add-sidestore").href = "sidestore://source?url=" + encodeURIComponent(src);
    $("add-altstore").href = "altstore://source?url=" + encodeURIComponent(src);
    $("copy-source").addEventListener("click", function () { copy(src, "نُسخ رابط المصدر"); });
    $("source-url").addEventListener("focus", function (e) { e.target.select(); });
    var verified = data.apps.filter(function (a) { return a.release; }).length;
    $("sync-status").textContent = data.generatedAt
      ? "آخر فحص للإصدارات: " + fmtDate(data.generatedAt) + " · " + NUM.format(verified) + " ملف IPA متحقق منه"
      : "لم يُجرَ أول فحص للإصدارات بعد. تظهر ملفات IPA بعد أول تشغيل لنظام المزامنة.";
    $("q").addEventListener("input", function (e) { state.q = e.target.value; renderGrid(); });
    renderChips();
    renderGrid();
    route();
    window.addEventListener("hashchange", route);
  }

  fetch("data/apps.json", { cache: "no-cache" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(init)
    .catch(function () {
      $("grid").appendChild(h("li", { class: "empty", text: "تعذّر تحميل قائمة التطبيقات. أعد تحميل الصفحة." }));
    });
})();
