let STATE = null;
let ACTIVE_RECORDER = null; // { btn, onSave }
let NEW_MACRO_BIND = "";

const THEMES = [
  { id: "auto", name: "Auto (System)", grad: "linear-gradient(135deg,#0f172a 50%,#eef2f9 50%)" },
  { id: "crimson", name: "Crimson Abyss", grad: "linear-gradient(135deg,#19060b,#f43f5e)" },
  { id: "cyber", name: "Cyber Neon", grad: "linear-gradient(135deg,#38bdf8,#a855f7)" },
  { id: "obsidian", name: "Obsidian AMOLED", grad: "linear-gradient(135deg,#000000,#3f3f46)" },
  { id: "frost", name: "Frost Glass", grad: "linear-gradient(135deg,#0c4a6e,#7dd3fc)" },
  { id: "toxic", name: "Toxic Matrix", grad: "linear-gradient(135deg,#052e16,#22c55e)" },
  { id: "sunset", name: "Sunset Gradient", grad: "linear-gradient(135deg,#f97316,#d946ef)" },
  { id: "midnight", name: "Midnight Blue", grad: "linear-gradient(135deg,#0f172a,#6366f1)" },
  { id: "gold", name: "Royal Obsidian", grad: "linear-gradient(135deg,#1c1917,#fbbf24)" },
  { id: "light", name: "Clean White", grad: "linear-gradient(135deg,#f8fafc,#3b82f6)" },
  { id: "sakura", name: "Sakura Glass", grad: "linear-gradient(135deg,#fdf2f8,#ec4899)" },
];

const SPLASH_STYLES = [
  { id: "cyber_glass", name: "Cyber Glass", bg: "linear-gradient(135deg,#1d3a6e,#161036,#38bdf8)" },
  { id: "crimson_neon", name: "Crimson Neon", bg: "linear-gradient(135deg,#5c0b1e,#1d070e,#f43f5e)" },
  { id: "obsidian_minimal", name: "Obsidian Minimal", bg: "linear-gradient(135deg,#1f222a,#050507)" },
  { id: "frost_glass", name: "Frost Glass", bg: "linear-gradient(135deg,#0c4a6e,#38bdf8)" },
  { id: "custom", name: "Свой баннер (GIF/Фото)", bg: "linear-gradient(135deg,#a855f7,#f43f5e)" },
];

const HOTKEY_DEFS = [
  ["toggle_hud", "📊 Мини-HUD (Вкл / Выкл)", "Показывает или прячет капсулу FPS / ms / Таймер"],
  ["toggle_keystrokes", "⌨️ Keystrokes (Вкл / Выкл)", "Показывает или прячет наклонные клавиши"],
  ["toggle_music", "🎵 Музыкальный плеер (Вкл / Выкл)", "Показывает или прячет оверлей плеера AuraHUD"],
  ["toggle_crosshair", "🎯 Прицел (Вкл / Выкл)", "Показывает или прячет кастомный прицел по центру"],
  ["cycle_shader", "🌈 Переключить Шейдер (Post-FX)", "Листает пресеты цветокора прямо в игре"],
  ["toggle_ghost", "👻 Режим призрака (Клики сквозь)", "Блокирует/разблокирует перетаскивание оверлеев"],
  ["translate_out", "💬 Перевод своего чата (RU → EN)", "Выделяет текст в чате, переводит со сленгом и вставляет"],
  ["translate_ocr", "👁️ Перевод чужого чата (OCR EN → RU)", "Сканирует область чата через Windows OCR и выводит перевод"],
  ["quick_rejoin", "🔄 Быстрый Реджойн", "Мгновенно перезаходит на текущий сервер"],
];

function toast(msg, type = "ok") {
  const box = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transform = "translateX(20px)"; el.style.transition = "0.25s"; setTimeout(() => el.remove(), 260); }, 3200);
}
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c])); }
function listOrEmpty(arr) { return Array.isArray(arr) ? arr : []; }
function getLangCode() { const p = STATE?.config?.ui?.language || "auto"; return p === "auto" ? (STATE?.system_language || "ru") : p; }

// =========================================================
// UNIVERSAL LIVE KEY / COMBO RECORDER (ANY KEY + MOUSE4/5 + CTRL/ALT/SHIFT COMBOS)
// =========================================================
function normalizeEventKey(e) {
  const code = e.code || "";
  if (code.startsWith("Key") && code.length === 4) return code.slice(3).toUpperCase();
  if (code.startsWith("Digit") && code.length === 6) return code.slice(5);
  if (code.startsWith("Numpad")) return code.toUpperCase();
  if (/^F([1-9]|1[0-2])$/.test(code)) return code;
  const map = {
    Space: "SPACE", Tab: "TAB", Enter: "ENTER", Backspace: "BACKSPACE",
    Insert: "INSERT", Delete: "DELETE", Home: "HOME", End: "END",
    PageUp: "PAGEUP", PageDown: "PAGEDOWN", CapsLock: "CAPSLOCK", Pause: "PAUSE",
    ArrowUp: "UP", ArrowDown: "DOWN", ArrowLeft: "LEFT", ArrowRight: "RIGHT",
    Minus: "MINUS", Equal: "EQUAL", BracketLeft: "BRACKETLEFT", BracketRight: "BRACKETRIGHT",
    Backslash: "BACKSLASH", Semicolon: "SEMICOLON", Quote: "QUOTE",
    Comma: "COMMA", Period: "PERIOD", Slash: "SLASH", Backquote: "BACKQUOTE",
  };
  if (map[code]) return map[code];
  const k = (e.key || "").toUpperCase();
  if (k.length === 1 && /[A-Z0-9]/.test(k)) return k;
  return "";
}

function stopRecording(cancel = false) {
  if (!ACTIVE_RECORDER) return;
  const rec = ACTIVE_RECORDER;
  ACTIVE_RECORDER = null;
  rec.btn.classList.remove("recording");
  if (cancel) rec.onCancel && rec.onCancel();
}

function startRecording(btn, currentVal, onSave) {
  if (ACTIVE_RECORDER) {
    const same = ACTIVE_RECORDER.btn === btn;
    stopRecording(true);
    if (same) return;
  }
  btn.classList.add("recording");
  btn.classList.remove("empty");
  btn.textContent = "Жми клавишу / комбо...";
  ACTIVE_RECORDER = {
    btn,
    onSave,
    onCancel: () => setBindBtnLabel(btn, currentVal),
  };
}

function setBindBtnLabel(btn, val) {
  const v = (val || "").trim();
  btn.textContent = v || "Не назначено";
  btn.classList.toggle("empty", !v);
}

// Global Keydown Listener: handles BOTH Keybind Recording AND F11 Fullscreen (Item 5)!
window.addEventListener("keydown", (e) => {
  if (ACTIVE_RECORDER) {
    e.preventDefault();
    e.stopPropagation();
    if (e.code === "Escape") {
      stopRecording(true);
      return;
    }
    // Wait until a non-modifier main key is pressed (so user can build Ctrl+Shift+H)
    if (["ControlLeft","ControlRight","ShiftLeft","ShiftRight","AltLeft","AltRight","MetaLeft","MetaRight"].includes(e.code)) {
      const mods = [];
      if (e.ctrlKey) mods.push("CTRL");
      if (e.shiftKey) mods.push("SHIFT");
      if (e.altKey) mods.push("ALT");
      ACTIVE_RECORDER.btn.textContent = mods.join("+") + "+...";
      return;
    }
    const mainKey = normalizeEventKey(e);
    if (!mainKey) return;
    const parts = [];
    if (e.ctrlKey) parts.push("CTRL");
    if (e.shiftKey) parts.push("SHIFT");
    if (e.altKey) parts.push("ALT");
    parts.push(mainKey);
    const combo = parts.join("+");
    const rec = ACTIVE_RECORDER;
    stopRecording(false);
    setBindBtnLabel(rec.btn, combo);
    rec.onSave(combo);
    return;
  }

  // Stage 4 Item 5: F11 toggles Fullscreen on Settings Window!
  if (e.key === "F11" || e.code === "F11") {
    e.preventDefault();
    pywebview.api.toggle_fullscreen();
  }
}, true);

// Capture side mouse buttons (Mouse3/Mouse4/Mouse5) when recording a bind!
window.addEventListener("mousedown", (e) => {
  if (!ACTIVE_RECORDER) return;
  if (e.button === 0 || e.button === 2) return; // Allow normal left/right clicks outside
  e.preventDefault();
  e.stopPropagation();
  const mouseName = e.button === 1 ? "MOUSE3" : (e.button === 3 ? "MOUSE4" : (e.button === 4 ? "MOUSE5" : ""));
  if (!mouseName) return;
  const parts = [];
  if (e.ctrlKey) parts.push("CTRL");
  if (e.shiftKey) parts.push("SHIFT");
  if (e.altKey) parts.push("ALT");
  parts.push(mouseName);
  const combo = parts.join("+");
  const rec = ACTIVE_RECORDER;
  stopRecording(false);
  setBindBtnLabel(rec.btn, combo);
  rec.onSave(combo);
}, true);

function applyI18n() {
  const dict = window.I18N[getLangCode()] || window.I18N.en;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const val = dict[el.getAttribute("data-i18n")] || window.I18N.en[el.getAttribute("data-i18n")];
    if (val) el.textContent = val;
  });
}

function applyTheme() {
  const ui = STATE.config.ui;
  let theme = ui.theme || "auto";
  if (theme === "auto") theme = STATE.system_theme === "light" ? "light" : "cyber";
  document.body.setAttribute("data-theme", theme);
  document.documentElement.style.setProperty("--blur", `${ui.glass_blur ?? 18}px`);
  document.documentElement.style.setProperty("--radius", `${ui.corner_radius ?? 16}px`);
  if (ui.accent_override) document.documentElement.style.setProperty("--accent", ui.accent_override);
  else document.documentElement.style.removeProperty("--accent");
  document.body.classList.toggle("no-anim", ui.animations === false);
  document.getElementById("customBgLayer").style.backgroundImage = ui.custom_bg ? `url("${ui.custom_bg}")` : "none";
  document.querySelectorAll(".theme-card").forEach((c) => c.classList.toggle("active", c.dataset.themeId === (ui.theme || "auto")));
}

