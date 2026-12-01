/* سامانه دفاتر بیمه — تعاملات سمت مرورگر */
(function () {
  "use strict";
  var FA = "۰۱۲۳۴۵۶۷۸۹";
  var AR = "٠١٢٣٤٥٦٧٨٩";

  function toEn(s) {
    return String(s || "").split("").map(function (ch) {
      var i = FA.indexOf(ch);
      if (i >= 0) return String(i);
      var j = AR.indexOf(ch);
      if (j >= 0) return String(j);
      return ch;
    }).join("");
  }
  function toFa(s) {
    return String(s || "").replace(/\d/g, function (d) { return FA[+d]; });
  }
  function faNum(n) { return toFa(Number(n).toLocaleString("en-US")); }
  function csrf() {
    var cfgToken = (window.APP_CONFIG || {}).csrfToken || "";
    if (cfgToken && cfgToken !== "NOTPROVIDED") return cfgToken;
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content && meta.content !== "NOTPROVIDED") return meta.content;
    var input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : "";
  }

  /* ---------- تم روشن/تاریک ---------- */
  var themeToggle = document.getElementById("themeToggle");
  function applyTheme(t, animate) {
    var root = document.documentElement;
    var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (animate && !reduceMotion) {
      root.classList.add("theme-switching");
      clearTimeout(root._themeAnimationTimer);
      root._themeAnimationTimer = setTimeout(function () { root.classList.remove("theme-switching"); }, 520);
    }
    root.setAttribute("data-theme", t);
    var themeMeta = document.querySelector('meta[name="theme-color"]');
    if (themeMeta) themeMeta.setAttribute("content", t === "dark" ? "#0d1623" : "#f3f6fa");
    if (themeToggle) {
      var toDark = t !== "dark";
      themeToggle.setAttribute("aria-label", toDark ? "فعال‌کردن تم تاریک" : "فعال‌کردن تم روشن");
      themeToggle.setAttribute("title", toDark ? "تم تاریک" : "تم روشن");
      themeToggle.innerHTML = toDark
        ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.2 15.1A7.7 7.7 0 0 1 8.9 4.8a7.8 7.8 0 1 0 10.3 10.3Z"/><path d="M16.5 4v4M14.5 6h4"/></svg>'
        : '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.7"/><path d="M12 2.8v2M12 19.2v2M21.2 12h-2M4.8 12h-2m15.7-6.5-1.4 1.4M6.9 17.1l-1.4 1.4m13 0-1.4-1.4M6.9 6.9 5.5 5.5"/></svg>';
    }
    try { localStorage.setItem("insurance-theme", t); } catch (e) {}
  }
  try {
    var saved = localStorage.getItem("insurance-theme");
    if (saved) applyTheme(saved);
  } catch (e) {}
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var cur = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(cur, true);
    });
  }

  /* ---------- سایدبار ---------- */
  var sidebar = document.getElementById("sidebar");
  var scrim = document.getElementById("sidebarScrim");
  var toggle = document.getElementById("sidebarToggle");
  var toggleIcon = document.getElementById("sidebarToggleIcon");
  var layout = document.querySelector(".layout");
  var mobileNav = window.matchMedia("(max-width: 900px)");
  function setSidebarExpanded(expanded) {
    if (toggle) {
      toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
      toggle.setAttribute("aria-label", expanded ? "بستن منوی کناری" : "باز کردن منوی کناری");
    }
    if (toggleIcon) toggleIcon.style.transform = expanded ? "rotate(0deg)" : "rotate(180deg)";
  }
  function syncSidebarViewport() {
    if (!sidebar || !layout) return;
    sidebar.classList.remove("open");
    if (scrim) scrim.classList.remove("show");
    if (mobileNav.matches) {
      layout.classList.remove("sidebar-collapsed");
      setSidebarExpanded(false);
    } else {
      var collapsed = false;
      try { collapsed = localStorage.getItem("insurance-sidebar-collapsed") === "1"; } catch (e) {}
      layout.classList.toggle("sidebar-collapsed", collapsed);
      setSidebarExpanded(!collapsed);
    }
  }
  if (toggle && sidebar && layout) {
    syncSidebarViewport();
    toggle.addEventListener("click", function () {
      if (mobileNav.matches) {
        var opened = sidebar.classList.toggle("open");
        if (scrim) scrim.classList.toggle("show", opened);
        setSidebarExpanded(opened);
      } else {
        var collapsed = layout.classList.toggle("sidebar-collapsed");
        try { localStorage.setItem("insurance-sidebar-collapsed", collapsed ? "1" : "0"); } catch (e) {}
        setSidebarExpanded(!collapsed);
      }
    });
    if (scrim) scrim.addEventListener("click", function () {
      sidebar.classList.remove("open");
      scrim.classList.remove("show");
      setSidebarExpanded(false);
    });
    if (mobileNav.addEventListener) mobileNav.addEventListener("change", syncSidebarViewport);
    else if (mobileNav.addListener) mobileNav.addListener(syncSidebarViewport);
  }
  var settingsGroup = document.getElementById("settingsGroup");
  if (settingsGroup && /\/app\/(?:settings\/|approvals\/)/.test(window.location.pathname)) settingsGroup.open = true;

  /* ---------- toast ---------- */
  function toast(msg) {
    var wrap = document.getElementById("toastWrap");
    if (!wrap) return;
    var el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(function () { el.remove(); }, 4000);
  }

  /* ---------- مودال ---------- */
  var backdrop = document.getElementById("modalBackdrop");
  var modalBody = document.getElementById("modalBody");
  var modalTitle = document.getElementById("modalTitle");
  function openModal(title, html) {
    modalTitle.textContent = title;
    modalBody.innerHTML = html;
    backdrop.hidden = false;
  }
  function closeModal() { backdrop.hidden = true; modalBody.innerHTML = ""; }
  var closeBtn = document.getElementById("modalClose");
  if (closeBtn) closeBtn.addEventListener("click", closeModal);
  if (backdrop) backdrop.addEventListener("click", function (e) { if (e.target === backdrop) closeModal(); });

  function postJson(url, data) {
    return fetch(url, {
      method: "POST",
      headers: {"X-CSRFToken": csrf(), "Content-Type": "application/x-www-form-urlencoded"},
      body: new URLSearchParams(data)
    }).then(function (r) { return r.json().then(function (j) { return {status: r.status, body: j}; }); });
  }

  /* ---------- مودال ثبت پرداخت ---------- */
  document.addEventListener("click", function (e) {
    var payBtn = e.target.closest("[data-open-payment]");
    if (payBtn) {
      var installmentId = payBtn.getAttribute("data-installment");
      var remaining = parseInt(payBtn.getAttribute("data-remaining"), 10) || 0;
      openModal("ثبت پرداخت قسط",
        '<form id="paymentForm" class="form-stack">' +
        '<input type="hidden" name="idempotency_key" value="' + Math.random().toString(16).slice(2) + '">' +
        '<label class="field"><span>مبلغ پرداخت (ریال) — مانده: ' + faNum(remaining) + ' ریال</span>' +
        '<input type="text" name="amount_rial" class="money-input" inputmode="numeric" required></label>' +
        '<label class="field"><span>تاریخ پرداخت (شمسی)</span>' +
        '<input type="text" name="paid_at" class="jalali-input" placeholder="۱۴۰۴/۰۱/۰۱" required></label>' +
        '<label class="field"><span>شماره مرجع (اختیاری)</span><input type="text" name="reference_number"></label>' +
        '<label class="field"><span>توضیحات</span><input type="text" name="description"></label>' +
        '<div class="form-actions"><button type="submit" class="btn btn-primary">ثبت پرداخت</button></div></form>');
      document.getElementById("paymentForm").addEventListener("submit", function (ev) {
        ev.preventDefault();
        var fd = new FormData(this);
        var data = {};
        fd.forEach(function (v, k) { data[k] = v; });
        postJson("/app/installments/" + installmentId + "/payments/", data).then(function (res) {
          if (res.body.ok) { toast(res.body.message); closeModal(); refreshRealtimeZones(); }
          else { toast(res.body.error || "خطا در ثبت پرداخت"); }
        }).catch(function () { toast("خطا در ارتباط با سرور"); });
      });
      return;
    }

    var revBtn = e.target.closest("[data-open-reverse]");
    if (revBtn) {
      var paymentId = revBtn.getAttribute("data-payment");
      var reverseNeedsApproval = revBtn.getAttribute("data-approval-required") === "true";
      var reverseTitle = reverseNeedsApproval ? "درخواست برگشت پرداخت" : "برگشت پرداخت";
      var reverseSubmit = reverseNeedsApproval ? "ارسال برای تأیید مدیر" : "ثبت برگشت";
      openModal(reverseTitle,
        (reverseNeedsApproval ? '<p class="hint">پرداخت تا زمان تأیید مدیر برگشت داده نمی‌شود.</p>' : '') +
        '<form id="reverseForm" class="form-stack">' +
        '<input type="hidden" name="idempotency_key" value="' + Math.random().toString(16).slice(2) + '">' +
        '<label class="field"><span>مبلغ برگشت (ریال)</span><input type="text" name="amount_rial" class="money-input" inputmode="numeric" required></label>' +
        '<label class="field"><span>تاریخ برگشت (شمسی)</span><input type="text" name="paid_at" class="jalali-input" placeholder="۱۴۰۴/۰۱/۰۱" required></label>' +
        '<label class="field"><span>' + (reverseNeedsApproval ? 'علت درخواست برای مدیر' : 'توضیحات (اختیاری)') + '</span>' +
        '<textarea name="description" rows="3" maxlength="2000" ' + (reverseNeedsApproval ? 'required' : '') + '></textarea></label>' +
        '<div class="form-actions"><button type="submit" class="btn btn-danger">' + reverseSubmit + '</button></div></form>');
      document.getElementById("reverseForm").addEventListener("submit", function (ev) {
        ev.preventDefault();
        var fd = new FormData(this);
        var data = {};
        fd.forEach(function (v, k) { data[k] = v; });
        postJson("/app/installments/payments/" + paymentId + "/reverse/", data).then(function (res) {
          if (res.body.ok) { toast(res.body.message); closeModal(); refreshRealtimeZones(); }
          else { toast(res.body.error || "خطا در ثبت برگشت"); }
        }).catch(function () { toast("خطا در ارتباط با سرور"); });
      });
      return;
    }

    var statusBtn = e.target.closest("[data-open-status]");
    if (statusBtn) {
      var kind = statusBtn.getAttribute("data-kind");
      var id = statusBtn.getAttribute("data-id");
      var current = statusBtn.getAttribute("data-current");
      var statusNeedsApproval = statusBtn.getAttribute("data-approval-required") === "true";
      var statusSubmit = statusNeedsApproval ? "ارسال برای تأیید مدیر" : "ثبت تغییر";
      var options = kind === "cheque"
        ? [["cleared", "وصول‌شده"], ["bounced", "برگشتی"], ["returned", "مستردشده"], ["void", "ابطال‌شده"], ["pending", "در انتظار وصول"]]
        : [["returned", "مستردشده"], ["enforced", "به اجرا گذاشته‌شده"], ["void", "ابطال‌شده"], ["held", "نزد دفتر"]];
      var opts = options.filter(function (o) { return o[0] !== current; })
        .map(function (o) { return '<option value="' + o[0] + '">' + o[1] + "</option>"; }).join("");
      openModal(statusNeedsApproval ? "درخواست تغییر وضعیت" : "تغییر وضعیت",
        (statusNeedsApproval ? '<p class="hint">وضعیت تا زمان تأیید مدیر تغییر نمی‌کند.</p>' : '') +
        '<form id="statusForm" class="form-stack">' +
        '<input type="hidden" name="idempotency_key" value="' + Math.random().toString(16).slice(2) + '">' +
        '<label class="field"><span>وضعیت جدید</span><select name="new_status">' + opts + "</select></label>" +
        '<label class="field"><span>تاریخ اثر (شمسی)</span><input type="text" name="effective_at" class="jalali-input" placeholder="۱۴۰۴/۰۱/۰۱"></label>' +
        '<label class="field"><span>' + (statusNeedsApproval ? 'علت درخواست برای مدیر' : 'توضیحات (اختیاری)') + '</span>' +
        '<textarea name="description" rows="3" maxlength="2000" ' + (statusNeedsApproval ? 'required' : '') + '></textarea></label>' +
        '<div class="form-actions"><button type="submit" class="btn btn-primary">' + statusSubmit + '</button></div></form>');
      document.getElementById("statusForm").addEventListener("submit", function (ev) {
        ev.preventDefault();
        var fd = new FormData(this);
        var data = {};
        fd.forEach(function (v, k) { data[k] = v; });
        var url = kind === "cheque" ? "/app/cheques/" + id + "/status/" : "/app/guarantees/" + id + "/status/";
        postJson(url, data).then(function (res) {
          if (res.body.ok) { toast(res.body.message); closeModal(); refreshRealtimeZones(); }
          else { toast(res.body.error || "خطا در تغییر وضعیت"); }
        }).catch(function () { toast("خطا در ارتباط با سرور"); });
      });
      return;
    }

    var restoreBtn = e.target.closest("[data-open-restore]");
    if (restoreBtn) {
      var bid = restoreBtn.getAttribute("data-id");
      openModal("بازیابی پشتیبان",
        '<p class="hint">این عملیات فقط سلامت فایل را بررسی می‌کند و جایگزینی دیتابیس از داخل وب انجام نمی‌شود. برای Restore واقعی باید سرویس‌های web و backup-worker در maintenance متوقف و فرمان CLI اجرا شود.</p>' +
        '<form id="restoreForm" class="form-stack" method="post" action="/app/settings/backups/' + bid + '/restore/">' +
        '<input type="hidden" name="csrfmiddlewaretoken" value="' + csrf() + '">' +
        '<input type="hidden" name="confirm" value="yes">' +
        '<label class="field"><span>رمز عبور شما (احراز هویت مجدد)</span><input type="password" name="password" required></label>' +
        '<div class="form-actions"><button type="submit" class="btn btn-danger">تأیید و بازیابی</button></div></form>');
      return;
    }
  });

  /* ---------- قالب‌بندی ورودی پول (ارقام فارسی + جداکننده) ---------- */
  document.addEventListener("input", function (e) {
    if (!e.target.classList || !e.target.classList.contains("money-input")) return;
    var en = toEn(e.target.value).replace(/[^\d]/g, "");
    e.target.value = en ? toFa(Number(en).toLocaleString("en-US")) : "";
  });

  /* ---------- تاریخ‌گیر شمسی (تقویم جلالی) ---------- */
  // Uses the browser's built-in Persian calendar (Intl), avoiding a hand-rolled conversion table.
  function partsForDate(date, tz) {
    var f = new Intl.DateTimeFormat("fa-IR-u-ca-persian-nu-latn", {timeZone: tz || "UTC", year: "numeric", month: "numeric", day: "numeric"});
    var p = {}; f.formatToParts(date).forEach(function (x) { if (x.type !== "literal") p[x.type] = Number(x.value); });
    return [p.year, p.month, p.day];
  }
  function jalaliToGregorian(jy, jm, jd) {
    var d = new Date(Date.UTC(jy + 621, 0, 1));
    for (var i = 0; i < 460; i++) {
      var p = partsForDate(d);
      if (p[0] === jy && p[1] === jm && p[2] === jd) return d;
      d.setUTCDate(d.getUTCDate() + 1);
    }
    return new Date(Date.UTC(jy, jm - 1, jd));
  }
  function gregorianToJalali(date) { return partsForDate(date); }
  function jalaliMonthLength(jy, jm) {
    var d = jalaliToGregorian(jy, jm, 1), n = 0;
    while (n < 32) {
      var p = partsForDate(d);
      if (p[0] !== jy || p[1] !== jm) break;
      n++; d.setUTCDate(d.getUTCDate() + 1);
    }
    return n;
  }
  var MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"];
  var DOW = ["ش", "ی", "د", "س", "چ", "پ", "ج"];

  function attachJalaliPicker(input) {
    if (input.dataset.jalaliBound) return;
    input.dataset.jalaliBound = "1";
    input.setAttribute("inputmode", "numeric");
    input.addEventListener("focus", function () {
      closePickers();
      var parts = toEn(input.value).split("/").map(Number);
      var nowJ = partsForDate(new Date(), "Asia/Tehran");
      var jy = parts[0] || nowJ[0], jm = parts[1] || nowJ[1];
      var picker = document.createElement("div");
      picker.className = "jalali-picker";
      // Keep picker clicks from reaching the document-level outside-click handler.
      // Navigation redraws the calendar and detaches the clicked button; without this,
      // the document handler treats that detached button as an outside click and closes it.
      picker.addEventListener("click", function (event) { event.stopPropagation(); });
      document.body.appendChild(picker);

      function positionPicker() {
        var rect = input.getBoundingClientRect();
        var box = picker.getBoundingClientRect();
        var margin = 8, gap = 4;
        // Use physical left/top coordinates; logical inline-start is mirrored in RTL.
        var maxLeft = Math.max(margin, window.innerWidth - box.width - margin);
        var left = Math.min(Math.max(rect.left, margin), maxLeft);
        var top = rect.bottom + gap;
        if (top + box.height > window.innerHeight - margin && rect.top - box.height - gap >= margin) {
          top = rect.top - box.height - gap;
        }
        picker.style.left = left + "px";
        picker.style.top = top + "px";
      }

      function render() {
        var len = jalaliMonthLength(jy, jm);
        var firstGreg = jalaliToGregorian(jy, jm, 1);
        var startDow = (firstGreg.getUTCDay() + 1) % 7; // شنبه=0
        var html = '<div class="jp-head"><button type="button" class="icon-btn" data-nav="-1">›</button>' +
          "<span>" + MONTHS[jm - 1] + " " + toFa(jy) + "</span>" +
          '<button type="button" class="icon-btn" data-nav="1">‹</button></div>';
        html += '<div class="jp-grid">' + DOW.map(function (d) { return '<span class="jp-dow">' + d + "</span>"; }).join("");
        for (var i = 0; i < startDow; i++) html += "<span></span>";
        for (var d = 1; d <= len; d++) {
          var isToday = (jy === nowJ[0] && jm === nowJ[1] && d === nowJ[2]);
          var isSel = (parts[0] === jy && parts[1] === jm && parts[2] === d);
          html += '<button type="button" class="jp-day' + (isToday ? " today" : "") + (isSel ? " selected" : "") + '" data-day="' + d + '">' + toFa(d) + "</button>";
        }
        html += "</div>";
        picker.innerHTML = html;
        picker.querySelectorAll("[data-nav]").forEach(function (b) {
          b.addEventListener("click", function () {
            jm += parseInt(b.getAttribute("data-nav"), 10);
            if (jm < 1) { jm = 12; jy -= 1; }
            if (jm > 12) { jm = 1; jy += 1; }
            render();
          });
        });
        picker.querySelectorAll("[data-day]").forEach(function (b) {
          b.addEventListener("click", function () {
            var d = parseInt(b.getAttribute("data-day"), 10);
            input.value = toFa(jy + "/" + String(jm).padStart(2, "0") + "/" + String(d).padStart(2, "0"));
            closePickers();
            input.dispatchEvent(new Event("input", {bubbles: true}));
          });
        });
        positionPicker();
      }
      render();
    });
  }
  function closePickers() {
    document.querySelectorAll(".jalali-picker").forEach(function (p) { p.remove(); });
  }
  // Close before the click handler redraws calendar contents; pointerdown sees the
  // original target still attached, unlike click after innerHTML replacement.
  document.addEventListener("pointerdown", function (e) {
    var target = e.target;
    if (!target.closest(".jalali-picker") && !target.classList.contains("jalali-input")) closePickers();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closePickers();
  });
  document.querySelectorAll(".jalali-input").forEach(attachJalaliPicker);
  // برای ردیف‌های پویا و مودال‌ها
  new MutationObserver(function () {
    document.querySelectorAll(".jalali-input").forEach(attachJalaliPicker);
  }).observe(document.body, {childList: true, subtree: true});

  /* ---------- بلادرنگ: SSE + fallback polling ---------- */
  var cfg = window.APP_CONFIG || {};
  var connStatus = document.getElementById("connStatus");
  function setConn(on) {
    if (!connStatus) return;
    var label = connStatus.querySelector(".conn-label");
    if (label) label.textContent = on ? "متصل" : "قطع — تلاش مجدد";
    connStatus.setAttribute("aria-label", on ? "اتصال زنده برقرار است" : "اتصال قطع شده؛ تلاش برای اتصال مجدد");
    connStatus.classList.toggle("off", !on);
  }
  function refreshAlarm() {
    var alarm = document.querySelector("[data-rt='alarm']");
    if (!alarm || !cfg.alarmUrl) return;
    fetch(cfg.alarmUrl).then(function (r) { return r.text(); }).then(function (html) {
      alarm.innerHTML = html;
    }).catch(function () {});
  }
  function refreshRealtimeZones() {
    refreshAlarm();
    var targets = Array.prototype.slice.call(document.querySelectorAll("[data-rt]:not([data-rt='alarm'])"));
    if (!targets.length || document.querySelector(".modal-backdrop:not([hidden])")) return;
    fetch(window.location.pathname + window.location.search, {headers: {"X-Requested-With": "XMLHttpRequest"}})
      .then(function (r) { if (!r.ok) throw new Error("refresh failed"); return r.text(); })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        targets.forEach(function (target) {
          var key = target.getAttribute("data-rt");
          var fresh = doc.querySelector('[data-rt="' + key + '"]');
          if (fresh) target.innerHTML = fresh.innerHTML;
        });
      }).catch(function () {});
  }

  var es = null, failCount = 0, fallbackTimer = null;
  // عبور از نیمه‌شب تهران باید وضعیت معوق را حتی بدون event دیتابیس دوباره محاسبه کند.
  var localDateKey = new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Tehran", year: "numeric", month: "2-digit", day: "2-digit"}).format(new Date());
  setInterval(function () {
    var nextKey = new Intl.DateTimeFormat("en-CA", {timeZone: "Asia/Tehran", year: "numeric", month: "2-digit", day: "2-digit"}).format(new Date());
    if (nextKey !== localDateKey) { localDateKey = nextKey; refreshRealtimeZones(); }
  }, 60000);
  function startFallback() {
    if (fallbackTimer) return;
    fallbackTimer = setInterval(refreshRealtimeZones, (cfg.fallbackPollSeconds || 20) * 1000);
  }
  function connectSSE() {
    if (!cfg.sseUrl || typeof EventSource === "undefined") { startFallback(); return; }
    try {
      es = new EventSource(cfg.sseUrl);
    } catch (e) { startFallback(); return; }
    es.onopen = function () { failCount = 0; setConn(true); };
    es.addEventListener("change", function (ev) {
      try {
        var data = JSON.parse(ev.data);
        if (data && data.type) refreshRealtimeZones();
      } catch (e) {}
    });
    es.addEventListener("resync", function () { refreshRealtimeZones(); });
    es.onerror = function () {
      failCount += 1;
      setConn(false);
      if (failCount >= 3) { startFallback(); }
    };
  }
  if (document.body && cfg.sseUrl) connectSSE();
})();
