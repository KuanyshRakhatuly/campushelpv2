// CampusHelp — небольшой прогрессивный JS. Сайт работает и без него.
(function () {
  "use strict";

  // Мобильное меню
  var toggle = document.querySelector("[data-menu-toggle]");
  var sidebar = document.querySelector(".sidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", function () {
      var open = sidebar.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (e) {
      if (sidebar.classList.contains("open") && !sidebar.contains(e.target) && !toggle.contains(e.target)) {
        sidebar.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  function debounce(fn, ms) {
    var t;
    return function () {
      var args = arguments;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(null, args); }, ms);
    };
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // Форма обращения: подсказки статей базы знаний + автоопределение категории
  var form = document.querySelector("[data-ticket-form]");
  if (form) {
    var subject = form.querySelector("#id_subject");
    var description = form.querySelector("#id_description");
    var category = form.querySelector("#id_category");
    var kbBox = document.querySelector("[data-kb-hints]");
    var kbList = document.querySelector("[data-kb-list]");
    var aiBox = document.querySelector("[data-ai-hint]");
    var aiLabel = document.querySelector("[data-ai-label]");
    var aiApply = document.querySelector("[data-ai-apply]");
    var suggested = null;

    var lookupKb = debounce(function () {
      var q = subject.value.trim();
      if (q.length < 4) { kbBox.hidden = true; return; }
      fetch(form.dataset.kbUrl + "?q=" + encodeURIComponent(q), { headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (!data.results || !data.results.length) { kbBox.hidden = true; return; }
          kbList.innerHTML = data.results.map(function (a) {
            return '<li><a href="' + escapeHtml(a.url) + '" target="_blank" rel="noopener">' + escapeHtml(a.title) + "</a>" +
              (a.summary ? '<div class="meta">' + escapeHtml(a.summary) + "</div>" : "") + "</li>";
          }).join("");
          kbBox.hidden = false;
        }).catch(function () { kbBox.hidden = true; });
    }, 350);

    var lastClassified = "";
    var lookupCategory = debounce(function () {
      var text = (subject.value + "\n" + description.value).slice(0, 1500);
      if (text.trim().length < 12 || category.value) { aiBox.hidden = true; return; }
      if (text === lastClassified) return;  // не платим за повторный вызов модели с тем же текстом
      lastClassified = text;
      var body = new FormData();
      body.append("text", text);
      body.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
      // POST, а не GET: текст обращения не должен попадать в URL и access-логи
      fetch(form.dataset.classifyUrl, { method: "POST", body: body, headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (!data.category) { aiBox.hidden = true; suggested = null; return; }
          suggested = data.category;
          aiLabel.textContent = data.label + " · SLA " + data.sla_hours + " " + (form.dataset.hoursLabel || "h");
          aiBox.hidden = false;
        }).catch(function () { aiBox.hidden = true; });
    }, 1200);

    subject.addEventListener("input", lookupKb);
    subject.addEventListener("input", lookupCategory);
    description.addEventListener("input", lookupCategory);
    category.addEventListener("change", function () { if (category.value) aiBox.hidden = true; });
    if (aiApply) {
      aiApply.addEventListener("click", function () {
        if (suggested) { category.value = String(suggested); aiBox.hidden = true; }
      });
    }
  }

  // Шаблоны ответов сотрудника
  document.querySelectorAll("[data-canned]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = document.querySelector("#id_body");
      if (target) { target.value = btn.dataset.canned; target.focus(); }
    });
  });

  // Чат: прокрутка вниз
  var chat = document.querySelector("[data-chat]");
  if (chat) chat.scrollTop = chat.scrollHeight;
})();
