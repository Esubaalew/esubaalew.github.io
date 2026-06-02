(function () {
  "use strict";

  var data = window.FIDEL_DATA || { letters: [], lookalike_groups: [] };
  var flashModal = document.getElementById("fidel-modal-flash");
  var traceModal = document.getElementById("fidel-modal-trace");
  var nameModal = document.getElementById("fidel-modal-name");
  var flashCard = document.getElementById("flash-card");
  var flashFace = document.getElementById("flash-card-face");
  var flashStats = document.getElementById("flash-stats");
  var flashFlipped = false;
  var deck = [];
  var deckIndex = 0;
  var seen = 0;
  var correct = 0;
  var traceChar = "";
  var traceCharLabel = document.getElementById("fidel-trace-char");
  var canvas = document.getElementById("fidel-trace-canvas");
  var ctx = canvas ? canvas.getContext("2d") : null;
  var drawing = false;
  var canvasSize = 320;

  function themeColor(name, fallback) {
    var val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return val || fallback;
  }

  function resizeTraceCanvas() {
    if (!canvas || !ctx) return;
    var wrap = canvas.parentElement;
    var max = 320;
    if (window.matchMedia("(max-width: 640px)").matches) {
      max = Math.min(window.innerWidth - 32, Math.floor(window.innerHeight * 0.42));
    } else if (wrap) {
      max = Math.min(wrap.clientWidth, 320);
    }
    canvasSize = Math.max(240, max);
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(canvasSize * dpr);
    canvas.height = Math.floor(canvasSize * dpr);
    canvas.style.width = canvasSize + "px";
    canvas.style.height = canvasSize + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function openModal(modal) {
    if (!modal) return;
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("fidel-modal-open");
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    if (!document.querySelector(".fidel-modal-overlay.open")) {
      document.body.classList.remove("fidel-modal-open");
    }
  }

  document.querySelectorAll(".fidel-modal-close").forEach(function (btn) {
    btn.addEventListener("click", function () {
      closeModal(btn.closest(".fidel-modal-overlay"));
    });
  });

  document.querySelectorAll(".fidel-modal-overlay").forEach(function (overlay) {
    overlay.addEventListener("click", function (e) {
      if (e.target === overlay) closeModal(overlay);
    });
  });

  function shuffle(arr) {
    var a = arr.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }

  function buildDeck(filter) {
    var letters = data.letters || [];
    if (filter === "ejective") {
      letters = letters.filter(function (l) { return l.ejective; });
    }
    return shuffle(letters);
  }

  function renderFlashFace(item, flipped, showRomanFront) {
    if (!flashFace || !item) return;
    if (!flipped) {
      if (showRomanFront) {
        flashFace.innerHTML =
          '<span class="flash-roman">' + item.roman + "</span>";
      } else {
        flashFace.innerHTML =
          '<span class="flash-char">' + item.char + "</span>";
      }
    } else {
      flashFace.innerHTML =
        '<span class="flash-char">' + item.char + "</span>" +
        '<span class="flash-roman">(' + item.roman + ")</span>";
    }
  }

  function showFlashcard() {
    if (!deck.length) deck = buildDeck(document.getElementById("flash-deck").value);
    if (!deck.length) return;
    var item = deck[deckIndex % deck.length];
    seen++;
    flashFlipped = false;
    flashCard.classList.remove("flipped");
    renderFlashFace(item, false, document.getElementById("flash-show-roman").checked);
    flashStats.textContent = "Seen: " + seen + " · Correct: " + correct;
    flashCard._currentItem = item;
  }

  document.getElementById("fidel-btn-flashcards").addEventListener("click", function () {
    deck = buildDeck(document.getElementById("flash-deck").value);
    deckIndex = 0;
    seen = 0;
    correct = 0;
    showFlashcard();
    openModal(flashModal);
  });

  document.getElementById("flash-deck").addEventListener("change", function () {
    deck = buildDeck(this.value);
    deckIndex = 0;
    showFlashcard();
  });

  document.getElementById("flash-show-roman").addEventListener("change", function () {
    if (flashCard._currentItem && !flashFlipped) {
      renderFlashFace(flashCard._currentItem, false, this.checked);
    }
  });

  flashCard.addEventListener("click", function () {
    if (!flashCard._currentItem) return;
    flashFlipped = !flashFlipped;
    flashCard.classList.toggle("flipped", flashFlipped);
    renderFlashFace(
      flashCard._currentItem,
      flashFlipped,
      document.getElementById("flash-show-roman").checked
    );
  });

  document.getElementById("flash-next").addEventListener("click", function () {
    deckIndex++;
    showFlashcard();
  });

  document.getElementById("flash-correct").addEventListener("click", function () {
    correct++;
    deckIndex++;
    showFlashcard();
  });

  document.getElementById("flash-wrong").addEventListener("click", function () {
    deckIndex++;
    showFlashcard();
  });

  function drawGhostLetter(ch) {
    if (!ctx || !canvas) return;
    var dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, canvasSize, canvasSize);
    ctx.fillStyle = themeColor("--color-text-tertiary", "#888");
    ctx.globalAlpha = 0.28;
    ctx.font = Math.round(canvasSize * 0.72) + "px EthiopicLeTewahedo, TesfaUnicode, AddisAbebaUnicode, serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(ch, canvasSize / 2, canvasSize / 2 + canvasSize * 0.02);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = themeColor("--color-accent", "#7c5cff");
    ctx.lineWidth = Math.max(2.5, canvasSize / 100);
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
  }

  function getCanvasPos(e) {
    var rect = canvas.getBoundingClientRect();
    var clientX = e.touches ? e.touches[0].clientX : e.clientX;
    var clientY = e.touches ? e.touches[0].clientY : e.clientY;
    return {
      x: (clientX - rect.left) * (canvasSize / rect.width),
      y: (clientY - rect.top) * (canvasSize / rect.height),
    };
  }

  function startDraw(e) {
    e.preventDefault();
    drawing = true;
    var p = getCanvasPos(e);
    ctx.beginPath();
    ctx.moveTo(p.x, p.y);
  }

  function moveDraw(e) {
    if (!drawing) return;
    e.preventDefault();
    var p = getCanvasPos(e);
    ctx.lineTo(p.x, p.y);
    ctx.stroke();
  }

  function endDraw() { drawing = false; }

  if (canvas) {
    canvas.addEventListener("mousedown", startDraw);
    canvas.addEventListener("mousemove", moveDraw);
    canvas.addEventListener("mouseup", endDraw);
    canvas.addEventListener("mouseleave", endDraw);
    canvas.addEventListener("touchstart", startDraw, { passive: false });
    canvas.addEventListener("touchmove", moveDraw, { passive: false });
    canvas.addEventListener("touchend", endDraw);
  }

  document.getElementById("trace-clear").addEventListener("click", function () {
    drawGhostLetter(traceChar);
  });

  document.getElementById("trace-done").addEventListener("click", function () {
    closeModal(traceModal);
  });

  function openTrace(ch) {
    traceChar = ch || "ሀ";
    if (traceCharLabel) {
      traceCharLabel.textContent = traceChar;
      traceCharLabel.setAttribute("aria-hidden", "false");
    }
    resizeTraceCanvas();
    drawGhostLetter(traceChar);
    openModal(traceModal);
  }

  window.addEventListener("resize", function () {
    if (traceModal && traceModal.classList.contains("open")) {
      resizeTraceCanvas();
      drawGhostLetter(traceChar);
    }
  });

  document.getElementById("fidel-btn-name").addEventListener("click", function () {
    openModal(nameModal);
  });

  var romanMap = {};
  var romanKeys = [];
  (data.letters || []).forEach(function (l) {
    var r = (l.roman || "").toLowerCase();
    if (r && !romanMap[r]) {
      romanMap[r] = l;
      romanKeys.push(r);
    }
  });
  romanKeys.sort(function (a, b) { return b.length - a.length; });

  var digraphs = ["ts'", "ch'", "t'", "p'", "sh", "ch", "ny", "zh", "kh", "q"];

  function buildName(input) {
    var s = input.toLowerCase().replace(/[^a-z']/g, "");
    var result = [];
    var chips = [];
    var i = 0;
    while (i < s.length) {
      var matched = false;
      var candidates = digraphs.concat(romanKeys);
      candidates.sort(function (a, b) { return b.length - a.length; });
      for (var c = 0; c < candidates.length; c++) {
        var key = candidates[c];
        if (s.indexOf(key, i) === i && romanMap[key]) {
          result.push(romanMap[key].char);
          chips.push(romanMap[key]);
          i += key.length;
          matched = true;
          break;
        }
      }
      if (!matched) i++;
    }
    return { text: result.join(""), chips: chips };
  }

  var nameInput = document.getElementById("fidel-name-input");
  var nameResult = document.getElementById("fidel-name-result");
  var nameChips = document.getElementById("fidel-name-chips");

  if (nameInput) {
    nameInput.addEventListener("input", function () {
      var out = buildName(nameInput.value);
      nameResult.textContent = out.text || "—";
      nameChips.innerHTML = "";
      out.chips.forEach(function (chip) {
        var el = document.createElement("button");
        el.type = "button";
        el.className = "fidel-cell";
        el.setAttribute("data-char", chip.char);
        el.setAttribute("data-audio-slug", chip.audio_slug || "");
        el.innerHTML = "<span class='fidel-glyph'>" + chip.char + "</span><span class='fidel-roman'>(" + chip.roman + ")</span>";
        el.addEventListener("click", function () {
          if (window.FidelCore) window.FidelCore.playAudio(chip.audio_slug, chip.ejective ? "true" : "false");
        });
        nameChips.appendChild(el);
      });
    });
  }

  window.FidelPractice = { openTrace: openTrace };
})();