function drawCrosshairPreview() {
  const canvas = document.getElementById("chPreviewCanvas");
  if (!canvas || !STATE) return;
  const ctx = canvas.getContext("2d"); ctx.clearRect(0, 0, 96, 96);
  const ch = STATE.config.overlays.crosshair, mid = 48, sz = Number(ch.size || 10), th = Number(ch.thickness || 2), gap = Number(ch.gap || 4), col = ch.color || "#38bdf8", out = !!ch.outline;
  const line = (x1, y1, x2, y2) => {
    if (out) { ctx.strokeStyle = "#000"; ctx.lineWidth = th + 2; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); }
    ctx.strokeStyle = col; ctx.lineWidth = th; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  };
  if (ch.style === "dot" || ch.style === "cross_dot") {
    const r = Math.max(1.5, th);
    if (out) { ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(mid, mid, r + 1.2, 0, Math.PI * 2); ctx.fill(); }
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(mid, mid, r, 0, Math.PI * 2); ctx.fill();
  }
  if (ch.style === "cross" || ch.style === "cross_dot") { line(mid-gap-sz, mid, mid-gap, mid); line(mid+gap, mid, mid+gap+sz, mid); line(mid, mid-gap-sz, mid, mid-gap); line(mid, mid+gap, mid, mid+gap+sz); }
  else if (ch.style === "t_cross") { line(mid-gap-sz, mid, mid-gap, mid); line(mid+gap, mid, mid+gap+sz, mid); line(mid, mid+gap, mid, mid+gap+sz); }
  else if (ch.style === "circle") {
    if (out) { ctx.strokeStyle = "#000"; ctx.lineWidth = th + 2; ctx.beginPath(); ctx.arc(mid, mid, Math.max(4, sz), 0, Math.PI * 2); ctx.stroke(); }
    ctx.strokeStyle = col; ctx.lineWidth = th; ctx.beginPath(); ctx.arc(mid, mid, Math.max(4, sz), 0, Math.PI * 2); ctx.stroke();
  }
}

function renderHotkeysTab() {
  const list = document.getElementById("hotkeysRecorderList");
  list.innerHTML = "";
  const hk = STATE.config.hotkeys || {};
  HOTKEY_DEFS.forEach(([key, title, desc]) => {
    const val = hk[key] || "";
    const row = document.createElement("div");
    row.className = "bind-row";
    row.innerHTML = `
      <div><strong>${esc(title)}</strong><div class="card-desc">${esc(desc)}</div></div>
      <div class="bind-controls">
        <button class="bind-btn ${val ? "" : "empty"}">${esc(val || "Не назначено")}</button>
        <button class="bind-clear" title="Очистить бинд">✕</button>
      </div>`;
    const btn = row.querySelector(".bind-btn");
    const clr = row.querySelector(".bind-clear");
    btn.onclick = () => startRecording(btn, STATE.config.hotkeys[key] || "", async (combo) => {
      STATE.config.hotkeys[key] = combo;
      await pywebview.api.update_hotkeys({ [key]: combo });
      toast(`${title}: ${combo}`);
    });
    clr.onclick = async () => {
      STATE.config.hotkeys[key] = "";
      setBindBtnLabel(btn, "");
      await pywebview.api.update_hotkeys({ [key]: "" });
      toast(`Бинд очищен`);
    };
    list.appendChild(row);
  });
}

