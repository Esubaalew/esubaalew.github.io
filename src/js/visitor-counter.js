(function () {
  var LABELS = ["Today", "Yesterday", "This week", "This month", "All"];

  function important(el, prop, value) {
    el.style.setProperty(prop, value, "important");
  }

  function fallback(root) {
    var row = root.querySelector(".visitor-counter-row");
    if (row) return row;
    row = document.createElement("div");
    row.className = "visitor-counter-row";
    LABELS.forEach(function (label) {
      var item = document.createElement("span");
      item.className = "visitor-stat";
      var name = document.createElement("span");
      name.textContent = label;
      var value = document.createElement("b");
      value.textContent = "—";
      item.appendChild(name);
      item.appendChild(value);
      row.appendChild(item);
    });
    root.appendChild(row);
    return row;
  }

  function flatten(root) {
    var preview = root.querySelector("#LTF_Cont");
    if (preview) important(preview, "display", "none");

    var box = root.querySelector("[id^='LTF_STC_BOX_']");
    if (!box) {
      fallback(root);
      return;
    }

    var hold = root.querySelector(".visitor-counter-row");
    if (hold) hold.remove();

    var wrap = box.parentElement;
    if (wrap && wrap !== root) {
      important(wrap, "max-width", "none");
      important(wrap, "width", "auto");
      important(wrap, "display", "block");
    }
    if (box.firstElementChild) important(box.firstElementChild, "display", "none");
    important(box, "background", "transparent");
    important(box, "padding", "0");
    important(box, "width", "auto");
    important(box, "border-radius", "0");

    var inner = box.children[1];
    if (!inner) return;
    important(inner, "display", "flex");
    important(inner, "flex-direction", "row");
    important(inner, "flex-wrap", "wrap");
    important(inner, "align-items", "baseline");
    important(inner, "gap", "0.35rem 1.25rem");
    important(inner, "background", "transparent");
    important(inner, "padding", "0");
    important(inner, "border-radius", "0");

    Array.prototype.forEach.call(inner.children, function (row) {
      if (!row.querySelector || !row.querySelector("[id^='LTF_STC_V_']")) {
        important(row, "display", "none");
        return;
      }
      important(row, "display", "inline-flex");
      important(row, "align-items", "baseline");
      important(row, "gap", "0.35rem");
      important(row, "padding", "0");
      important(row, "margin", "0");
      important(row, "border", "none");
      important(row, "color", "var(--color-text-tertiary)");
      important(row, "font-family", "inherit");
      important(row, "font-size", "0.85rem");
      var icon = row.querySelector("span");
      if (icon && icon.id.indexOf("LTF_STC_V_") !== 0) important(icon, "display", "none");
      var value = row.querySelector("[id^='LTF_STC_V_']");
      if (value) {
        important(value, "float", "none");
        important(value, "color", "var(--color-text)");
        important(value, "font-size", "0.85rem");
        important(value, "font-weight", "600");
      }
    });
  }

  document.querySelectorAll(".visitor-counter").forEach(function (root) {
    flatten(root);
    new MutationObserver(function () {
      flatten(root);
    }).observe(root, { childList: true, subtree: true });
  });
})();
