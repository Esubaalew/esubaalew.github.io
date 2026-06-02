(function () {
  "use strict";

  var AUDIO_BASE = "/assets/audio/fidel/";
  var currentAudio = null;
  var longPressTimer = null;
  var longPressEl = null;

  var searchInput = document.getElementById("fidel-search");
  var searchMeta = document.getElementById("fidel-search-meta");
  var chartRoot = document.getElementById("fidel-chart-root");
  var lookalikeSelect = document.getElementById("fidel-lookalike");
  var fontSelect = document.getElementById("fidel-font");
  var slowmoCheck = document.getElementById("fidel-slowmo");
  var toast = document.getElementById("fidel-toast");
  var mouthPopover = document.getElementById("fidel-mouth-popover");
  var toastTimer = null;
  var tableHint = document.getElementById("fidel-table-hint");
  var tableHintDismiss = document.getElementById("fidel-table-hint-dismiss");
  var toolsToggle = document.getElementById("fidel-tools-toggle");
  var toolsPanel = document.getElementById("fidel-toolbar-tools");
  var mobileMq = window.matchMedia("(max-width: 640px)");
  var resizeTimer = null;
  var wasMobile = mobileMq.matches;

  function isMobile() {
    return mobileMq.matches;
  }

  function showToast(msg) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add("visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove("visible"); }, 2000);
  }

  function getSlowMo() {
    return slowmoCheck && slowmoCheck.checked;
  }

  function showMouthDiagram(src, caption) {
    if (!mouthPopover) return;
    mouthPopover.innerHTML =
      (caption ? '<p class="mouth-caption">' + caption + "</p>" : "") +
      '<img src="' + src + '" alt="' + (caption || "Mouth diagram") + '" />';
    mouthPopover.classList.add("visible");
    mouthPopover.setAttribute("aria-hidden", "false");
    setTimeout(function () {
      mouthPopover.classList.remove("visible");
      mouthPopover.setAttribute("aria-hidden", "true");
    }, 4000);
  }

  function playAudio(slug, ejective) {
    if (!slug) {
      showToast("Audio not available");
      return;
    }
    if (currentAudio) {
      currentAudio.pause();
      currentAudio = null;
    }
    var audio = new Audio(AUDIO_BASE + slug + ".mp3");
    audio.playbackRate = getSlowMo() || ejective === "true" ? 0.65 : 1;
    audio.onerror = function () { showToast("Audio not available"); };
    audio.play().catch(function () { showToast("Audio not available"); });
    currentAudio = audio;
    if (ejective === "true") {
      showMouthDiagram("/assets/fidel/mouth/ejective.svg", "Ejective: glottal pop");
    }
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    var ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); return Promise.resolve(); }
    catch (e) { return Promise.reject(e); }
    finally { document.body.removeChild(ta); }
  }

  function bindCells(root) {
    var cells = (root || document).querySelectorAll(".fidel-cell");
    cells.forEach(function (cell) {
      if (cell.dataset.bound) return;
      cell.dataset.bound = "1";
      cell.setAttribute("tabindex", "0");
      cell.setAttribute("role", "button");
      var ch = cell.getAttribute("data-char") || "";
      var roman = cell.getAttribute("data-roman") || "";
      cell.setAttribute("aria-label", "Play " + roman + ", " + ch + ". Shift+click to copy. Long-press to practice writing.");

      if (!cell.querySelector(".fidel-practice-btn")) {
        var practiceBtn = document.createElement("button");
        practiceBtn.type = "button";
        practiceBtn.className = "fidel-practice-btn";
        practiceBtn.setAttribute("aria-label", "Practice writing " + ch);
        practiceBtn.textContent = "\u270E";
        practiceBtn.addEventListener("click", function (e) {
          e.stopPropagation();
          if (window.FidelPractice && window.FidelPractice.openTrace) {
            window.FidelPractice.openTrace(ch);
          }
        });
        cell.appendChild(practiceBtn);
      }

      cell.addEventListener("click", function (e) {
        if (e.shiftKey) {
          copyText(ch).then(function () { showToast("Copied " + ch); });
          return;
        }
        document.querySelectorAll(".fidel-cell.fidel-playing").forEach(function (c) {
          c.classList.remove("fidel-playing");
        });
        cell.classList.add("fidel-playing");
        playAudio(cell.getAttribute("data-audio-slug"), cell.getAttribute("data-ejective"));
        setTimeout(function () { cell.classList.remove("fidel-playing"); }, 600);
      });

      cell.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          cell.click();
        }
      });

      cell.addEventListener("mousedown", function () {
        longPressEl = cell;
        longPressTimer = setTimeout(function () {
          if (window.FidelPractice && window.FidelPractice.openTrace) {
            window.FidelPractice.openTrace(cell.getAttribute("data-char"));
          }
        }, 600);
      });
      cell.addEventListener("mouseup", clearLongPress);
      cell.addEventListener("mouseleave", clearLongPress);
      cell.addEventListener("touchstart", function () {
        longPressEl = cell;
        longPressTimer = setTimeout(function () {
          if (window.FidelPractice && window.FidelPractice.openTrace) {
            window.FidelPractice.openTrace(cell.getAttribute("data-char"));
          }
        }, 600);
      }, { passive: true });
      cell.addEventListener("touchend", clearLongPress);
    });
  }

  function clearLongPress() {
    clearTimeout(longPressTimer);
    longPressEl = null;
  }

  function normalize(s) {
    return (s || "").toLowerCase().trim();
  }

  function getFamilyElements() {
    var els = [];
    document.querySelectorAll("[data-family]").forEach(function (el) {
      if (el.matches("tr, .fidel-grid-family, .fidel-list-item, details.fidel-list-item")) {
        els.push(el);
      }
    });
    return els;
  }

  function applyLookalikeFilter() {
    if (!lookalikeSelect) return;
    var opt = lookalikeSelect.options[lookalikeSelect.selectedIndex];
    var ids = (opt && opt.getAttribute("data-families") || "").split(",").filter(Boolean);
    var gid = lookalikeSelect.value;

    document.querySelectorAll(".fidel-lookalike-strip").forEach(function (s) {
      s.hidden = s.id !== "lookalike-" + gid || !gid;
    });

    if (gid === "h-triple") {
      showMouthDiagram("/assets/fidel/mouth/h-variant.svg", "H lookalikes: ሀ / ሐ / ኀ");
    }

    getFamilyElements().forEach(function (el) {
      var fid = el.getAttribute("data-family") || "";
      if (!ids.length) {
        el.classList.remove("fidel-dimmed");
      } else {
        el.classList.toggle("fidel-dimmed", ids.indexOf(fid) === -1);
      }
    });
  }

  function runSearch() {
    var query = normalize(searchInput ? searchInput.value : "");
    var familyEls = getFamilyElements();
    var visible = 0;

    familyEls.forEach(function (el) {
      var match = !query || normalize(el.textContent).indexOf(query) !== -1;
      el.classList.toggle("fidel-hidden", !match);
      if (match) visible++;
    });

    document.querySelectorAll(".fidel-cell").forEach(function (cell) {
      var ds = normalize(cell.getAttribute("data-search"));
      cell.classList.toggle("fidel-match", query && ds.indexOf(query) !== -1);
    });

    if (searchMeta) {
      if (!query) searchMeta.textContent = "";
      else if (visible === 0) searchMeta.textContent = "No matching families.";
      else searchMeta.textContent = visible + " families shown";
    }
  }

  function updateTableHint(view) {
    if (!tableHint) return;
    var dismissed = false;
    try { dismissed = localStorage.getItem("fidel-table-hint-dismissed") === "1"; } catch (e) {}
    var show = isMobile() && view === "table" && !dismissed;
    tableHint.hidden = !show;
  }

  function setView(view) {
    if (chartRoot) chartRoot.setAttribute("data-view", view);
    document.querySelectorAll(".fidel-view-btns .btn").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-view") === view);
    });
    updateTableHint(view);
    try { localStorage.setItem("fidel-view", view); } catch (e) {}
  }

  function applyInitialView() {
    var savedView = null;
    try { savedView = localStorage.getItem("fidel-view"); } catch (e) {}
    if (isMobile() && (!savedView || savedView === "table")) {
      setView("grid");
    } else if (savedView) {
      setView(savedView);
    } else {
      updateTableHint("table");
    }
  }

  function handleBreakpointChange() {
    var nowMobile = isMobile();
    var currentView = chartRoot ? chartRoot.getAttribute("data-view") : "table";
    if (nowMobile !== wasMobile) {
      if (nowMobile && currentView === "table") {
        setView("grid");
      } else if (!nowMobile) {
        var savedView = null;
        try { savedView = localStorage.getItem("fidel-view"); } catch (e) {}
        if (savedView) setView(savedView);
      }
      wasMobile = nowMobile;
    } else {
      updateTableHint(currentView);
    }
  }

  function setFont(font) {
    document.body.className = document.body.className.replace(/fidel-font-\w+/g, "").trim();
    document.body.classList.add("fidel-font-" + font);
    try { localStorage.setItem("fidel-font", font); } catch (e) {}
  }

  document.querySelectorAll(".fidel-view-btns .btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      setView(btn.getAttribute("data-view"));
    });
  });

  if (lookalikeSelect) {
    lookalikeSelect.addEventListener("change", applyLookalikeFilter);
  }

  if (fontSelect) {
    fontSelect.addEventListener("change", function () { setFont(fontSelect.value); });
  }

  var debounceTimer;
  if (searchInput) {
    searchInput.addEventListener("input", function () {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runSearch, 150);
    });
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        searchInput.value = "";
        runSearch();
      }
    });
  }

  if (tableHintDismiss) {
    tableHintDismiss.addEventListener("click", function () {
      try { localStorage.setItem("fidel-table-hint-dismissed", "1"); } catch (e) {}
      if (tableHint) tableHint.hidden = true;
    });
  }

  if (toolsToggle && toolsPanel) {
    toolsToggle.addEventListener("click", function () {
      var open = toolsPanel.classList.toggle("open");
      toolsToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  if (mobileMq.addEventListener) {
    mobileMq.addEventListener("change", handleBreakpointChange);
  } else if (mobileMq.addListener) {
    mobileMq.addListener(handleBreakpointChange);
  }
  window.addEventListener("orientationchange", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(handleBreakpointChange, 200);
  });
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(handleBreakpointChange, 200);
  });

  try {
    applyInitialView();
    var savedFont = localStorage.getItem("fidel-font");
    if (savedFont && fontSelect) {
      fontSelect.value = savedFont;
      setFont(savedFont);
    }
    if (localStorage.getItem("fidel-slowmo") === "1" && slowmoCheck) {
      slowmoCheck.checked = true;
    }
  } catch (e) {}

  if (slowmoCheck) {
    slowmoCheck.addEventListener("change", function () {
      try { localStorage.setItem("fidel-slowmo", slowmoCheck.checked ? "1" : "0"); } catch (e) {}
    });
  }

  bindCells(document);
  window.FidelCore = { playAudio: playAudio, showToast: showToast, bindCells: bindCells };
})();