function renderStaticGrids() {
  const tGrid = document.getElementById("themeGrid"); tGrid.innerHTML = "";
  THEMES.forEach((t) => {
    const card = document.createElement("div"); card.className = "theme-card"; card.dataset.themeId = t.id;
    card.innerHTML = `<div class="swatch" style="background:${t.grad}"></div><strong style="font-size:12.5px;">${t.name}</strong>`;
    card.onclick = async () => { STATE.config.ui.theme = t.id; applyTheme(); await pywebview.api.update_ui({ theme: t.id }); toast(`Тема: ${t.name}`); };
    tGrid.appendChild(card);
  });

  const sGrid = document.getElementById("splashStyleGrid"); sGrid.innerHTML = "";
  SPLASH_STYLES.forEach((st) => {
    const card = document.createElement("div"); card.className = "theme-card"; card.dataset.splashStyle = st.id;
    card.innerHTML = `<div class="splash-mini-preview" style="background:${st.bg}"><div class="splash-mini-bar"></div></div><strong style="font-size:12.5px;">${st.name}</strong>`;
    card.onclick = async () => { STATE.config.splash.style = st.id; await pywebview.api.update_splash({ style: st.id }); syncUI(); toast(`Стиль: ${st.name}`); };
    sGrid.appendChild(card);
  });

  const shBox = document.getElementById("shaderPresetChips"); shBox.innerHTML = "";
  Object.entries(STATE.gallery.shader_presets || {}).forEach(([id, obj]) => {
    const b = document.createElement("button"); b.className = "chip"; b.dataset.shPreset = id; b.textContent = obj.name_ru || id;
    b.onclick = async () => { const r = await pywebview.api.update_shaders({ preset: id, enabled: id !== "off" }); if (r.ok) { STATE.config.shaders = r.shaders; STATE.overlay_running = r.overlay_running; syncUI(); toast(`Шейдер: ${obj.name_ru}`); } };
    shBox.appendChild(b);
  });

  const pkBox = document.getElementById("modPacksChips"); pkBox.innerHTML = "";
  Object.entries(STATE.gallery.packs || {}).forEach(([id, pk]) => {
    const b = document.createElement("button"); b.className = "chip"; b.dataset.modPack = id; b.textContent = pk.name;
    b.onclick = async () => { const r = await pywebview.api.apply_mod_pack(id); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Пак: ${pk.name} 📦`); } };
    pkBox.appendChild(b);
  });

  const cGrid = document.getElementById("cursorsGrid"); cGrid.innerHTML = "";
  (STATE.gallery.cursors || []).forEach((c) => {
    const card = document.createElement("div"); card.className = "gallery-card"; card.dataset.cursorId = c.id;
    card.innerHTML = `<div class="gallery-thumb cursor-box">${c.preview ? `<img src="${c.preview}" alt=""/>` : `<span class="card-desc">Дефолт</span>`}</div><strong style="font-size:12.5px;">${c.name}</strong>`;
    card.onclick = async () => { const r = await pywebview.api.apply_mod_item("cursor", c.id); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Курсор: ${c.name}`); } else toast(r.error || "Ошибка", "err"); };
    cGrid.appendChild(card);
  });

  const skGrid = document.getElementById("skyboxesGrid"); skGrid.innerHTML = "";
  (STATE.gallery.skyboxes || []).forEach((sk) => {
    const card = document.createElement("div"); card.className = "gallery-card"; card.dataset.skyId = sk.id;
    card.innerHTML = `${sk.preview ? `<img class="gallery-thumb" src="${sk.preview}" alt=""/>` : `<div class="gallery-thumb"><span class="card-desc">Стандартное небо</span></div>`}<strong style="font-size:12.5px;">${sk.name}</strong>`;
    card.onclick = async () => { const r = await pywebview.api.apply_mod_item("skybox", sk.id); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Небо: ${sk.name} 🌌`); } else toast(r.error || "Ошибка", "err"); };
    skGrid.appendChild(card);
  });

  const sndBox = document.getElementById("soundsChips"); sndBox.innerHTML = "";
  (STATE.gallery.sounds || []).forEach((s) => {
    const b = document.createElement("button"); b.className = "chip"; b.dataset.sndId = s.id; b.textContent = s.name;
    b.onclick = async () => { const r = await pywebview.api.apply_mod_item("death_sound", s.id); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Звук: ${s.name}`); } };
    sndBox.appendChild(b);
  });

  const fntBox = document.getElementById("fontsChips"); fntBox.innerHTML = "";
  (STATE.gallery.fonts || []).forEach((f) => {
    const b = document.createElement("button"); b.className = "chip"; b.dataset.fntId = f.id; b.textContent = f.name;
    b.onclick = async () => { const r = await pywebview.api.apply_mod_item("font", f.id); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Шрифт: ${f.name}`); } else toast(r.error || "Ошибка", "err"); };
    fntBox.appendChild(b);
  });
}

function renderDynamicLists() {
  // 1. Macros list (Built-in Wallhop + custom macros, all with live key/combo recorder!)
  const mBox = document.getElementById("macrosList"); mBox.innerHTML = "";
  const macros = listOrEmpty(STATE.config.automation?.macros);
  if (!macros.length) mBox.innerHTML = `<p class="card-desc">Пока нет макросов — добавь свой ниже.</p>`;
  macros.forEach((m, idx) => {
    const isWallhop = m.id === "builtin_wallhop";
    const stepsTxt = (m.steps || []).map((s) => {
      if (s.type === "mouse") return `${s.button.toUpperCase()}(${s.delay_ms}ms)`;
      if (s.type === "mouse_move") return `FLICK(${s.dx}px,${s.delay_ms}ms)`;
      return `${s.key}(${s.delay_ms}ms)`;
    }).join(" → ");
    const row = document.createElement("div"); row.className = "macro-card";
    row.style.flexWrap = "wrap";
    const extraWallhop = isWallhop ? `
      <div style="display:flex;gap:8px;align-items:center;margin-top:6px;">
        <span class="card-desc">Флик (px):</span>
        <input type="number" data-wh-dx="${idx}" value="${m.flick_dx || 420}" min="50" max="2000" style="width:74px;padding:4px 7px;" />
        <span class="card-desc">Задержка (ms):</span>
        <input type="number" data-wh-ms="${idx}" value="${m.flick_delay_ms || 22}" min="5" max="200" style="width:66px;padding:4px 7px;" />
      </div>` : "";
    row.innerHTML = `
      <div style="flex:1;min-width:200px;">
        <strong>${esc(m.name)}</strong> ${isWallhop ? '<span class="pill-tag">По умолчанию</span>' : ""}
        <div class="card-desc">${esc(stepsTxt)}</div>
        ${extraWallhop}
      </div>
      <div style="display:flex; gap:8px; align-items:center;">
        <div class="bind-controls">
          <button class="bind-btn ${m.trigger_key ? "" : "empty"}" data-mac-bind="${idx}" style="min-width:120px;">${esc(m.trigger_key || "Не назначено")}</button>
          <button class="bind-clear" data-mac-clr="${idx}" title="Очистить">✕</button>
        </div>
        <label class="switch"><input type="checkbox" data-mac-en="${idx}" ${m.enabled ? "checked" : ""} /><span class="slider"></span></label>
        ${isWallhop ? "" : `<button class="btn btn-danger" data-mac-del="${idx}" style="padding:5px 10px;">✕</button>`}
      </div>`;
    mBox.appendChild(row);
  });

  mBox.querySelectorAll("[data-mac-bind]").forEach((btn) => {
    const i = Number(btn.dataset.macBind);
    btn.onclick = () => startRecording(btn, macros[i].trigger_key || "", async (combo) => {
      macros[i].trigger_key = combo;
      await pywebview.api.save_macros_list(macros);
      toast(`Бинд «${macros[i].name}»: ${combo}`);
    });
  });
  mBox.querySelectorAll("[data-mac-clr]").forEach((clr) => {
    const i = Number(clr.dataset.macClr);
    clr.onclick = async () => {
      macros[i].trigger_key = "";
      await pywebview.api.save_macros_list(macros);
      renderDynamicLists();
    };
  });
  mBox.querySelectorAll("[data-wh-dx], [data-wh-ms]").forEach((inp) => {
    inp.onchange = async () => {
      const i = Number(inp.dataset.whDx ?? inp.dataset.whMs);
      const dx = Math.max(50, Math.min(2000, parseInt(mBox.querySelector(`[data-wh-dx="${i}"]`).value, 10) || 420));
      const ms = Math.max(5, Math.min(200, parseInt(mBox.querySelector(`[data-wh-ms="${i}"]`).value, 10) || 22));
      macros[i].flick_dx = dx;
      macros[i].flick_delay_ms = ms;
      macros[i].steps = [
        { type: "mouse_move", dx: dx, dy: 0, delay_ms: Math.max(8, ms - 4) },
        { type: "key", key: "SPACE", delay_ms: ms },
        { type: "mouse_move", dx: -dx, dy: 0, delay_ms: ms },
      ];
      await pywebview.api.save_macros_list(macros);
      renderDynamicLists();
      toast(`Wallhop обновлён: ${dx}px / ${ms}ms`);
    };
  });
  mBox.querySelectorAll("input[data-mac-en]").forEach((inp) => {
    inp.onchange = async () => {
      macros[Number(inp.dataset.macEn)].enabled = inp.checked;
      const r = await pywebview.api.save_macros_list(macros);
      if (r.overlay_running !== undefined) STATE.overlay_running = r.overlay_running;
      toast(inp.checked ? "Макрос активен ⚡" : "Макрос выключен");
    };
  });
  mBox.querySelectorAll("button[data-mac-del]").forEach((btn) => {
    btn.onclick = async () => { macros.splice(Number(btn.dataset.macDel), 1); await pywebview.api.save_macros_list(macros); renderDynamicLists(); };
  });

  // 2. Favorite games
  const favBox = document.getElementById("favGamesList"); favBox.innerHTML = "";
  const favs = listOrEmpty(STATE.config.quick_hub?.favorites);
  if (!favs.length) favBox.innerHTML = `<p class="card-desc">Список пуст. Добавь любой PlaceId игры выше для запуска в 1 клик.</p>`;
  favs.forEach((f) => {
    const card = document.createElement("div"); card.className = "fav-card";
    card.innerHTML = `<div class="fav-left">${f.icon ? `<img class="fav-icon" src="${esc(f.icon)}" alt=""/>` : `<div class="fav-icon">🎮</div>`}<div style="min-width:0;"><strong style="display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(f.name)}</strong><div class="card-desc">${esc(f.note || ("PlaceId: " + f.place_id))}</div></div></div>
      <div style="display:flex; gap:6px; flex-shrink:0;"><button class="btn btn-primary" data-play-pid="${f.place_id}" style="padding:6px 12px;">▶</button><button class="btn" data-sc-pid="${f.place_id}" data-sc-name="${esc(f.name)}" title="Ярлык на рабочий стол" style="padding:6px 9px;">🖥️</button><button class="btn btn-danger" data-del-fav="${f.place_id}" style="padding:6px 9px;">✕</button></div>`;
    favBox.appendChild(card);
  });
  favBox.querySelectorAll("[data-play-pid]").forEach((b) => { b.onclick = async () => { const r = await pywebview.api.launch_place(Number(b.dataset.playPid), ""); toast(r.ok ? "Запускаем плейс! 🚀" : (r.error || "Ошибка"), r.ok ? "ok" : "err"); }; });
  favBox.querySelectorAll("[data-sc-pid]").forEach((b) => { b.onclick = async () => { const r = await pywebview.api.create_game_shortcut(b.dataset.scName, Number(b.dataset.scPid)); toast(r.ok ? "Ярлык создан на рабочем столе! 🖥️" : (r.error || "Ошибка"), r.ok ? "ok" : "err"); }; });
  favBox.querySelectorAll("[data-del-fav]").forEach((b) => { b.onclick = async () => { const r = await pywebview.api.remove_favorite_game(Number(b.dataset.delFav)); if (r.ok) { STATE.config.quick_hub.favorites = r.favorites; renderDynamicLists(); } }; });

  // 3. Per-Game Profiles
  const pBox = document.getElementById("gameProfilesList"); pBox.innerHTML = "";
  const profs = listOrEmpty(STATE.config.quick_hub?.game_profiles);
  if (!profs.length) pBox.innerHTML = `<p class="card-desc">Пока нет авто-профилей под игры.</p>`;
  profs.forEach((p, idx) => {
    const row = document.createElement("div"); row.className = "server-row";
    row.innerHTML = `<span><strong>${esc(p.name)}</strong> <span class="card-desc">(${p.place_id}) • FF:${esc(p.fastflags_preset)} • FX:${esc(p.shader_preset)}</span></span><button class="btn btn-danger" data-del-prof="${idx}" style="padding:4px 8px;font-size:11px;">✕</button>`;
    pBox.appendChild(row);
  });
  pBox.querySelectorAll("[data-del-prof]").forEach((b) => { b.onclick = async () => { profs.splice(Number(b.dataset.delProf), 1); await pywebview.api.save_hub_list("game_profiles", profs); renderDynamicLists(); }; });

  // 4. VIP & Alts
  const vBox = document.getElementById("vipList"); vBox.innerHTML = "";
  const vips = listOrEmpty(STATE.config.quick_hub?.vip_servers);
  if (!vips.length) vBox.innerHTML = `<p class="card-desc">Сохраняй сюда ссылки на VIP-сервера для входа в 1 клик.</p>`;
  vips.forEach((v, idx) => {
    const row = document.createElement("div"); row.className = "server-row";
    row.innerHTML = `<strong>${esc(v.name)}</strong><div style="display:flex;gap:6px;"><button class="btn btn-primary" data-open-vip="${esc(v.url)}" style="padding:4px 10px;font-size:12px;">Войти</button><button class="btn btn-danger" data-del-vip="${idx}" style="padding:4px 8px;font-size:11px;">✕</button></div>`;
    vBox.appendChild(row);
  });
  vBox.querySelectorAll("[data-open-vip]").forEach((b) => { b.onclick = () => pywebview.api.open_url(b.dataset.openVip); });
  vBox.querySelectorAll("[data-del-vip]").forEach((b) => { b.onclick = async () => { vips.splice(Number(b.dataset.delVip), 1); await pywebview.api.save_hub_list("vip_servers", vips); renderDynamicLists(); }; });

  const aBox = document.getElementById("altsList"); aBox.innerHTML = "";
  const alts = listOrEmpty(STATE.config.quick_hub?.alts);
  alts.forEach((a, idx) => {
    const row = document.createElement("div"); row.className = "server-row";
    row.innerHTML = `<span><strong>${esc(a.username)}</strong> <span class="card-desc">— ${esc(a.note || "")}</span></span><div style="display:flex;gap:6px;"><button class="btn" data-insp-alt="${esc(a.username)}" style="padding:4px 8px;font-size:11px;">🕵️ Скин</button><button class="btn btn-danger" data-del-alt="${idx}" style="padding:4px 8px;font-size:11px;">✕</button></div>`;
    aBox.appendChild(row);
  });
  aBox.querySelectorAll("[data-insp-alt]").forEach((b) => { b.onclick = () => { document.getElementById("inSkinQuery").value = b.dataset.inspAlt; document.getElementById("btnInspectSkin").click(); }; });
  aBox.querySelectorAll("[data-del-alt]").forEach((b) => { b.onclick = async () => { alts.splice(Number(b.dataset.delAlt), 1); await pywebview.api.save_hub_list("alts", alts); renderDynamicLists(); }; });
}

function renderRpcStatus(st) {
  const box = document.getElementById("rpcStatusBox");
  const txt = document.getElementById("rpcStatusText");
  const s = st || {};
  box.className = "rpc-status-box " + (s.connected ? "ok" : (s.code === "no_client_id" || s.code === "waiting" ? "warn" : (s.code === "idle" ? "" : "err")));
  txt.textContent = (s.connected ? "🟢 " : (s.code === "idle" ? "⚪ " : (s.code === "no_client_id" || s.code === "waiting" ? "🟡 " : "🔴 "))) + (s.message || "Отключено");
}

function renderLiveServerCard(srv) {
  const s = srv || {}, inGame = !!s.in_game;
  document.getElementById("stLiveRegion").textContent = inGame ? `${s.region_label} (${s.game_name || s.place_id})` : "Не в игре";
  document.getElementById("netGameName").textContent = inGame ? (s.game_name || `Place ${s.place_id}`) : "Не в игре";
  document.getElementById("netRegion").textContent = inGame ? (s.full_location || s.region_label || "—") : "—";
  document.getElementById("netPlaceIp").textContent = inGame ? `${s.place_id} • ${s.server_ip || "?"}` : "—";
}

function renderMeshes(meshes) {
  const list = document.getElementById("meshList"); list.innerHTML = "";
  (meshes || []).forEach((m) => {
    const div = document.createElement("div"); div.className = "mesh-item";
    div.innerHTML = `<strong>${m.name}</strong>${m.ready ? `<span class="pill-tag">${m.source === "custom" ? "Свой" : "Встроен"} • ${(m.size/1024).toFixed(1)} KB</span>` : `<span class="pill-tag" style="color:#fb7185">Нет файла</span>`}`;
    list.appendChild(div);
  });
}

function renderFastFlagsCatalog(filter = "") {
  const box = document.getElementById("flagsCatalogList"); box.innerHTML = "";
  const lang = getLangCode(), enabled = STATE.config.fastflags.enabled_flags || {}, q = filter.trim().toLowerCase();
  (STATE.fastflags_catalog || []).forEach((item) => {
    const title = lang === "ru" ? item.name_ru : item.name_en, desc = lang === "ru" ? item.desc_ru : item.desc_en;
    if (q && !item.flag.toLowerCase().includes(q) && !title.toLowerCase().includes(q)) return;
    const row = document.createElement("div"); row.className = "setting-row";
    const curVal = enabled[item.flag];
    const ctrl = item.type === "bool"
      ? `<label class="switch"><input type="checkbox" data-flag="${item.flag}" ${curVal === true ? "checked" : ""} /><span class="slider"></span></label>`
      : `<input type="number" data-flag-int="${item.flag}" min="${item.min}" max="${item.max}" value="${curVal !== undefined ? curVal : item.default}" style="width:92px;" />`;
    row.innerHTML = `<div><strong>${title}</strong> <span class="pill-tag">${item.flag}</span><div class="card-desc">${desc}</div></div>${ctrl}`;
    box.appendChild(row);
  });
  box.querySelectorAll("input[data-flag]").forEach((inp) => { inp.onchange = async () => { const r = await pywebview.api.update_fastflag_value(inp.dataset.flag, inp.checked); if (r.ok) { STATE.config.fastflags = r.fastflags; syncUI(); toast(`${inp.dataset.flag} = ${inp.checked}`); } }; });
  box.querySelectorAll("input[data-flag-int]").forEach((inp) => { inp.onchange = async () => { const v = parseInt(inp.value, 10); const r = await pywebview.api.update_fastflag_value(inp.dataset.flagInt, v); if (r.ok) { STATE.config.fastflags = r.fastflags; syncUI(); toast(`${inp.dataset.flagInt} = ${v}`); } }; });
}

function syncUI() {
  const cfg = STATE.config;
  document.getElementById("rustCoreText").textContent = STATE.rust.native_rust ? "🦀 Rust Core v4.0" : "🐍 Python Core";
  document.getElementById("rustCoreDot").className = STATE.rust.native_rust ? "dot" : "dot warn";
  const ovRun = !!STATE.overlay_running;
  document.getElementById("overlayCoreText").textContent = ovRun ? "📊 Трей / Оверлеи: ВКЛ" : "📊 Трей / Оверлеи: Выкл";
  document.getElementById("overlayCoreDot").className = ovRun ? "dot" : "dot warn";
  document.getElementById("ovStatusBadge").textContent = ovRun ? "Активен + В трее" : "Остановлен";
  document.getElementById("qOverlayDaemon").checked = ovRun;
  document.getElementById("swOverlayDaemon").checked = ovRun;
  document.getElementById("adminFpsBanner").style.display = STATE.is_admin ? "none" : "flex";

  document.getElementById("stealthTopBadge").style.display = cfg.launch.stealth_mode ? "inline-flex" : "none";
  document.getElementById("stPlayerFound").textContent = STATE.roblox.player_found ? "✅ Найден" : "❌ Не найден";
  document.getElementById("stPlayerVer").textContent = STATE.roblox.player_version || "—";
  document.getElementById("stProtocol").textContent = STATE.protocol_registered ? "✅ Активен" : "Выкл";
  document.getElementById("stFpsPresetFx").textContent = `${cfg.basic_settings.fps_cap} FPS • ${cfg.fastflags.preset} • ${cfg.shaders.enabled ? cfg.shaders.preset : "off"}`;
  renderLiveServerCard(STATE.live_server);
  renderRpcStatus(STATE.live_rpc);

  document.getElementById("swSplashEnabled").checked = cfg.splash.enabled !== false;
  document.getElementById("inSplashTagline").value = cfg.splash.tagline || "";
  document.querySelectorAll("[data-splash-style]").forEach((c) => c.classList.toggle("active", c.dataset.splashStyle === cfg.splash.style));

  // Overlays
  const ov = cfg.overlays;
  document.getElementById("swGhostMode").checked = !!ov.ghost_mode;
  document.getElementById("swOnlyRoblox").checked = !!ov.only_over_roblox;
  document.getElementById("swHud").checked = !!ov.hud.enabled;
  document.querySelectorAll("[data-hud-key]").forEach((b) => b.classList.toggle("active", !!ov.hud[b.dataset.hudKey]));
  const hudSc = Math.round((ov.hud.scale ?? 1.0) * 100), hudOp = Math.round((ov.hud.opacity ?? 0.88) * 100);
  document.getElementById("inHudScale").value = hudSc; document.getElementById("vHudScale").textContent = `${hudSc}%`;
  document.getElementById("inHudOpacity").value = hudOp; document.getElementById("vHudOp").textContent = `${hudOp}%`;

  document.getElementById("swKeystrokes").checked = !!ov.keystrokes.enabled;
  document.querySelectorAll("[data-ks-key]").forEach((b) => b.classList.toggle("active", !!ov.keystrokes[b.dataset.ksKey]));
  const ksSc = Math.round((ov.keystrokes.scale ?? 1.0) * 100);
  document.getElementById("inKsScale").value = ksSc; document.getElementById("vKsScale").textContent = `${ksSc}%`;
  document.getElementById("inKsOpacity").value = Math.round((ov.keystrokes.opacity ?? 0.90) * 100);
  document.getElementById("inKsAccent").value = ov.keystrokes.accent || "#9b7bff";

  // AuraHUD Music Settings
  const mus = ov.music;
  document.getElementById("swMusic").checked = !!mus.enabled;
  document.querySelectorAll("[data-mpreset]").forEach((c) => c.classList.toggle("active", c.dataset.mpreset === (mus.size_preset || "standard")));
  document.getElementById("selMusSource").value = mus.source_filter || "all";
  document.getElementById("selMusShape").value = mus.cover_shape || "circle";
  document.querySelectorAll("[data-mus-key]").forEach((b) => b.classList.toggle("active", !!mus[b.dataset.musKey]));
  const musSc = Math.round((mus.scale ?? 1.0) * 100), musOp = Math.round((mus.opacity ?? 0.92) * 100);
  document.getElementById("inMusScale").value = musSc; document.getElementById("vMusScale").textContent = `${musSc}%`;
  document.getElementById("inMusOpacity").value = musOp; document.getElementById("vMusOp").textContent = `${musOp}%`;
  const offVal = Number(mus.lyrics_offset || 0.0);
  document.getElementById("inMusOffset").value = Math.round(offVal * 10);
  document.getElementById("vMusOffset").textContent = `${offVal >= 0 ? "+" : ""}${offVal.toFixed(1)}s`;

  const ch = ov.crosshair;
  document.getElementById("swCrosshair").checked = !!ch.enabled;
  document.querySelectorAll("#chStyleChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.chs === ch.style));
  document.getElementById("inChSize").value = ch.size ?? 10; document.getElementById("inChThick").value = ch.thickness ?? 2;
  document.getElementById("inChGap").value = ch.gap ?? 4; document.getElementById("inChColor").value = ch.color || "#38bdf8";
  document.getElementById("btnChOutline").classList.toggle("active", ch.outline !== false);
  drawCrosshairPreview();

  // Network & Voidstrap Server Card
  const net = cfg.network || {};
  document.getElementById("swServerToast").checked = net.server_toast_enabled !== false;
  document.querySelectorAll("[data-nt-key]").forEach((b) => b.classList.toggle("active", net[b.dataset.ntKey] !== false));
  document.getElementById("selToastCorner").value = net.toast_corner || "bottom_right";
  document.getElementById("inToastDur").value = net.toast_duration_sec ?? 6;
  document.getElementById("swAutoReconnect").checked = !!net.auto_reconnect;
  document.getElementById("inBlacklistRegions").value = (net.blacklist_regions || []).join(", ");

  const tr = cfg.translator || {}, ocr = tr.ocr_region || { x: 10, y: 40, w: 460, h: 280 };
  document.getElementById("btnSlangMode").classList.toggle("active", tr.slang_mode !== false);
  document.getElementById("ocrX").value = ocr.x; document.getElementById("ocrY").value = ocr.y;
  document.getElementById("ocrW").value = ocr.w; document.getElementById("ocrH").value = ocr.h;

  // Autoclicker & Automation
  const auto = cfg.automation || {}, ac = auto.autoclicker || {};
  document.getElementById("swAutoclicker").checked = !!ac.enabled;
  document.getElementById("inAcCps").value = ac.cps ?? 12; document.getElementById("vAcCps").textContent = `${ac.cps ?? 12} CPS`;
  document.getElementById("selAcBtn").value = ac.button || "lmb"; document.getElementById("selAcMode").value = ac.mode || "hold";
  setBindBtnLabel(document.getElementById("btnBindAc"), ac.trigger_key || "");
  document.getElementById("swAntiAfk").checked = !!auto.anti_afk_enabled; document.getElementById("swEcoRamAuto").checked = !!auto.eco_ram_auto;

  // Discord RPC
  const rpc = cfg.discord_rpc || {};
  document.getElementById("swDiscordRpc").checked = !!rpc.enabled;
  document.getElementById("inRpcClientId").value = rpc.client_id || "";
  document.querySelectorAll("[data-rpc-key]").forEach((b) => b.classList.toggle("active", rpc[b.dataset.rpcKey] !== false));
  document.getElementById("inRpcState").value = rpc.custom_state || "";

  // Raw FastFlags
  document.getElementById("swRawFlagsEnabled").checked = !!cfg.fastflags.raw_enabled;
  const rawEl = document.getElementById("rawFlagsInput");
  if (!rawEl.value && cfg.fastflags.raw_json && Object.keys(cfg.fastflags.raw_json).length) {
    rawEl.value = JSON.stringify(cfg.fastflags.raw_json, null, 2);
  }

  // Shaders / Mods / Avatar / Launch / Basic / Flags / Themes
  const sh = cfg.shaders;
  document.getElementById("swShaders").checked = !!sh.enabled; document.getElementById("qShaders").checked = !!sh.enabled;
  document.querySelectorAll("#shaderPresetChips .chip").forEach((c) => c.classList.toggle("active", sh.enabled ? (c.dataset.shPreset === sh.preset) : (c.dataset.shPreset === "off")));
  document.getElementById("inShGamma").value = Math.round((sh.gamma??1)*100); document.getElementById("vShGamma").textContent = (sh.gamma??1).toFixed(2);
  document.getElementById("inShContrast").value = Math.round((sh.contrast??1)*100); document.getElementById("vShContrast").textContent = (sh.contrast??1).toFixed(2);
  document.getElementById("inShBright").value = Math.round((sh.brightness??0)*100); document.getElementById("vShBright").textContent = (sh.brightness??0).toFixed(2);
  document.getElementById("inShR").value = Math.round((sh.r_mul??1)*100); document.getElementById("vShR").textContent = (sh.r_mul??1).toFixed(2);
  document.getElementById("inShG").value = Math.round((sh.g_mul??1)*100); document.getElementById("vShG").textContent = (sh.g_mul??1).toFixed(2);
  document.getElementById("inShB").value = Math.round((sh.b_mul??1)*100); document.getElementById("vShB").textContent = (sh.b_mul??1).toFixed(2);
  document.getElementById("inShTint").value = sh.tint_hex || "#ff8844"; document.getElementById("inShTintAlpha").value = Math.round((sh.tint_alpha??0)*100);
  document.getElementById("swShScanlines").checked = !!sh.scanlines;
  const st = document.getElementById("selShTier"); if (st) st.value = sh.tier || "medium";

  const mods = cfg.mods;
  document.querySelectorAll("[data-mod-pack]").forEach((c) => c.classList.toggle("active", c.dataset.modPack === mods.active_pack));
  document.querySelectorAll("[data-cursor-id]").forEach((c) => c.classList.toggle("active", c.dataset.cursorId === mods.cursor));
  document.querySelectorAll("[data-sky-id]").forEach((c) => c.classList.toggle("active", c.dataset.skyId === mods.skybox));
  document.querySelectorAll("[data-snd-id]").forEach((c) => c.classList.toggle("active", c.dataset.sndId === mods.death_sound));
  document.querySelectorAll("[data-fnt-id]").forEach((c) => c.classList.toggle("active", c.dataset.fntId === mods.font));
  document.getElementById("swSmoothPlastic").checked = !!mods.smooth_plastic;
  document.getElementById("inWindowTitle").value = cfg.launch.custom_window_title || "";

  document.getElementById("qHeadless").checked = document.getElementById("swHeadless").checked = !!cfg.avatar_mods.headless_enabled;
  document.getElementById("qKorblox").checked = document.getElementById("swKorblox").checked = !!cfg.avatar_mods.korblox_enabled;
  document.getElementById("qStealth").checked = document.getElementById("swStealth").checked = !!cfg.launch.stealth_mode;
  document.getElementById("qMulti").checked = document.getElementById("swMulti").checked = !!cfg.launch.multi_instance;
  document.getElementById("swAutoReapply").checked = cfg.avatar_mods.auto_reapply_on_update !== false;
  document.getElementById("swProtocol").checked = !!STATE.protocol_registered;
  document.getElementById("swStudio").checked = !!cfg.launch.studio_mode;

  document.getElementById("inFpsCap").value = cfg.basic_settings.fps_cap;
  document.querySelectorAll("#fpsChips .chip").forEach((c) => c.classList.toggle("active", Number(c.dataset.fps) === Number(cfg.basic_settings.fps_cap)));
  document.getElementById("inGraphics").value = cfg.basic_settings.graphics_quality;
  document.getElementById("lblGraphics").textContent = Number(cfg.basic_settings.graphics_quality) === 0 ? "Авто (0)" : `${cfg.basic_settings.graphics_quality} / 21`;
  document.getElementById("inSens").value = cfg.basic_settings.mouse_sensitivity;
  document.getElementById("inFullscreen").checked = !!cfg.basic_settings.fullscreen;
  document.getElementById("inReducedMotion").checked = !!cfg.basic_settings.reduced_motion;

  document.querySelectorAll("#presetChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.preset === cfg.fastflags.preset));
  document.getElementById("inBlur").value = cfg.ui.glass_blur ?? 18;
  document.getElementById("inRadius").value = cfg.ui.corner_radius ?? 16;
  document.getElementById("swAnim").checked = cfg.ui.animations !== false;
  document.getElementById("selLanguage").value = cfg.ui.language || "auto";

  renderHotkeysTab();
  renderMeshes(STATE.avatar_status?.meshes);
  renderDynamicLists();
  applyTheme();
  applyI18n();
}

async function patchOverlay(patch) {
  const res = await pywebview.api.update_overlays(patch);
  if (res.ok) { STATE.config.overlays = res.overlays; STATE.overlay_running = res.overlay_running; syncUI(); }
}

function bindEvents() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active")); btn.classList.add("active");
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("active")); document.getElementById(`view-${btn.dataset.view}`).classList.add("active");
      const titleEl = document.getElementById("viewTitle"), span = btn.querySelector("[data-i18n]");
      titleEl.setAttribute("data-i18n", span.getAttribute("data-i18n")); titleEl.textContent = span.textContent;
    };
  });

  document.getElementById("btnToggleFullscreen").onclick = () => pywebview.api.toggle_fullscreen();
  document.getElementById("btnRelaunchAdmin").onclick = async () => {
    const r = await pywebview.api.relaunch_as_admin();
    if (!r.ok) toast(r.error || "Не удалось перезапустить от Админа", "err");
  };

  // Launch & Splash
  document.getElementById("btnLaunchRoblox").onclick = async () => { const r = await pywebview.api.launch_roblox(); toast(r.ok ? "Запускаем через SupSpeedyStrap Splash! 🔥" : (r.error || "Ошибка"), r.ok ? "ok" : "err"); };
  const doPreviewSplash = async () => { await pywebview.api.preview_splash(); toast("Открыт предпросмотр загрузчика по центру 🎬"); };
  document.getElementById("btnQuickPreviewSplash").onclick = doPreviewSplash; document.getElementById("btnPreviewSplash").onclick = doPreviewSplash;
  document.getElementById("swSplashEnabled").onchange = async (e) => { STATE.config.splash.enabled = e.target.checked; await pywebview.api.update_splash({ enabled: e.target.checked }); };
  document.getElementById("btnSaveSplashTagline").onclick = async () => { const v = document.getElementById("inSplashTagline").value; STATE.config.splash.tagline = v; await pywebview.api.update_splash({ tagline: v }); toast("Подпись сохранена ✅"); };
  document.getElementById("btnPickSplashMedia").onclick = async () => { const r = await pywebview.api.pick_splash_media(); if (r.ok) { STATE.config.splash = r.splash; syncUI(); toast(`Баннер: ${r.filename} 🖼️`); } };

  // Overlays & AuraHUD Music
  const onDaemonToggle = async (checked) => { const r = await pywebview.api.set_overlay_daemon(checked); STATE.overlay_running = r.running; syncUI(); toast(checked ? "Оверлеи и значок в трее запущены! 📊" : "Оверлеи остановлены"); };
  document.getElementById("qOverlayDaemon").onchange = (e) => onDaemonToggle(e.target.checked);
  document.getElementById("swOverlayDaemon").onchange = (e) => onDaemonToggle(e.target.checked);
  document.getElementById("swGhostMode").onchange = (e) => { patchOverlay({ ghost_mode: e.target.checked }); toast(e.target.checked ? "Режим призрака ВКЛ" : "Режим призрака ВЫКЛ — двигай оверлеи мышкой"); };
  document.getElementById("swOnlyRoblox").onchange = (e) => patchOverlay({ only_over_roblox: e.target.checked });

  document.getElementById("swHud").onchange = (e) => patchOverlay({ hud: { enabled: e.target.checked } });
  document.querySelectorAll("[data-hud-key]").forEach((btn) => { btn.onclick = () => patchOverlay({ hud: { [btn.dataset.hudKey]: !STATE.config.overlays.hud[btn.dataset.hudKey] } }); });
  document.getElementById("inHudScale").oninput = (e) => { document.getElementById("vHudScale").textContent = `${e.target.value}%`; };
  document.getElementById("inHudScale").onchange = (e) => patchOverlay({ hud: { scale: Number(e.target.value) / 100 } });
  document.getElementById("inHudOpacity").oninput = (e) => { document.getElementById("vHudOp").textContent = `${e.target.value}%`; };
  document.getElementById("inHudOpacity").onchange = (e) => patchOverlay({ hud: { opacity: Number(e.target.value) / 100 } });

  document.getElementById("swKeystrokes").onchange = (e) => patchOverlay({ keystrokes: { enabled: e.target.checked } });
  document.querySelectorAll("[data-ks-key]").forEach((btn) => { btn.onclick = () => patchOverlay({ keystrokes: { [btn.dataset.ksKey]: !STATE.config.overlays.keystrokes[btn.dataset.ksKey] } }); });
  document.getElementById("inKsScale").oninput = (e) => { document.getElementById("vKsScale").textContent = `${e.target.value}%`; };
  document.getElementById("inKsScale").onchange = (e) => patchOverlay({ keystrokes: { scale: Number(e.target.value) / 100 } });
  document.getElementById("inKsOpacity").onchange = (e) => patchOverlay({ keystrokes: { opacity: Number(e.target.value) / 100 } });
  document.getElementById("inKsAccent").onchange = (e) => patchOverlay({ keystrokes: { accent: e.target.value } });

  document.getElementById("swMusic").onchange = (e) => patchOverlay({ music: { enabled: e.target.checked } });
  document.querySelectorAll("[data-mpreset]").forEach((c) => { c.onclick = () => patchOverlay({ music: { size_preset: c.dataset.mpreset } }); });
  document.getElementById("selMusSource").onchange = (e) => patchOverlay({ music: { source_filter: e.target.value } });
  document.getElementById("selMusShape").onchange = (e) => patchOverlay({ music: { cover_shape: e.target.value } });
  document.querySelectorAll("[data-mus-key]").forEach((btn) => { btn.onclick = () => patchOverlay({ music: { [btn.dataset.musKey]: !STATE.config.overlays.music[btn.dataset.musKey] } }); });
  document.getElementById("inMusScale").oninput = (e) => { document.getElementById("vMusScale").textContent = `${e.target.value}%`; };
  document.getElementById("inMusScale").onchange = (e) => patchOverlay({ music: { scale: Number(e.target.value) / 100 } });
  document.getElementById("inMusOpacity").oninput = (e) => { document.getElementById("vMusOp").textContent = `${e.target.value}%`; };
  document.getElementById("inMusOpacity").onchange = (e) => patchOverlay({ music: { opacity: Number(e.target.value) / 100 } });
  document.getElementById("inMusOffset").oninput = (e) => { const v = Number(e.target.value)/10; document.getElementById("vMusOffset").textContent = `${v >= 0 ? "+" : ""}${v.toFixed(1)}s`; };
  document.getElementById("inMusOffset").onchange = (e) => patchOverlay({ music: { lyrics_offset: Number(e.target.value) / 10 } });

  document.getElementById("swCrosshair").onchange = (e) => patchOverlay({ crosshair: { enabled: e.target.checked } });
  document.querySelectorAll("#chStyleChips .chip").forEach((c) => { c.onclick = () => patchOverlay({ crosshair: { style: c.dataset.chs } }); });
  document.getElementById("btnChOutline").onclick = () => patchOverlay({ crosshair: { outline: !STATE.config.overlays.crosshair.outline } });
  ["inChSize", "inChThick", "inChGap", "inChColor"].forEach((id) => {
    document.getElementById(id).onchange = () => patchOverlay({ crosshair: { size: parseInt(document.getElementById("inChSize").value, 10) || 10, thickness: parseInt(document.getElementById("inChThick").value, 10) || 2, gap: parseInt(document.getElementById("inChGap").value, 10) || 4, color: document.getElementById("inChColor").value } });
  });

  // Reset all hotkeys
  document.getElementById("btnResetAllHotkeys").onclick = async () => {
    const r = await pywebview.api.reset_all_hotkeys();
    if (r.ok) { STATE.config.hotkeys = r.hotkeys; renderHotkeysTab(); toast("Все глобальные хоткеи очищены ✅"); }
  };

  // Network & Voidstrap Server Card
  document.getElementById("btnRefreshServer").onclick = async () => { const r = await pywebview.api.get_live_server(); if (r.ok) { STATE.live_server = r.server; renderLiveServerCard(r.server); toast("Статус обновлён"); } };
  document.getElementById("btnQuickRejoin").onclick = async () => { const r = await pywebview.api.quick_rejoin(false); toast(r.ok ? "Реджойн! 🔄" : (r.error || "Ошибка"), r.ok ? "ok" : "err"); };
  document.getElementById("btnHopServer").onclick = async () => { const r = await pywebview.api.quick_rejoin(true); toast(r.ok ? "Новый сервер! 🎲" : (r.error || "Ошибка"), r.ok ? "ok" : "err"); };
  document.getElementById("btnCopyInvite").onclick = async () => { const r = await pywebview.api.get_invite_link(); if (r.ok) { try { await navigator.clipboard.writeText(r.web_url); } catch {} toast(`Инвайт скопирован! ${r.web_url}`); } else toast(r.error || "Не в игре", "err"); };
  document.getElementById("btnTestServerToast").onclick = async () => { await pywebview.api.test_server_toast(); toast("Показана карточка входа на сервер! 🔔"); };
  document.getElementById("swServerToast").onchange = async (e) => { STATE.config.network.server_toast_enabled = e.target.checked; await pywebview.api.update_network({ server_toast_enabled: e.target.checked }); };
  document.querySelectorAll("[data-nt-key]").forEach((b) => {
    b.onclick = async () => {
      const k = b.dataset.ntKey, nv = !(STATE.config.network[k] !== false);
      STATE.config.network[k] = nv;
      await pywebview.api.update_network({ [k]: nv });
      syncUI();
    };
  });
  document.getElementById("selToastCorner").onchange = async (e) => { STATE.config.network.toast_corner = e.target.value; await pywebview.api.update_network({ toast_corner: e.target.value }); };
  document.getElementById("inToastDur").onchange = async (e) => { const v = Math.max(2, Math.min(20, parseInt(e.target.value,10)||6)); STATE.config.network.toast_duration_sec = v; await pywebview.api.update_network({ toast_duration_sec: v }); };
  document.getElementById("swAutoReconnect").onchange = async (e) => { STATE.config.network.auto_reconnect = e.target.checked; await pywebview.api.update_network({ auto_reconnect: e.target.checked }); };
  document.getElementById("btnSaveBlacklist").onclick = async () => { const list = document.getElementById("inBlacklistRegions").value.split(",").map((s) => s.trim().toUpperCase()).filter(Boolean); STATE.config.network.blacklist_regions = list; await pywebview.api.update_network({ blacklist_regions: list }); toast(`Чёрный список: ${list.join(", ") || "пуст"}`); };

  const searchServers = async (sortOrder) => {
    let pid = parseInt(document.getElementById("inServerPlaceId").value, 10) || Number(STATE.live_server?.place_id || 0);
    if (!pid) { toast("Введи PlaceId игры!", "err"); return; }
    const box = document.getElementById("serversListBox"); box.innerHTML = `<p class="card-desc">Загружаем серверы ${pid}...</p>`;
    const res = await pywebview.api.find_public_servers(pid, sortOrder);
    if (!res.ok || !res.servers.length) { box.innerHTML = `<p class="card-desc">${esc(res.error || "Серверы не найдены.")}</p>`; return; }
    box.innerHTML = "";
    res.servers.forEach((s) => {
      const row = document.createElement("div"); row.className = "server-row";
      row.innerHTML = `<span>👥 <b>${s.playing}/${s.maxPlayers}</b> • 📡 ${s.ping || "?"} ms • ⚡ ${s.fps} FPS</span><button class="btn btn-primary" style="padding:5px 12px;font-size:12px;">Войти</button>`;
      row.querySelector("button").onclick = async () => { const lr = await pywebview.api.launch_place(pid, s.id); toast(lr.ok ? "Залетаем! 🎯" : (lr.error || "Ошибка"), lr.ok ? "ok" : "err"); };
      box.appendChild(row);
    });
  };
  document.getElementById("btnFindEmpty").onclick = () => searchServers("Asc");
  document.getElementById("btnFindFull").onclick = () => searchServers("Desc");

  // Translator
  document.getElementById("btnSlangMode").onclick = async () => { const nv = !STATE.config.translator.slang_mode; STATE.config.translator.slang_mode = nv; await pywebview.api.update_translator({ slang_mode: nv }); syncUI(); };
  document.getElementById("btnTrRuEn").onclick = async () => { const r = await pywebview.api.translate_quick(document.getElementById("inQuickTr").value, "en", STATE.config.translator.slang_mode); document.getElementById("outQuickTr").value = r.translated || r.error || ""; if (r.ok) { try { await navigator.clipboard.writeText(r.translated); } catch {} toast("Скопировано в буфер! 💬"); } };
  document.getElementById("btnTrEnRu").onclick = async () => { const r = await pywebview.api.translate_quick(document.getElementById("inQuickTr").value, "ru", false); document.getElementById("outQuickTr").value = r.translated || r.error || ""; };
  document.getElementById("btnSaveOcrBox").onclick = async () => { const reg = { x: parseInt(document.getElementById("ocrX").value,10)||10, y: parseInt(document.getElementById("ocrY").value,10)||40, w: parseInt(document.getElementById("ocrW").value,10)||460, h: parseInt(document.getElementById("ocrH").value,10)||280 }; STATE.config.translator.ocr_region = reg; await pywebview.api.update_translator({ ocr_region: reg }); toast("Зона OCR сохранена ✅"); };
  document.getElementById("btnTestOcr").onclick = async () => { toast("Сканируем экран..."); const r = await pywebview.api.test_ocr_chat(); if (r.ok) { document.getElementById("outQuickTr").value = r.translated; toast("OCR переведён! 👁️"); } else toast(r.error || "OCR ошибка", "err"); };

  // Autoclicker & Macros (Live Key/Combo Recorder!)
  const saveAc = async (overrideTrig = undefined) => {
    const trig = overrideTrig !== undefined ? overrideTrig : (STATE.config.automation.autoclicker.trigger_key || "");
    const r = await pywebview.api.update_automation({
      autoclicker: {
        enabled: document.getElementById("swAutoclicker").checked,
        cps: parseInt(document.getElementById("inAcCps").value, 10) || 12,
        button: document.getElementById("selAcBtn").value,
        mode: document.getElementById("selAcMode").value,
        trigger_key: trig,
      }
    });
    if (r.ok) { STATE.config.automation = r.automation; STATE.overlay_running = r.overlay_running; syncUI(); }
  };
  document.getElementById("inAcCps").oninput = (e) => { document.getElementById("vAcCps").textContent = `${e.target.value} CPS`; };
  ["swAutoclicker","inAcCps","selAcBtn","selAcMode"].forEach((id) => { document.getElementById(id).onchange = () => saveAc(); });
  document.getElementById("btnBindAc").onclick = () => {
    const btn = document.getElementById("btnBindAc");
    startRecording(btn, STATE.config.automation.autoclicker.trigger_key || "", async (combo) => {
      await saveAc(combo);
      toast(`Автокликер: ${combo}`);
    });
  };
  document.getElementById("btnClearAc").onclick = () => saveAc("");

  document.getElementById("btnBindNewMac").onclick = () => {
    const btn = document.getElementById("btnBindNewMac");
    startRecording(btn, NEW_MACRO_BIND, (combo) => { NEW_MACRO_BIND = combo; });
  };
  document.getElementById("btnClearNewMac").onclick = () => {
    NEW_MACRO_BIND = "";
    setBindBtnLabel(document.getElementById("btnBindNewMac"), "");
  };

  document.getElementById("swAntiAfk").onchange = async (e) => { const r = await pywebview.api.update_automation({ anti_afk_enabled: e.target.checked }); if (r.ok) { STATE.config.automation = r.automation; STATE.overlay_running = r.overlay_running; syncUI(); } };
  document.getElementById("swEcoRamAuto").onchange = async (e) => { const r = await pywebview.api.update_automation({ eco_ram_auto: e.target.checked }); if (r.ok) { STATE.config.automation = r.automation; syncUI(); } };
  document.querySelectorAll("[data-grid]").forEach((b) => { b.onclick = async () => { const r = await pywebview.api.arrange_window_grid(b.dataset.grid); toast(r.ok ? `Выстроено окон: ${r.count} (${r.layout}) 🪟` : (r.error || "Окна не найдены"), r.ok ? "ok" : "err"); }; });

  document.getElementById("btnAddMacro").onclick = async () => {
    const name = document.getElementById("inMacName").value.trim() || "Новый макрос", raw = document.getElementById("inMacSteps").value.trim();
    if (!raw) { toast("Укажи шаги, напр: Q:40, LMB:60 или MOVE:420:0:20", "err"); return; }
    const steps = raw.split(",").map((part) => {
      const cols = part.trim().split(":");
      const k = (cols[0] || "Q").trim().toUpperCase();
      if (k === "MOVE") return { type: "mouse_move", dx: parseInt(cols[1],10)||0, dy: parseInt(cols[2],10)||0, delay_ms: parseInt(cols[3],10)||20 };
      const delay_ms = parseInt(cols[1],10) || 40;
      if (k === "LMB" || k === "RMB" || k === "MMB") return { type: "mouse", button: k.toLowerCase(), delay_ms };
      return { type: "key", key: k, delay_ms };
    });
    const list = listOrEmpty(STATE.config.automation.macros);
    list.push({ id: `m_${Date.now()}`, name, enabled: true, trigger_key: NEW_MACRO_BIND, mode: "once", steps });
    await pywebview.api.save_macros_list(list);
    document.getElementById("inMacName").value = ""; document.getElementById("inMacSteps").value = "";
    NEW_MACRO_BIND = ""; setBindBtnLabel(document.getElementById("btnBindNewMac"), "");
    renderDynamicLists(); toast(`Макрос «${name}» добавлен! ⚡`);
  };

  // Hub, Discord RPC & Priced Skin Inspector
  document.getElementById("btnAddFav").onclick = async () => {
    const pid = parseInt(document.getElementById("inFavPlaceId").value, 10); if (!pid) { toast("Введи PlaceId!", "err"); return; }
    const r = await pywebview.api.add_favorite_game(pid, document.getElementById("inFavNote").value.trim());
    if (r.ok) { STATE.config.quick_hub.favorites = r.favorites; document.getElementById("inFavPlaceId").value = ""; document.getElementById("inFavNote").value = ""; renderDynamicLists(); toast(`Добавлено: ${r.added} 🎮`); }
  };

  document.getElementById("linkDiscordPortal").onclick = (e) => { e.preventDefault(); pywebview.api.open_url("https://discord.com/developers/applications"); };
  document.getElementById("swDiscordRpc").onchange = async (e) => {
    const cid = document.getElementById("inRpcClientId").value.trim();
    const r = await pywebview.api.update_discord_rpc({ enabled: e.target.checked, client_id: cid });
    if (r.ok) { STATE.config.discord_rpc = r.discord_rpc; STATE.live_rpc = r.live_rpc; syncUI(); }
  };
  document.getElementById("inRpcClientId").onchange = async (e) => {
    const cid = e.target.value.trim();
    STATE.config.discord_rpc.client_id = cid;
    await pywebview.api.update_discord_rpc({ client_id: cid });
  };
  document.getElementById("btnTestRpc").onclick = async () => {
    const cid = document.getElementById("inRpcClientId").value.trim();
    toast("Проверяем подключение к Discord...");
    const r = await pywebview.api.test_discord_rpc(cid);
    STATE.live_rpc = r.status;
    renderRpcStatus(r.status);
    toast(r.ok ? "Discord RPC подключён! 💜" : (r.status?.message || "Ошибка RPC"), r.ok ? "ok" : "err");
  };
  document.querySelectorAll("[data-rpc-key]").forEach((b) => { b.onclick = async () => { const k = b.dataset.rpcKey, nv = !(STATE.config.discord_rpc[k] !== false); STATE.config.discord_rpc[k] = nv; await pywebview.api.update_discord_rpc({ [k]: nv }); syncUI(); }; });
  document.getElementById("btnSaveRpcState").onclick = async () => { const v = document.getElementById("inRpcState").value; STATE.config.discord_rpc.custom_state = v; await pywebview.api.update_discord_rpc({ custom_state: v }); toast("Статус Discord RPC обновлён 💜"); };

  document.getElementById("btnCheckRadar").onclick = async () => {
    const out = document.getElementById("radarResult"); out.textContent = "Проверяем CDN Roblox...";
    const r = await pywebview.api.check_update_radar();
    if (!r.ok) { out.textContent = `Ошибка: ${r.error}`; return; }
    out.innerHTML = r.up_to_date ? `<span style="color:#4ade80;">✅ Актуальная версия!</span> (${esc(r.live)})` : `<span style="color:#fbbf24;">⚠️ Вышла обнова!</span> Установлено: <b>${esc(r.installed)}</b> → Live: <b>${esc(r.live)}</b>`;
  };

  // Stage 4 Item 1: Skin Inspector WITH Total Robux + Individual Item Prices!
  document.getElementById("btnInspectSkin").onclick = async () => {
    const q = document.getElementById("inSkinQuery").value.trim(); if (!q) return;
    const out = document.getElementById("skinInspectorOut"); out.innerHTML = `<p class="card-desc">Загружаем скин и цены вещей игрока ${esc(q)}...</p>`;
    const r = await pywebview.api.inspect_skin(q);
    if (!r.ok) { out.innerHTML = `<p style="color:#fb7185;">❌ ${esc(r.error)}</p>`; return; }
    const totalFmt = Number(r.total_robux || 0).toLocaleString("ru-RU");
    const itemsHtml = (r.assets || []).map((a) => `
      <button class="asset-chip" data-open-url="${esc(a.url)}">
        <span>${esc(a.name)}</span>
        <span class="card-desc">(${esc(a.type)})</span>
        <span class="price-badge ${esc(a.price_kind || "unknown")}">${esc(a.price_label || "—")}</span>
      </button>`).join("");
    out.innerHTML = `
      <div class="skin-result">
        <img class="skin-render" src="${esc(r.fullbody || r.headshot)}" alt="" />
        <div style="flex:1;min-width:0;">
          <div style="display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
            <strong style="font-size:17px;">${esc(r.display_name)}</strong>
            <span class="pill-tag">@${esc(r.username)} • ID: ${r.user_id}</span>
            <span class="pill-tag">${esc(r.avatar_type)}</span>
            <span class="skin-total-pill">💎 Итого: ${totalFmt} R$</span>
          </div>
          <div class="card-desc" style="margin-bottom:10px;">
            Регистрация: ${esc(r.created)} • Вещей: <b>${(r.assets||[]).length}</b> • Free: <b>${r.free_count || 0}</b> • Offsale: <b>${r.offsale_count || 0}</b>${r.limited_count ? ` • Limited: <b>${r.limited_count}</b>` : ""}
          </div>
          <div>${itemsHtml || '<span class="card-desc">Нет аксессуаров</span>'}</div>
        </div>
      </div>`;
    out.querySelectorAll("[data-open-url]").forEach((b) => { b.onclick = () => pywebview.api.open_url(b.dataset.openUrl); });
  };

  document.getElementById("btnAddProfile").onclick = async () => {
    const pid = parseInt(document.getElementById("inProfPid").value, 10); if (!pid) return;
    const profs = listOrEmpty(STATE.config.quick_hub.game_profiles);
    profs.push({ place_id: pid, name: document.getElementById("inProfName").value.trim() || `Place ${pid}`, fastflags_preset: document.getElementById("inProfFf").value, shader_preset: document.getElementById("inProfSh").value, crosshair: false });
    await pywebview.api.save_hub_list("game_profiles", profs); document.getElementById("inProfPid").value = ""; document.getElementById("inProfName").value = ""; renderDynamicLists(); toast("Профиль добавлен 🎛️");
  };
  document.getElementById("btnAddVip").onclick = async () => {
    const name = document.getElementById("inVipName").value.trim(), url = document.getElementById("inVipUrl").value.trim(); if (!name || !url) return;
    const vips = listOrEmpty(STATE.config.quick_hub.vip_servers); vips.push({ name, url });
    await pywebview.api.save_hub_list("vip_servers", vips); document.getElementById("inVipName").value = ""; document.getElementById("inVipUrl").value = ""; renderDynamicLists(); toast("VIP сохранён 🔑");
  };
  document.getElementById("btnAddAlt").onclick = async () => {
    const username = document.getElementById("inAltUser").value.trim(); if (!username) return;
    const alts = listOrEmpty(STATE.config.quick_hub.alts); alts.push({ username, note: document.getElementById("inAltNote").value.trim() });
    await pywebview.api.save_hub_list("alts", alts); document.getElementById("inAltUser").value = ""; document.getElementById("inAltNote").value = ""; renderDynamicLists(); toast(`Альт ${username} добавлен 👥`);
  };

  // Shaders / Mods / Avatar / Launch / Basic
  const onShaderToggle = async (checked) => { const p = checked && STATE.config.shaders.preset === "off" ? "rtx_glow" : STATE.config.shaders.preset; const r = await pywebview.api.update_shaders({ enabled: checked, preset: p }); if (r.ok) { STATE.config.shaders = r.shaders; STATE.overlay_running = r.overlay_running; syncUI(); toast(checked ? `Шейдер ВКЛ (${p}) 🌈` : "Шейдер выключен"); } };
  document.getElementById("swShaders").onchange = (e) => onShaderToggle(e.target.checked);
  document.getElementById("qShaders").onchange = (e) => onShaderToggle(e.target.checked);
  const selTierEl = document.getElementById("selShTier"); if (selTierEl) selTierEl.onchange = async (e) => { const r = await pywebview.api.update_shaders({ tier: e.target.value, bloom_enabled: e.target.value !== "lite" }); if (r.ok) { STATE.config.shaders = r.shaders; syncUI(); toast(`Уровень шейдера: ${e.target.value.toUpperCase()}`); } };
  document.getElementById("btnResetShaders").onclick = async () => { const r = await pywebview.api.reset_shaders(); if (r.ok) { STATE.config.shaders = r.shaders; syncUI(); toast("Цвета сброшены ✅"); } };
  const applyCustomShaderSliders = async () => {
    const r = await pywebview.api.update_shaders({ enabled: true, preset: "custom", gamma: Number(document.getElementById("inShGamma").value)/100, contrast: Number(document.getElementById("inShContrast").value)/100, brightness: Number(document.getElementById("inShBright").value)/100, r_mul: Number(document.getElementById("inShR").value)/100, g_mul: Number(document.getElementById("inShG").value)/100, b_mul: Number(document.getElementById("inShB").value)/100, tint_hex: document.getElementById("inShTint").value, tint_alpha: Number(document.getElementById("inShTintAlpha").value)/100, scanlines: document.getElementById("swShScanlines").checked });
    if (r.ok) { STATE.config.shaders = r.shaders; STATE.overlay_running = r.overlay_running; syncUI(); }
  };
  ["inShGamma","inShContrast","inShBright","inShR","inShG","inShB","inShTint","inShTintAlpha","swShScanlines"].forEach((id) => { document.getElementById(id).onchange = applyCustomShaderSliders; });

  document.getElementById("btnCustomCursor").onclick = async () => { const r = await pywebview.api.pick_custom_mod_file("cursor"); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Курсор: ${r.filename}`); } };
  document.getElementById("btnCustomSound").onclick = async () => { const r = await pywebview.api.pick_custom_mod_file("death_sound"); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Звук: ${r.filename}`); } };
  document.getElementById("btnCustomFont").onclick = async () => { const r = await pywebview.api.pick_custom_mod_file("font"); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast(`Шрифт: ${r.filename}`); } };
  document.getElementById("swSmoothPlastic").onchange = async (e) => { const r = await pywebview.api.apply_mod_item("smooth_plastic", e.target.checked); if (r.ok) { STATE.config.mods = r.mods; syncUI(); } };
  document.getElementById("btnRestoreMods").onclick = async () => { const r = await pywebview.api.restore_all_mods(); if (r.ok) { STATE.config.mods = r.mods; syncUI(); toast("Моды откачены ✅"); } };
  document.getElementById("btnSaveWindowTitle").onclick = async () => { const v = document.getElementById("inWindowTitle").value; STATE.config.launch.custom_window_title = v; await pywebview.api.update_launch({ custom_window_title: v }); toast("Заголовок обновлён ✅"); };

  const onHeadless = async (c) => { STATE.config.avatar_mods.headless_enabled = c; const r = await pywebview.api.toggle_headless(c); if (r.status) STATE.avatar_status = r.status; syncUI(); toast(r.ok ? (c ? "Headless ВКЛ 👻" : "Headless ВЫКЛ") : (r.error||"Ошибка"), r.ok?"ok":"err"); };
  document.getElementById("qHeadless").onchange = (e) => onHeadless(e.target.checked); document.getElementById("swHeadless").onchange = (e) => onHeadless(e.target.checked);
  const onKorblox = async (c) => { STATE.config.avatar_mods.korblox_enabled = c; const r = await pywebview.api.toggle_korblox(c); if (r.status) STATE.avatar_status = r.status; syncUI(); toast(r.ok ? (c ? "Korblox ВКЛ 🦵" : "Korblox ВЫКЛ") : (r.error||"Ошибка"), r.ok?"ok":"err"); };
  document.getElementById("qKorblox").onchange = (e) => onKorblox(e.target.checked); document.getElementById("swKorblox").onchange = (e) => onKorblox(e.target.checked);
  document.getElementById("swAutoReapply").onchange = async (e) => { STATE.config.avatar_mods.auto_reapply_on_update = e.target.checked; await pywebview.api.update_avatar_settings({ auto_reapply_on_update: e.target.checked }); };
  document.getElementById("btnRestoreAvatar").onclick = async () => { const r = await pywebview.api.restore_avatar_defaults(); STATE.config.avatar_mods.headless_enabled = STATE.config.avatar_mods.korblox_enabled = false; if (r.status) STATE.avatar_status = r.status; syncUI(); toast("Восстановлено ✅"); };
  document.getElementById("btnImportMesh").onclick = async () => { const r = await pywebview.api.import_custom_mesh(); if (r.ok) { STATE.avatar_status.meshes = r.meshes; syncUI(); toast(`Загружен: ${r.name}`); } };

  const onStealth = async (c) => { STATE.config.launch.stealth_mode = c; await pywebview.api.update_launch({ stealth_mode: c }); syncUI(); toast(c ? "Стелс ВКЛ 🛡️" : "Стелс ВЫКЛ"); };
  document.getElementById("qStealth").onchange = (e) => onStealth(e.target.checked); document.getElementById("swStealth").onchange = (e) => onStealth(e.target.checked);
  const onMulti = async (c) => { STATE.config.launch.multi_instance = c; const r = await pywebview.api.update_launch({ multi_instance: c }); if (r.rust) STATE.rust = r.rust; syncUI(); };
  document.getElementById("qMulti").onchange = (e) => onMulti(e.target.checked); document.getElementById("swMulti").onchange = (e) => onMulti(e.target.checked);
  document.getElementById("swProtocol").onchange = async (e) => { const r = await pywebview.api.toggle_protocol(e.target.checked); if (r.ok) { STATE.protocol_registered = r.registered; syncUI(); } };
  document.getElementById("swStudio").onchange = async (e) => { STATE.config.launch.studio_mode = e.target.checked; await pywebview.api.update_launch({ studio_mode: e.target.checked }); };

  document.querySelectorAll("#fpsChips .chip").forEach((c) => { c.onclick = () => { document.getElementById("inFpsCap").value = c.dataset.fps; document.querySelectorAll("#fpsChips .chip").forEach((x) => x.classList.remove("active")); c.classList.add("active"); }; });
  document.getElementById("inGraphics").oninput = (e) => { const v = Number(e.target.value); document.getElementById("lblGraphics").textContent = v === 0 ? "Авто (0)" : `${v} / 21`; };
  document.getElementById("btnSaveBasic").onclick = async () => {
    const p = { fps_cap: parseInt(document.getElementById("inFpsCap").value,10)||240, graphics_quality: parseInt(document.getElementById("inGraphics").value,10)||0, mouse_sensitivity: parseFloat(document.getElementById("inSens").value)||0.5, fullscreen: document.getElementById("inFullscreen").checked, reduced_motion: document.getElementById("inReducedMotion").checked };
    STATE.config.basic_settings = p; const r = await pywebview.api.save_basic_settings(p); syncUI(); toast(r.applied_to_disk ? "GlobalBasicSettings обновлён! ⚡" : "Сохранено");
  };
  document.getElementById("btnCleanCache").onclick = async () => { const r = await pywebview.api.clean_cache(); if (r.ok) toast(`Освобождено ${r.freed_mb} МБ 🧹`); };
  document.getElementById("btnRepairRoblox").onclick = async () => { const r = await pywebview.api.repair_roblox(); toast(r.ok ? r.message : (r.error||"Ошибка"), r.ok?"ok":"err"); };
  document.getElementById("btnTrimRam").onclick = async () => { const r = await pywebview.api.trim_ram(); toast(r.ok ? `Сжато окон: ${r.trimmed}` : "Нет окон", r.ok?"ok":"err"); };

  // FastFlags: Presets + Doctor (+ File Import) + Unrestricted Raw (+ File Import)
  document.querySelectorAll("#presetChips .chip").forEach((c) => { c.onclick = async () => { const r = await pywebview.api.set_fastflags_preset(c.dataset.preset); if (r.ok) { STATE.config.fastflags = r.fastflags; syncUI(); renderFastFlagsCatalog(document.getElementById("flagSearch").value); toast(`Пресет: ${c.dataset.preset}`); } }; });
  document.getElementById("flagSearch").oninput = (e) => renderFastFlagsCatalog(e.target.value);

  document.getElementById("btnDoctorImportFile").onclick = async () => {
    const r = await pywebview.api.import_fastflags_file();
    if (r.ok) { document.getElementById("doctorInput").value = r.content; toast(`Загружен файл: ${r.filename} 📂`); }
  };
  const runDoctor = async (apply) => {
    const rep = await pywebview.api.run_config_doctor(document.getElementById("doctorInput").value, apply);
    const box = document.getElementById("doctorReport"); box.classList.add("visible");
    if (!rep.ok) { box.innerHTML = `<strong style="color:#fb7185;">❌ ${esc(rep.error)}</strong>`; return; }
    document.getElementById("doctorInput").value = JSON.stringify(rep.valid_flags, null, 2);
    box.innerHTML = `<strong style="color:#4ade80;">✅ Безопасных: ${Object.keys(rep.valid_flags).length}</strong> • Вырезано опасных: <b>${rep.removed_dangerous.length}</b> • Вне Allowlist: <b>${rep.removed_non_allowlist.length}</b>`;
    if (apply) { STATE.config.fastflags.preset = "custom"; STATE.config.fastflags.custom_json = rep.valid_flags; syncUI(); toast("Очищенный конфиг применён! 🩺"); }
  };
  document.getElementById("btnDoctorScan").onclick = () => runDoctor(false);
  document.getElementById("btnDoctorApply").onclick = () => runDoctor(true);

  document.getElementById("btnRawImportFile").onclick = async () => {
    const r = await pywebview.api.import_fastflags_file();
    if (r.ok) { document.getElementById("rawFlagsInput").value = r.content; toast(`Загружен Raw-файл: ${r.filename} 📂`); }
  };
  document.getElementById("swRawFlagsEnabled").onchange = async (e) => {
    const r = await pywebview.api.apply_raw_fastflags(document.getElementById("rawFlagsInput").value, e.target.checked);
    if (r.ok) { STATE.config.fastflags.raw_enabled = r.raw_enabled; STATE.config.fastflags.raw_json = r.flags; toast(e.target.checked ? `Raw FastFlags ВКЛ (${r.count} шт.) ⚠️` : "Raw FastFlags выключены"); }
    else { e.target.checked = false; toast(r.error || "Ошибка JSON", "err"); }
  };
  document.getElementById("btnRawApply").onclick = async () => {
    const r = await pywebview.api.apply_raw_fastflags(document.getElementById("rawFlagsInput").value, true);
    if (r.ok) {
      STATE.config.fastflags.raw_enabled = true; STATE.config.fastflags.raw_json = r.flags;
      document.getElementById("rawFlagsInput").value = JSON.stringify(r.flags, null, 2);
      syncUI();
      toast(`Применено Raw FastFlags: ${r.count} шт. 🔥`);
    } else toast(r.error || "Ошибка JSON", "err");
  };
  document.getElementById("btnRawClear").onclick = async () => {
    await pywebview.api.clear_raw_fastflags();
    STATE.config.fastflags.raw_enabled = false; STATE.config.fastflags.raw_json = {};
    document.getElementById("rawFlagsInput").value = "";
    syncUI(); toast("Raw FastFlags очищены ✅");
  };

  document.getElementById("btnExportBundle").onclick = async () => { const r = await pywebview.api.export_bundle(); if (r.ok) toast("Экспортировано 📦"); };
  document.getElementById("btnImportBundle").onclick = async () => { const r = await pywebview.api.import_bundle(); if (r.ok) { STATE.config = r.config; syncUI(); renderFastFlagsCatalog(); toast("Сборка загружена! 🔥"); } };

  document.getElementById("inBlur").oninput = async (e) => { STATE.config.ui.glass_blur = Number(e.target.value); applyTheme(); await pywebview.api.update_ui({ glass_blur: STATE.config.ui.glass_blur }); };
  document.getElementById("inRadius").oninput = async (e) => { STATE.config.ui.corner_radius = Number(e.target.value); applyTheme(); await pywebview.api.update_ui({ corner_radius: STATE.config.ui.corner_radius }); };
  document.getElementById("inAccent").oninput = async (e) => { STATE.config.ui.accent_override = e.target.value; applyTheme(); await pywebview.api.update_ui({ accent_override: e.target.value }); };
  document.getElementById("btnResetAccent").onclick = async () => { STATE.config.ui.accent_override = ""; applyTheme(); await pywebview.api.update_ui({ accent_override: "" }); };
  document.getElementById("swAnim").onchange = async (e) => { STATE.config.ui.animations = e.target.checked; applyTheme(); await pywebview.api.update_ui({ animations: e.target.checked }); };
  document.getElementById("btnPickBg").onclick = async () => { const r = await pywebview.api.pick_custom_background(); if (r.ok) { STATE.config.ui.custom_bg = r.custom_bg; applyTheme(); toast(`Фон: ${r.filename}`); } };
  document.getElementById("btnClearBg").onclick = async () => { await pywebview.api.clear_custom_background(); STATE.config.ui.custom_bg = ""; applyTheme(); toast("Фон сброшен"); };
  document.getElementById("selLanguage").onchange = async (e) => { STATE.config.ui.language = e.target.value; await pywebview.api.update_ui({ language: e.target.value }); applyI18n(); renderFastFlagsCatalog(document.getElementById("flagSearch").value); toast("Язык обновлён 🌍"); };
}

window.addEventListener("pywebviewready", async () => {
  STATE = await pywebview.api.get_initial_state();
  renderStaticGrids();
  bindEvents();
  syncUI();
  renderFastFlagsCatalog();
  // Periodic refresh of live server + Discord RPC status every 4s
  setInterval(async () => {
    try {
      const [sr, rr] = await Promise.all([pywebview.api.get_live_server(), pywebview.api.get_live_rpc_status()]);
      if (sr?.ok) { STATE.live_server = sr.server; renderLiveServerCard(sr.server); }
      if (rr?.ok) { STATE.live_rpc = rr.rpc; renderRpcStatus(rr.rpc); }
    } catch {}
  }, 4000);
});
