/* Shared UI polish: semantic SVG actions, page navigation skeleton, Persian Driver.js tours. */
(function () {
  "use strict";

  var ICONS = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    search: '<circle cx="10.8" cy="10.8" r="6.4"/><path d="m16 16 4.5 4.5"/>',
    clear: '<path d="m4 7 16 0M10 11v6M14 11v6M6 7l1 14h10l1-14M9 7V4h6v3"/>',
    edit: '<path d="m4 16.5-.8 4.3 4.3-.8L19.7 7.8a2.1 2.1 0 0 0-3-3Z"/><path d="m14.8 6.7 2.9 2.9"/>',
    print: '<path d="M7 8V3.5h10V8M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2"/><path d="M7 14h10v6.5H7zM17.5 11.5h.01"/>',
    download: '<path d="M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5M4 16v4h16v-4"/>',
    upload: '<path d="M12 20.5v-11M7.5 13 12 8.5l4.5 4.5M4 8V4h16v4"/>',
    eye: '<path d="M2.5 12s3.3-6 9.5-6 9.5 6 9.5 6-3.3 6-9.5 6-9.5-6-9.5-6Z"/><circle cx="12" cy="12" r="2.6"/>',
    eyeOff: '<path d="m3 3 18 18M10.6 6.2A10 10 0 0 1 12 6c6.2 0 9.5 6 9.5 6a16 16 0 0 1-3 3.7M6.2 6.2C3.8 7.8 2.5 12 2.5 12s3.3 6 9.5 6c1 0 1.9-.2 2.7-.5"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
    trash: '<path d="M4 7h16M10 11v6M14 11v6M6.5 7l1 14h9l1-14M9 7V4h6v3"/>',
    undo: '<path d="M9 14 4 9l5-5"/><path d="M4.5 9H14a6 6 0 0 1 0 12h-2"/>',
    switch: '<path d="M7 7h10a5 5 0 0 1 0 10H7A5 5 0 0 1 7 7Z"/><circle cx="7" cy="12" r="3"/>',
    power: '<path d="M12 3v9M6.2 5.6a8 8 0 1 0 11.6 0"/>',
    close: '<path d="m6 6 12 12M18 6 6 18"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    file: '<path d="M6 3.5h8l4 4V20H6z"/><path d="M14 3.5v4h4M9 12h6M9 16h6"/>',
    receipt: '<path d="M6 3.5h12v17l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    money: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M12 8v8M15 10.5c0-1-1.1-1.7-3-1.7s-3 .7-3 1.7 1.1 1.5 3 1.5 3 .7 3 1.7-1.1 1.7-3 1.7-3-.7-3-1.7"/>',
    login: '<path d="M10 5H5v14h5M14 8l4 4-4 4M8 12h10"/>',
    logout: '<path d="M14 5h5v14h-5M10 8l-4 4 4 4M6 12h10"/>',
    send: '<path d="m3 11 18-8-6 18-3.5-7.5L3 11Z"/><path d="m11.5 13.5 4-4"/>',
    restore: '<path d="M4 8V3.5M4 8h4.5"/><path d="M5 8a8 8 0 1 1-1 6"/><path d="M12 8v4l3 2"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M7.5 3.5v3M16.5 3.5v3M3.5 9h17"/>',
    user: '<circle cx="12" cy="8" r="3.2"/><path d="M5 20v-1.2a7 7 0 0 1 14 0V20z"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.7 9a2.4 2.4 0 1 1 4.4 1.3c-1 1.2-2.1 1.3-2.1 3M12 17h.01"/>'
  };

  function chooseIcon(label, el) {
    var t = (label || "").replace(/\s+/g, " ").trim();
    if (/چاپ/.test(t)) return ICONS.print;
    if (/دانلود|خروجی|دریافت/.test(t)) return ICONS.download;
    if (/تأیید|تایید|ذخیره|ثبت قطعی|ورود$/.test(t)) return /ورود$/.test(t) ? ICONS.login : ICONS.check;
    if (/افزودن|ساخت|ایجاد|ثبت بیمه جدید|شروع ثبت/.test(t)) return ICONS.plus;
    if (/ثبت پرداخت/.test(t)) return ICONS.money;
    if (/جستجو|فیلتر|نمایش$/.test(t)) return ICONS.search;
    if (/پاک‌کردن|پاک کردن|پاک‌کردن فیلتر/.test(t)) return ICONS.close;
    if (/حذف/.test(t)) return ICONS.trash;
    if (/ابطال|برگشت/.test(t)) return ICONS.undo;
    if (/غیرفعال|فعال‌سازی/.test(t)) return ICONS.power;
    if (/فعال$/.test(t)) return ICONS.check;
    if (/تغییر وضعیت/.test(t)) return ICONS.switch;
    if (/ویرایش/.test(t)) return ICONS.edit;
    if (/بازیابی/.test(t)) return ICONS.restore;
    if (/رد درخواست|انصراف|لغو|بستن|مخفی/.test(t)) return ICONS.close;
    if (/نمایش$/.test(t)) return ICONS.eye;
    if (/باز کردن پرونده|مشاهده|جزئیات|پرونده/.test(t)) return ICONS.file;
    if (/رسید/.test(t)) return ICONS.receipt;
    if (/درخواست/.test(t)) return ICONS.send;
    if (/بازگشت|برگشت به فهرست/.test(t)) return ICONS.arrow;
    if (/راهنما/.test(t)) return ICONS.help;
    if (el.matches("a.btn, .table-action, .empty-action, .nav-group-items a, .lookup-item")) return ICONS.arrow;
    if (el.matches("button.btn, button[type='submit']")) return ICONS.check;
    return null;
  }

  function makeIcon(path, cls) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.setAttribute("class", cls || "action-icon");
    svg.innerHTML = path;
    return svg;
  }

  function enhanceIcon(el) {
    if (!el || el.querySelector("svg") || el.classList.contains("icon-btn") || el.hasAttribute("data-no-icon")) return;
    var label = (el.getAttribute("aria-label") || el.textContent || "").replace(/\s+/g, " ").trim();
    var path = chooseIcon(label, el);
    if (!path) return;
    /* Remove legacy text plus/arrow glyphs; render action pictograms only as SVG. */
    Array.prototype.forEach.call(el.childNodes, function (node) {
      if (node.nodeType === Node.TEXT_NODE) node.textContent = node.textContent.replace(/^\s*[+←→]\s*/, "");
    });
    el.insertBefore(makeIcon(path), el.firstChild);
  }

  function enhanceIcons(root) {
    if (!root || root.nodeType !== 1 && root !== document) return;
    if (root.matches && root.matches("button:not(.icon-btn), a.btn, .table-action, .empty-action, .nav-group-items a, .lookup-item")) enhanceIcon(root);
    root.querySelectorAll("button:not(.icon-btn), a.btn, .table-action, .empty-action, .nav-group-items a, .lookup-item").forEach(enhanceIcon);
  }

  function setupTours() {
    var driverApi = window.driver && window.driver.js && window.driver.js.driver;
    var triggers = document.querySelectorAll("[data-tour-trigger]");
    if (!triggers.length || typeof driverApi !== "function") return;

    var helpMenu = document.getElementById("tourMenu");
    var menuToggle = document.getElementById("tourMenuToggle");
    if (menuToggle && helpMenu) {
      menuToggle.addEventListener("click", function () {
        var open = helpMenu.hidden;
        helpMenu.hidden = !open;
        menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
        if (open) helpMenu.querySelector("button")?.focus();
      });
      document.addEventListener("pointerdown", function (event) {
        if (!event.target.closest(".tour-menu-wrap")) {
          helpMenu.hidden = true;
          menuToggle.setAttribute("aria-expanded", "false");
        }
      });
      document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && !helpMenu.hidden) {
          helpMenu.hidden = true;
          menuToggle.setAttribute("aria-expanded", "false");
          menuToggle.focus();
        }
      });
    }

    function visible(selector) {
      var node = document.querySelector(selector);
      if (!node || !node.getClientRects().length) return null;
      var style = getComputedStyle(node);
      return style.display === "none" || style.visibility === "hidden" ? null : node;
    }

    function tourSteps(mode) {
      var steps = [];
      function add(selector, title, description, side) {
        var el = visible(selector);
        if (!el) return;
        steps.push({element: el, popover: {title: title, description: description, side: side || "bottom", align: "start"}});
      }
      var page = document.body.getAttribute("data-page") || "page";
      if (mode === "full") {
        steps.push({popover: {title: "خوش آمدید", description: "این تور خیلی کوتاه است: از منوی کناری وارد بخش‌ها شوید، محتوای همان بخش را در ناحیهٔ اصلی ببینید و هر زمان لازم شد از راهنمای همان صفحه کمک بگیرید.", side: "over", align: "center"}});
        add("#sidebar", "راه‌های اصلی", "از این منو به داشبورد، ثبت بیمه، بیمه‌گذاران، اقساط، چک‌ها، ضمانت‌ها و گزارش‌ها بروید.", "left");
        add(".topbar", "نوار ابزار", "عنوان صفحه، راهنما، وضعیت اتصال، تغییر تم و خروج در یک جای ثابت قرار دارند.", "bottom");
        add("#pageContent", "ناحیهٔ کار", "اطلاعات و فرم‌های همین صفحه اینجا هستند. فقط این قسمت اسکرول می‌شود؛ سربرگ و منو سر جای خود می‌مانند.", "top");
        if (menuToggle) steps.push({element: menuToggle, popover: {title: "راهنمای ادامه", description: "برای جزئیات هر کار، راهنمای همان صفحه را باز کنید. دکمهٔ راهنما در تمام صفحه‌های کاری در دسترس است.", side: "bottom"}});
        return steps;
      }

      if (page === "login") {
        add(".login-brand", "ورود به دفتر", "نام کاربری و رمز اختصاصی خودتان را وارد کنید؛ اطلاعات ورود را با همکاران به اشتراک نگذارید.");
        add("input[name='username']", "نام کاربری", "نام کاربری را دقیقاً همان‌طور که مدیر دفتر داده وارد کنید.");
        add("#passwordInput", "رمز عبور", "رمز را وارد کنید. دکمهٔ نمایش فقط برای بررسی تایپ شماست.");
        add("button[type='submit']", "ورود", "برای باز کردن فضای کاری امن، دکمهٔ ورود را بزنید.");
        return steps;
      }

      add("#sidebar", "منوی کناری", "برای رفتن به بخش‌های اصلی از همین منو استفاده کنید. بخش انتخاب‌شده با رنگ ملایم مشخص می‌شود.", "left");
      add(".topbar", "نوار بالای صفحه", "عنوان این صفحه و دسترسی به راهنما و تم در این قسمت است.");
      if (page === "dashboard") {
        add("#dashboardGreeting", "شروع کار", "اینجا خلاصهٔ دفتر و میانبرهای کارهای رایج را می‌بینید.");
        add(".stat-row", "آمار خلاصه", "این اعداد از اطلاعات واقعی ثبت‌شده در دفتر می‌آیند.");
        add(".latest-card", "آخرین ثبت‌ها", "برای باز کردن پرونده، روی جزئیات همان ردیف بزنید.");
        add(".quick-panel", "دسترسی سریع", "میانبرها شما را مستقیم به ثبت بیمه، جست‌وجوی مشتری و گزارش‌ها می‌برند.");
      } else if (page === "insurance_new") {
        add("#insuranceForm", "فرم ثبت بیمه", "فرم را از بالا به پایین پر کنید. فقط فیلدهای ضروری ستاره دارند.");
        add("#nationalCodeInput", "اول کد ملی", "کد ملی ۱۰ رقمی را وارد کنید؛ اگر پرونده‌ای موجود باشد، پیش از ساخت دوباره به شما خبر می‌دهیم.");
        add("#groupSelect", "انتخاب نوع بیمه", "ابتدا گروه و سپس نوع بیمه را انتخاب کنید. شرکت فعال برای ثبت جدید بیمه ایران است.");
        add("#amountInput", "مبلغ به ریال", "مبلغ‌ها را به ریال بنویسید؛ تبدیل به تومان انجام ندهید.");
        add(".radio-row", "روش پرداخت", "نقدی، قسطی یا چک را انتخاب کنید تا فیلدهای مرتبط را ببینید.");
        add("#submitBtn", "بررسی و ثبت", "قبل از ثبت قطعی، مبلغ‌ها و اطلاعات بیمه‌گذار را یک‌بار بازبینی کنید.");
      } else if (page.indexOf("customer_lookup") >= 0 || page.indexOf("lookup") >= 0) {
        add("#lookupForm", "جست‌وجوی بیمه‌گذار", "کد ملی را وارد کنید؛ جست‌وجو زنده انجام می‌شود و کد ملی در نشانی صفحه قرار نمی‌گیرد.");
        add("#nationalCodeSearch", "کد ملی", "۱۰ رقم را با صفحه‌کلید عددی وارد کنید.");
        add("#lookupResult", "نتیجه‌ها", "برای باز کردن پرونده، روی نام فرد بزنید. اگر پیدا نشد، مسیر ثبت جدید نشان داده می‌شود.");
      } else {
        var heading = visible(".content h1, .content h2");
        if (heading) steps.push({element: heading, popover: {title: "این بخش", description: "عنوان و توضیح‌های صفحه را بخوانید؛ موارد اصلی در کارت‌ها و جدول‌های زیر آمده‌اند.", side: "bottom", align: "start"}});
        add(".content form", "فیلتر یا فرم", "فیلدها را تکمیل کنید و دکمهٔ کنار فرم را برای اجرا بزنید.");
        add(".content table", "فهرست اطلاعات", "برای دیدن عملیات هر مورد، ستون عملیات همان ردیف را بررسی کنید.");
        add("[data-open-status], [data-open-payment], [data-open-reverse]", "عملیات هر ردیف", "دکمه‌های وضعیت و پرداخت فقط روی همان ردیف اثر می‌گذارند. عملیات حساس کارمند برای تأیید مدیر فرستاده می‌شود.");
        add(".hint", "راهنما", "نکته‌های کوتاه کنار فرم یا پایین فهرست را بخوانید؛ آن‌ها شرایط این بخش را توضیح می‌دهند.");
      }
      return steps;
    }

    triggers.forEach(function (trigger) {
      trigger.addEventListener("click", function () {
        var mode = trigger.getAttribute("data-tour-mode") || "page";
        if (helpMenu) helpMenu.hidden = true;
        if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");
        var steps = tourSteps(mode);
        if (!steps.length) return;
        var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        var tour = driverApi({
          animate: !reduceMotion,
          allowClose: true,
          overlayOpacity: .68,
          showProgress: true,
          progressText: "{{current}} از {{total}}",
          nextBtnText: "بعدی",
          prevBtnText: "قبلی",
          doneBtnText: "تمام",
          popoverClass: "fa-tour-popover",
          steps: steps
        });
        tour.drive();
      });
    });
  }

  function setupNavigationSkeleton() {
    var skeleton = document.getElementById("pageSkeleton");
    if (!skeleton) return;
    var timer = null;
    document.addEventListener("click", function (event) {
      var link = event.target.closest("a[href]");
      if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (link.target === "_blank" || link.hasAttribute("download") || link.hasAttribute("data-no-skeleton")) return;
      var url;
      try { url = new URL(link.href, window.location.href); } catch (_) { return; }
      if (url.origin !== window.location.origin || url.pathname === window.location.pathname && url.search === window.location.search) return;
      clearTimeout(timer);
      timer = setTimeout(function () { skeleton.hidden = false; }, 110);
    });
    window.addEventListener("pagehide", function () { clearTimeout(timer); });
  }

  function init() {
    enhanceIcons(document);
    setupTours();
    setupNavigationSkeleton();
    var observer = new MutationObserver(function (records) {
      records.forEach(function (record) {
        record.addedNodes.forEach(function (node) {
          if (node.nodeType === 1) enhanceIcons(node);
        });
      });
    });
    if (document.body) observer.observe(document.body, {childList: true, subtree: true});
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, {once: true});
  else init();
})();
