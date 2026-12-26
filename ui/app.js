let STATE = null;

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

const HOTKEY_LABELS = [
  ["toggle_hud", "Вкл/Выкл Мини-HUD"],
  ["toggle_keystrokes", "Вкл/Выкл Keystrokes"],
  ["toggle_music", "Вкл/Выкл Музыку"],
  ["toggle_crosshair", "Вкл/Выкл Прицел"],
  ["cycle_shader", "Сменить Шейдер"],
  ["toggle_ghost", "Режим призрака / Драг"],
];
const HK_OPTIONS = ["", "F1","F2","F3","F4","F5","F6","F7","F8","F9","F10","F11","F12","INSERT","HOME","END"];

function toast(msg, type = "ok") {
  const box = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateX(20px)";
    el.style.transition = "0.25s";
    setTimeout(() => el.remove(), 260);
  }, 3200);
}

function getLangCode() {
  const pref = STATE?.config?.ui?.language || "auto";
  return pref === "auto" ? (STATE?.system_language || "ru") : pref;
}

function applyI18n() {
  const code = getLangCode();
  const dict = window.I18N[code] || window.I18N.en;
  const fallback = window.I18N.en;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    const val = dict[key] || fallback[key];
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
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, 96, 96);
  const ch = STATE.config.overlays.crosshair;
  const mid = 48;
  const sz = Number(ch.size || 10);
  const th = Number(ch.thickness || 2);
  const gap = Number(ch.gap || 4);
  const col = ch.color || "#38bdf8";
  const out = !!ch.outline;

  const line = (x1, y1, x2, y2) => {
    if (out) {
      ctx.strokeStyle = "#000"; ctx.lineWidth = th + 2;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }
    ctx.strokeStyle = col; ctx.lineWidth = th;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  };

  if (ch.style === "dot" || ch.style === "cross_dot") {
    const r = Math.max(1.5, th);
    if (out) { ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(mid, mid, r + 1.2, 0, Math.PI * 2); ctx.fill(); }
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(mid, mid, r, 0, Math.PI * 2); ctx.fill();
  }
  if (ch.style === "cross" || ch.style === "cross_dot") {
    line(mid - gap - sz, mid, mid - gap, mid);
    line(mid + gap, mid, mid + gap + sz, mid);
    line(mid, mid - gap - sz, mid, mid - gap);
    line(mid, mid + gap, mid, mid + gap + sz);
  } else if (ch.style === "t_cross") {
    line(mid - gap - sz, mid, mid - gap, mid);
    line(mid + gap, mid, mid + gap + sz, mid);
    line(mid, mid + gap, mid, mid + gap + sz);
  } else if (ch.style === "circle") {
    if (out) { ctx.strokeStyle = "#000"; ctx.lineWidth = th + 2; ctx.beginPath(); ctx.arc(mid, mid, Math.max(4, sz), 0, Math.PI * 2); ctx.stroke(); }
    ctx.strokeStyle = col; ctx.lineWidth = th; ctx.beginPath(); ctx.arc(mid, mid, Math.max(4, sz), 0, Math.PI * 2); ctx.stroke();
  }
}

function renderStaticGrids() {
  // Themes grid
  const tGrid = document.getElementById("themeGrid");
  tGrid.innerHTML = "";
  THEMES.forEach((t) => {
    const card = document.createElement("div");
    card.className = "theme-card";
    card.dataset.themeId = t.id;
    card.innerHTML = `<div class="swatch" style="background:${t.grad}"></div><strong style="font-size:12.5px;">${t.name}</strong>`;
    card.onclick = async () => {
      STATE.config.ui.theme = t.id;
      applyTheme();
      await pywebview.api.update_ui({ theme: t.id });
      toast(`Тема: ${t.name}`);
    };
    tGrid.appendChild(card);
  });

  // Splash styles grid
  const sGrid = document.getElementById("splashStyleGrid");
  sGrid.innerHTML = "";
  SPLASH_STYLES.forEach((st) => {
    const card = document.createElement("div");
    card.className = "theme-card";
    card.dataset.splashStyle = st.id;
    card.innerHTML = `<div class="splash-mini-preview" style="background:${st.bg}"><div class="splash-mini-bar"></div></div><strong style="font-size:12.5px;">${st.name}</strong>`;
    card.onclick = async () => {
      STATE.config.splash.style = st.id;
      await pywebview.api.update_splash({ style: st.id });
      syncUI();
      toast(`Стиль загрузчика: ${st.name}`);
    };
    sGrid.appendChild(card);
  });

  // Shader presets chips
  const shBox = document.getElementById("shaderPresetChips");
  shBox.innerHTML = "";
  Object.entries(STATE.gallery.shader_presets || {}).forEach(([id, obj]) => {
    const b = document.createElement("button");
    b.className = "chip";
    b.dataset.shPreset = id;
    b.textContent = obj.name_ru || id;
    b.onclick = async () => {
      const res = await pywebview.api.update_shaders({ preset: id, enabled: id !== "off" });
      if (res.ok) {
        STATE.config.shaders = res.shaders;
        STATE.overlay_running = res.overlay_running;
        syncUI();
        toast(`Шейдер: ${obj.name_ru}`);
      }
    };
    shBox.appendChild(b);
  });

  // Asset Gallery: Mod Packs
  const pkBox = document.getElementById("modPacksChips");
  pkBox.innerHTML = "";
  Object.entries(STATE.gallery.packs || {}).forEach(([id, pk]) => {
    const b = document.createElement("button");
    b.className = "chip";
    b.dataset.modPack = id;
    b.textContent = pk.name;
    b.onclick = async () => {
      const res = await pywebview.api.apply_mod_pack(id);
      if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Пак применён: ${pk.name} 📦`); }
    };
    pkBox.appendChild(b);
  });

  // Asset Gallery: Cursors
  const cGrid = document.getElementById("cursorsGrid");
  cGrid.innerHTML = "";
  (STATE.gallery.cursors || []).forEach((c) => {
    const card = document.createElement("div");
    card.className = "gallery-card";
    card.dataset.cursorId = c.id;
    const prev = c.preview ? `<img src="${c.preview}" alt=""/>` : `<span class="card-desc">Дефолт</span>`;
    card.innerHTML = `<div class="gallery-thumb cursor-box">${prev}</div><strong style="font-size:12.5px;">${c.name}</strong>`;
    card.onclick = async () => {
      const res = await pywebview.api.apply_mod_item("cursor", c.id);
      if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Курсор: ${c.name}`); }
      else toast(res.error || "Ошибка", "err");
    };
    cGrid.appendChild(card);
  });

  // Asset Gallery: Skyboxes
  const skGrid = document.getElementById("skyboxesGrid");
  skGrid.innerHTML = "";
  (STATE.gallery.skyboxes || []).forEach((sk) => {
    const card = document.createElement("div");
    card.className = "gallery-card";
    card.dataset.skyId = sk.id;
    const prev = sk.preview ? `<img class="gallery-thumb" src="${sk.preview}" alt=""/>` : `<div class="gallery-thumb"><span class="card-desc">Стандартное небо</span></div>`;
    card.innerHTML = `${prev}<strong style="font-size:12.5px;">${sk.name}</strong>`;
    card.onclick = async () => {
      const res = await pywebview.api.apply_mod_item("skybox", sk.id);
      if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Небо: ${sk.name} 🌌`); }
      else toast(res.error || "Ошибка", "err");
    };
    skGrid.appendChild(card);
  });

  // Sounds & Fonts chips
  const sndBox = document.getElementById("soundsChips");
  sndBox.innerHTML = "";
  (STATE.gallery.sounds || []).forEach((s) => {
    const b = document.createElement("button");
    b.className = "chip"; b.dataset.sndId = s.id; b.textContent = s.name;
    b.onclick = async () => {
      const res = await pywebview.api.apply_mod_item("death_sound", s.id);
      if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Звук: ${s.name}`); }
    };
    sndBox.appendChild(b);
  });

  const fntBox = document.getElementById("fontsChips");
  fntBox.innerHTML = "";
  (STATE.gallery.fonts || []).forEach((f) => {
    const b = document.createElement("button");
    b.className = "chip"; b.dataset.fntId = f.id; b.textContent = f.name;
    b.onclick = async () => {
      const res = await pywebview.api.apply_mod_item("font", f.id);
      if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Шрифт: ${f.name}`); }
      else toast(res.error || "Ошибка", "err");
    };
    fntBox.appendChild(b);
  });

  // Global Hotkeys grid
  const hkGrid = document.getElementById("hotkeysGrid");
  hkGrid.innerHTML = "";
  HOTKEY_LABELS.forEach(([key, label]) => {
    const item = document.createElement("div");
    item.className = "hk-item";
    const opts = HK_OPTIONS.map((o) => `<option value="${o}">${o || "Выкл"}</option>`).join("");
    item.innerHTML = `<span>${label}</span><select data-hk="${key}">${opts}</select>`;
    hkGrid.appendChild(item);
    const sel = item.querySelector("select");
    sel.onchange = async () => {
      STATE.config.hotkeys[key] = sel.value;
      await pywebview.api.update_hotkeys({ [key]: sel.value });
      toast(`Хоткей ${label}: ${sel.value || "Выкл"}`);
    };
  });
}

function renderMeshes(meshes) {
  const list = document.getElementById("meshList");
  list.innerHTML = "";
  (meshes || []).forEach((m) => {
    const div = document.createElement("div");
    div.className = "mesh-item";
    const kb = (m.size / 1024).toFixed(1);
    const badge = m.ready
      ? `<span class="pill-tag">${m.source === "custom" ? "Свой" : "Встроен"} • ${kb} KB</span>`
      : `<span class="pill-tag" style="color:#fb7185;background:rgba(244,63,94,0.18)">Нет файла</span>`;
    div.innerHTML = `<strong>${m.name}</strong>${badge}`;
    list.appendChild(div);
  });
}

function renderFastFlagsCatalog(filter = "") {
  const box = document.getElementById("flagsCatalogList");
  box.innerHTML = "";
  const lang = getLangCode();
  const enabled = STATE.config.fastflags.enabled_flags || {};
  const q = filter.trim().toLowerCase();

  (STATE.fastflags_catalog || []).forEach((item) => {
    const title = lang === "ru" ? item.name_ru : item.name_en;
    const desc = lang === "ru" ? item.desc_ru : item.desc_en;
    if (q && !item.flag.toLowerCase().includes(q) && !title.toLowerCase().includes(q)) return;

    const row = document.createElement("div");
    row.className = "setting-row";
    const curVal = enabled[item.flag];
    const controlHtml = item.type === "bool"
      ? `<label class="switch"><input type="checkbox" data-flag="${item.flag}" ${curVal === true ? "checked" : ""} /><span class="slider"></span></label>`
      : `<input type="number" data-flag-int="${item.flag}" min="${item.min}" max="${item.max}" value="${curVal !== undefined ? curVal : item.default}" style="width:92px;" />`;

    row.innerHTML = `<div><strong>${title}</strong> <span class="pill-tag">${item.flag}</span><div class="card-desc">${desc}</div></div>${controlHtml}`;
    box.appendChild(row);
  });

  box.querySelectorAll("input[data-flag]").forEach((inp) => {
    inp.onchange = async () => {
      const res = await pywebview.api.update_fastflag_value(inp.dataset.flag, inp.checked);
      if (res.ok) { STATE.config.fastflags = res.fastflags; syncUI(); toast(`${inp.dataset.flag} = ${inp.checked}`); }
    };
  });
  box.querySelectorAll("input[data-flag-int]").forEach((inp) => {
    inp.onchange = async () => {
      const v = parseInt(inp.value, 10);
      const res = await pywebview.api.update_fastflag_value(inp.dataset.flagInt, v);
      if (res.ok) { STATE.config.fastflags = res.fastflags; syncUI(); toast(`${inp.dataset.flagInt} = ${v}`); }
    };
  });
}

function syncUI() {
  const cfg = STATE.config;

  // Sidebar status pills
  const rustText = document.getElementById("rustCoreText");
  const rustDot = document.getElementById("rustCoreDot");
  if (STATE.rust.native_rust) { rustText.textContent = "🦀 Rust Core v2.0"; rustDot.className = "dot"; }
  else { rustText.textContent = "🐍 Python Core"; rustDot.className = "dot warn"; }

  const ovRun = !!STATE.overlay_running;
  document.getElementById("overlayCoreText").textContent = ovRun ? "📊 Оверлеи: Активны" : "📊 Оверлеи: Выкл";
  document.getElementById("overlayCoreDot").className = ovRun ? "dot" : "dot warn";
  document.getElementById("ovStatusBadge").textContent = ovRun ? "Работает (<10 МБ)" : "Остановлен";
  document.getElementById("qOverlayDaemon").checked = ovRun;
  document.getElementById("swOverlayDaemon").checked = ovRun;

  // Top & dashboard
  document.getElementById("stealthTopBadge").style.display = cfg.launch.stealth_mode ? "inline-flex" : "none";
  document.getElementById("stPlayerFound").textContent = STATE.roblox.player_found ? "✅ Найден" : "❌ Не найден";
  document.getElementById("stPlayerVer").textContent = STATE.roblox.player_version || "—";
  document.getElementById("stProtocol").textContent = STATE.protocol_registered ? "✅ Активен" : "Выкл";
  document.getElementById("stFpsCap").textContent = `${cfg.basic_settings.fps_cap} FPS`;
  document.getElementById("stPreset").textContent = cfg.fastflags.preset;
  document.getElementById("stFxPack").textContent = `${cfg.shaders.enabled ? cfg.shaders.preset : "off"} • ${cfg.mods.active_pack || "none"}`;

  // Splash
  document.getElementById("swSplashEnabled").checked = cfg.splash.enabled !== false;
  document.getElementById("inSplashTagline").value = cfg.splash.tagline || "";
  document.querySelectorAll("[data-splash-style]").forEach((c) => c.classList.toggle("active", c.dataset.splashStyle === cfg.splash.style));

  // Overlays controls
  const ov = cfg.overlays;
  document.getElementById("swGhostMode").checked = ov.ghost_mode !== false;
  document.getElementById("swOnlyRoblox").checked = !!ov.only_over_roblox;
  document.getElementById("swHud").checked = !!ov.hud.enabled;
  document.querySelectorAll("#hudPresetChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.hp === ov.hud.preset));
  document.getElementById("cbHudFps").checked = ov.hud.show_fps !== false;
  document.getElementById("cbHud1Low").checked = ov.hud.show_1low !== false;
  document.getElementById("cbHudPing").checked = ov.hud.show_ping !== false;
  document.getElementById("cbHudTimer").checked = ov.hud.show_timer !== false;
  document.getElementById("cbHudClock").checked = ov.hud.show_clock !== false;
  document.getElementById("cbHudShader").checked = ov.hud.show_shader !== false;
  document.getElementById("inHudOpacity").value = Math.round((ov.hud.opacity ?? 0.88) * 100);
  document.getElementById("inHudAccent").value = ov.hud.accent || "#38bdf8";

  document.getElementById("swKeystrokes").checked = !!ov.keystrokes.enabled;
  document.getElementById("swKsCps").checked = ov.keystrokes.show_cps !== false;
  document.getElementById("inKsOpacity").value = Math.round((ov.keystrokes.opacity ?? 0.88) * 100);
  document.getElementById("inKsAccent").value = ov.keystrokes.accent || "#a855f7";

  document.getElementById("swMusic").checked = !!ov.music.enabled;
  document.getElementById("swMusCover").checked = ov.music.show_cover !== false;
  document.getElementById("swMusLyrics").checked = ov.music.show_lyrics !== false;
  document.getElementById("swMusAdaptive").checked = ov.music.adaptive_color !== false;
  document.getElementById("swMusGhost").checked = ov.music.ghost_mode !== false;
  document.getElementById("inMusOpacity").value = Math.round((ov.music.opacity ?? 0.90) * 100);

  const ch = ov.crosshair;
  document.getElementById("swCrosshair").checked = !!ch.enabled;
  document.querySelectorAll("#chStyleChips .chip").forEach((c) => c.classList.toggle("active", c.dataset.chs === ch.style));
  document.getElementById("inChSize").value = ch.size ?? 10;
  document.getElementById("inChThick").value = ch.thickness ?? 2;
  document.getElementById("inChGap").value = ch.gap ?? 4;
  document.getElementById("inChColor").value = ch.color || "#38bdf8";
  document.getElementById("cbChOutline").checked = ch.outline !== false;
  drawCrosshairPreview();

  // Hotkeys
  document.querySelectorAll("select[data-hk]").forEach((s) => {
    s.value = cfg.hotkeys?.[s.dataset.hk] || "";
  });

  // Shaders
  const sh = cfg.shaders;
  document.getElementById("swShaders").checked = !!sh.enabled;
  document.getElementById("qShaders").checked = !!sh.enabled;
  document.querySelectorAll("#shaderPresetChips .chip").forEach((c) => {
    const active = sh.enabled ? (c.dataset.shPreset === sh.preset) : (c.dataset.shPreset === "off");
    c.classList.toggle("active", active);
  });
  document.getElementById("inShGamma").value = Math.round((sh.gamma ?? 1.0) * 100);
  document.getElementById("vShGamma").textContent = (sh.gamma ?? 1.0).toFixed(2);
  document.getElementById("inShContrast").value = Math.round((sh.contrast ?? 1.0) * 100);
  document.getElementById("vShContrast").textContent = (sh.contrast ?? 1.0).toFixed(2);
  document.getElementById("inShBright").value = Math.round((sh.brightness ?? 0.0) * 100);
  document.getElementById("vShBright").textContent = (sh.brightness ?? 0.0).toFixed(2);
  document.getElementById("inShR").value = Math.round((sh.r_mul ?? 1.0) * 100);
  document.getElementById("vShR").textContent = (sh.r_mul ?? 1.0).toFixed(2);
  document.getElementById("inShG").value = Math.round((sh.g_mul ?? 1.0) * 100);
  document.getElementById("vShG").textContent = (sh.g_mul ?? 1.0).toFixed(2);
  document.getElementById("inShB").value = Math.round((sh.b_mul ?? 1.0) * 100);
  document.getElementById("vShB").textContent = (sh.b_mul ?? 1.0).toFixed(2);
  document.getElementById("inShTint").value = sh.tint_hex || "#ff8844";
  document.getElementById("inShTintAlpha").value = Math.round((sh.tint_alpha ?? 0.0) * 100);
  document.getElementById("swShScanlines").checked = !!sh.scanlines;

  // Mods active highlights
  const mods = cfg.mods;
  document.querySelectorAll("[data-mod-pack]").forEach((c) => c.classList.toggle("active", c.dataset.modPack === mods.active_pack));
  document.querySelectorAll("[data-cursor-id]").forEach((c) => c.classList.toggle("active", c.dataset.cursorId === mods.cursor));
  document.querySelectorAll("[data-sky-id]").forEach((c) => c.classList.toggle("active", c.dataset.skyId === mods.skybox));
  document.querySelectorAll("[data-snd-id]").forEach((c) => c.classList.toggle("active", c.dataset.sndId === mods.death_sound));
  document.querySelectorAll("[data-fnt-id]").forEach((c) => c.classList.toggle("active", c.dataset.fntId === mods.font));
  document.getElementById("swSmoothPlastic").checked = !!mods.smooth_plastic;
  document.getElementById("inWindowTitle").value = cfg.launch.custom_window_title || "";

  // Avatar / Launch / Basic / Flags / Themes
  document.getElementById("qHeadless").checked = !!cfg.avatar_mods.headless_enabled;
  document.getElementById("swHeadless").checked = !!cfg.avatar_mods.headless_enabled;
  document.getElementById("qKorblox").checked = !!cfg.avatar_mods.korblox_enabled;
  document.getElementById("swKorblox").checked = !!cfg.avatar_mods.korblox_enabled;
  document.getElementById("qStealth").checked = !!cfg.launch.stealth_mode;
  document.getElementById("swStealth").checked = !!cfg.launch.stealth_mode;
  document.getElementById("qMulti").checked = !!cfg.launch.multi_instance;
  document.getElementById("swMulti").checked = !!cfg.launch.multi_instance;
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

  renderMeshes(STATE.avatar_status?.meshes);
  applyTheme();
  applyI18n();
}

async function patchOverlay(patch) {
  const res = await pywebview.api.update_overlays(patch);
  if (res.ok) {
    STATE.config.overlays = res.overlays;
    STATE.overlay_running = res.overlay_running;
    syncUI();
  }
}

function bindEvents() {
  // Sidebar navigation
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
      document.getElementById(`view-${btn.dataset.view}`).classList.add("active");
      const titleEl = document.getElementById("viewTitle");
      const span = btn.querySelector("[data-i18n]");
      titleEl.setAttribute("data-i18n", span.getAttribute("data-i18n"));
      titleEl.textContent = span.textContent;
    };
  });

  // Launch & Splash Preview
  document.getElementById("btnLaunchRoblox").onclick = async () => {
    const res = await pywebview.api.launch_roblox();
    if (res.ok) toast("Запускаем через SupSpeedyStrap Splash! 🔥");
    else toast(res.error || "Ошибка запуска", "err");
  };
  const doPreviewSplash = async () => {
    await pywebview.api.preview_splash();
    toast("Открыт предпросмотр загрузчика 🎬");
  };
  document.getElementById("btnQuickPreviewSplash").onclick = doPreviewSplash;
  document.getElementById("btnPreviewSplash").onclick = doPreviewSplash;

  document.getElementById("swSplashEnabled").onchange = async (e) => {
    STATE.config.splash.enabled = e.target.checked;
    await pywebview.api.update_splash({ enabled: e.target.checked });
    toast(e.target.checked ? "Наш загрузчик включён 🎬" : "Загрузчик выключен");
  };
  document.getElementById("btnSaveSplashTagline").onclick = async () => {
    const v = document.getElementById("inSplashTagline").value;
    STATE.config.splash.tagline = v;
    await pywebview.api.update_splash({ tagline: v });
    toast("Подпись загрузчика сохранена ✅");
  };
  document.getElementById("btnPickSplashMedia").onclick = async () => {
    const res = await pywebview.api.pick_splash_media();
    if (res.ok) { STATE.config.splash = res.splash; syncUI(); toast(`Баннер установлен: ${res.filename} 🖼️`); }
  };

  // Overlay daemon toggle
  const onDaemonToggle = async (checked) => {
    const res = await pywebview.api.set_overlay_daemon(checked);
    STATE.overlay_running = res.running;
    syncUI();
    toast(checked ? "Движок оверлеев запущен! 📊" : "Оверлеи остановлены");
  };
  document.getElementById("qOverlayDaemon").onchange = (e) => onDaemonToggle(e.target.checked);
  document.getElementById("swOverlayDaemon").onchange = (e) => onDaemonToggle(e.target.checked);

  document.getElementById("swGhostMode").onchange = (e) => {
    patchOverlay({ ghost_mode: e.target.checked });
    toast(e.target.checked ? "Режим призрака ВКЛ (клики сквозь оверлеи)" : "Режим перетаскивания! Двигай виджеты мышкой");
  };
  document.getElementById("swOnlyRoblox").onchange = (e) => patchOverlay({ only_over_roblox: e.target.checked });

  // HUD controls
  document.getElementById("swHud").onchange = (e) => patchOverlay({ hud: { enabled: e.target.checked } });
  document.querySelectorAll("#hudPresetChips .chip").forEach((c) => {
    c.onclick = () => patchOverlay({ hud: { preset: c.dataset.hp } });
  });
  document.getElementById("cbHudFps").onchange = (e) => patchOverlay({ hud: { show_fps: e.target.checked } });
  document.getElementById("cbHud1Low").onchange = (e) => patchOverlay({ hud: { show_1low: e.target.checked } });
  document.getElementById("cbHudPing").onchange = (e) => patchOverlay({ hud: { show_ping: e.target.checked } });
  document.getElementById("cbHudTimer").onchange = (e) => patchOverlay({ hud: { show_timer: e.target.checked } });
  document.getElementById("cbHudClock").onchange = (e) => patchOverlay({ hud: { show_clock: e.target.checked } });
  document.getElementById("cbHudShader").onchange = (e) => patchOverlay({ hud: { show_shader: e.target.checked } });
  document.getElementById("inHudOpacity").onchange = (e) => patchOverlay({ hud: { opacity: Number(e.target.value) / 100 } });
  document.getElementById("inHudAccent").onchange = (e) => patchOverlay({ hud: { accent: e.target.value } });

  // Keystrokes
  document.getElementById("swKeystrokes").onchange = (e) => patchOverlay({ keystrokes: { enabled: e.target.checked } });
  document.getElementById("swKsCps").onchange = (e) => patchOverlay({ keystrokes: { show_cps: e.target.checked } });
  document.getElementById("inKsOpacity").onchange = (e) => patchOverlay({ keystrokes: { opacity: Number(e.target.value) / 100 } });
  document.getElementById("inKsAccent").onchange = (e) => patchOverlay({ keystrokes: { accent: e.target.value } });

  // Music Mini-Player
  document.getElementById("swMusic").onchange = (e) => patchOverlay({ music: { enabled: e.target.checked } });
  document.getElementById("swMusCover").onchange = (e) => patchOverlay({ music: { show_cover: e.target.checked } });
  document.getElementById("swMusLyrics").onchange = (e) => patchOverlay({ music: { show_lyrics: e.target.checked } });
  document.getElementById("swMusAdaptive").onchange = (e) => patchOverlay({ music: { adaptive_color: e.target.checked } });
  document.getElementById("swMusGhost").onchange = (e) => patchOverlay({ music: { ghost_mode: e.target.checked } });
  document.getElementById("inMusOpacity").onchange = (e) => patchOverlay({ music: { opacity: Number(e.target.value) / 100 } });

  // Crosshair
  document.getElementById("swCrosshair").onchange = (e) => patchOverlay({ crosshair: { enabled: e.target.checked } });
  document.querySelectorAll("#chStyleChips .chip").forEach((c) => {
    c.onclick = () => patchOverlay({ crosshair: { style: c.dataset.chs } });
  });
  ["inChSize", "inChThick", "inChGap", "inChColor", "cbChOutline"].forEach((id) => {
    document.getElementById(id).onchange = () => patchOverlay({
      crosshair: {
        size: parseInt(document.getElementById("inChSize").value, 10) || 10,
        thickness: parseInt(document.getElementById("inChThick").value, 10) || 2,
        gap: parseInt(document.getElementById("inChGap").value, 10) || 4,
        color: document.getElementById("inChColor").value,
        outline: document.getElementById("cbChOutline").checked,
      }
    });
  });

  // Shaders
  const onShaderToggle = async (checked) => {
    const preset = checked && STATE.config.shaders.preset === "off" ? "rtx_glow" : STATE.config.shaders.preset;
    const res = await pywebview.api.update_shaders({ enabled: checked, preset });
    if (res.ok) { STATE.config.shaders = res.shaders; STATE.overlay_running = res.overlay_running; syncUI(); toast(checked ? `Шейдер ВКЛ (${preset}) 🌈` : "Шейдер выключен"); }
  };
  document.getElementById("swShaders").onchange = (e) => onShaderToggle(e.target.checked);
  document.getElementById("qShaders").onchange = (e) => onShaderToggle(e.target.checked);
  document.getElementById("btnResetShaders").onclick = async () => {
    const res = await pywebview.api.reset_shaders();
    if (res.ok) { STATE.config.shaders = res.shaders; syncUI(); toast("Цвета экрана сброшены к дефолту ✅"); }
  };

  const applyCustomShaderSliders = async () => {
    const payload = {
      enabled: true,
      preset: "custom",
      gamma: Number(document.getElementById("inShGamma").value) / 100,
      contrast: Number(document.getElementById("inShContrast").value) / 100,
      brightness: Number(document.getElementById("inShBright").value) / 100,
      r_mul: Number(document.getElementById("inShR").value) / 100,
      g_mul: Number(document.getElementById("inShG").value) / 100,
      b_mul: Number(document.getElementById("inShB").value) / 100,
      tint_hex: document.getElementById("inShTint").value,
      tint_alpha: Number(document.getElementById("inShTintAlpha").value) / 100,
      scanlines: document.getElementById("swShScanlines").checked,
    };
    const res = await pywebview.api.update_shaders(payload);
    if (res.ok) { STATE.config.shaders = res.shaders; STATE.overlay_running = res.overlay_running; syncUI(); }
  };
  ["inShGamma","inShContrast","inShBright","inShR","inShG","inShB","inShTint","inShTintAlpha","swShScanlines"].forEach((id) => {
    document.getElementById(id).onchange = applyCustomShaderSliders;
  });

  // Mods custom uploads & smooth plastic & window title
  document.getElementById("btnCustomCursor").onclick = async () => {
    const res = await pywebview.api.pick_custom_mod_file("cursor");
    if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Курсор загружен: ${res.filename}`); }
  };
  document.getElementById("btnCustomSound").onclick = async () => {
    const res = await pywebview.api.pick_custom_mod_file("death_sound");
    if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Звук загружен: ${res.filename}`); }
  };
  document.getElementById("btnCustomFont").onclick = async () => {
    const res = await pywebview.api.pick_custom_mod_file("font");
    if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(`Шрифт загружен: ${res.filename}`); }
  };
  document.getElementById("swSmoothPlastic").onchange = async (e) => {
    const res = await pywebview.api.apply_mod_item("smooth_plastic", e.target.checked);
    if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast(e.target.checked ? "Текстуры урезаны (Smooth Plastic) ⚡" : "Оригинальные текстуры возвращены"); }
  };
  document.getElementById("btnRestoreMods").onclick = async () => {
    const res = await pywebview.api.restore_all_mods();
    if (res.ok) { STATE.config.mods = res.mods; syncUI(); toast("Все моды откачены к оригиналу Roblox ✅"); }
  };
  document.getElementById("btnSaveWindowTitle").onclick = async () => {
    const v = document.getElementById("inWindowTitle").value;
    STATE.config.launch.custom_window_title = v;
    await pywebview.api.update_launch({ custom_window_title: v });
    toast("Заголовок окна Roblox обновлён ✅");
  };

  // Stage 1 bindings (Avatar / Stealth / Multi / Basic / Flags / Themes / Bundles)
  const onHeadless = async (checked) => {
    STATE.config.avatar_mods.headless_enabled = checked;
    const res = await pywebview.api.toggle_headless(checked);
    if (res.status) STATE.avatar_status = res.status;
    syncUI();
    toast(res.ok ? (checked ? "Headless включён! 👻" : "Headless отключён") : (res.error || "Ошибка"), res.ok ? "ok" : "err");
  };
  document.getElementById("qHeadless").onchange = (e) => onHeadless(e.target.checked);
  document.getElementById("swHeadless").onchange = (e) => onHeadless(e.target.checked);

  const onKorblox = async (checked) => {
    STATE.config.avatar_mods.korblox_enabled = checked;
    const res = await pywebview.api.toggle_korblox(checked);
    if (res.status) STATE.avatar_status = res.status;
    syncUI();
    toast(res.ok ? (checked ? "Korblox применён! 🦵" : "Korblox откачен") : (res.error || "Ошибка"), res.ok ? "ok" : "err");
  };
  document.getElementById("qKorblox").onchange = (e) => onKorblox(e.target.checked);
  document.getElementById("swKorblox").onchange = (e) => onKorblox(e.target.checked);

  document.getElementById("swAutoReapply").onchange = async (e) => {
    STATE.config.avatar_mods.auto_reapply_on_update = e.target.checked;
    await pywebview.api.update_avatar_settings({ auto_reapply_on_update: e.target.checked });
  };
  document.getElementById("btnRestoreAvatar").onclick = async () => {
    const res = await pywebview.api.restore_avatar_defaults();
    STATE.config.avatar_mods.headless_enabled = false;
    STATE.config.avatar_mods.korblox_enabled = false;
    if (res.status) STATE.avatar_status = res.status;
    syncUI();
    toast("Оригинальные файлы аватара восстановлены ✅");
  };
  document.getElementById("btnImportMesh").onclick = async () => {
    const res = await pywebview.api.import_custom_mesh();
    if (res.ok) { STATE.avatar_status.meshes = res.meshes; syncUI(); toast(`Загружен: ${res.name}`); }
  };

  const onStealth = async (checked) => {
    STATE.config.launch.stealth_mode = checked;
    await pywebview.api.update_launch({ stealth_mode: checked });
    syncUI();
    toast(checked ? "Режим Невидимка ВКЛ 🛡️" : "Режим Невидимка ВЫКЛ");
  };
  document.getElementById("qStealth").onchange = (e) => onStealth(e.target.checked);
  document.getElementById("swStealth").onchange = (e) => onStealth(e.target.checked);

  const onMulti = async (checked) => {
    STATE.config.launch.multi_instance = checked;
    const res = await pywebview.api.update_launch({ multi_instance: checked });
    if (res.rust) STATE.rust = res.rust;
    syncUI();
    toast(checked ? "Multi-Instance активирован (2+ окна)" : "Multi-Instance выключен");
  };
  document.getElementById("qMulti").onchange = (e) => onMulti(e.target.checked);
  document.getElementById("swMulti").onchange = (e) => onMulti(e.target.checked);

  document.getElementById("swProtocol").onchange = async (e) => {
    const res = await pywebview.api.toggle_protocol(e.target.checked);
    if (res.ok) { STATE.protocol_registered = res.registered; syncUI(); toast(res.registered ? "Перехват roblox-player: ВКЛ" : "Перехват выключен"); }
  };
  document.getElementById("swStudio").onchange = async (e) => {
    STATE.config.launch.studio_mode = e.target.checked;
    await pywebview.api.update_launch({ studio_mode: e.target.checked });
  };

  document.querySelectorAll("#fpsChips .chip").forEach((c) => {
    c.onclick = () => {
      document.getElementById("inFpsCap").value = c.dataset.fps;
      document.querySelectorAll("#fpsChips .chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active");
    };
  });
  document.getElementById("inGraphics").oninput = (e) => {
    const v = Number(e.target.value);
    document.getElementById("lblGraphics").textContent = v === 0 ? "Авто (0)" : `${v} / 21`;
  };
  document.getElementById("btnSaveBasic").onclick = async () => {
    const payload = {
      fps_cap: parseInt(document.getElementById("inFpsCap").value, 10) || 240,
      graphics_quality: parseInt(document.getElementById("inGraphics").value, 10) || 0,
      mouse_sensitivity: parseFloat(document.getElementById("inSens").value) || 0.5,
      fullscreen: document.getElementById("inFullscreen").checked,
      reduced_motion: document.getElementById("inReducedMotion").checked,
    };
    STATE.config.basic_settings = payload;
    const res = await pywebview.api.save_basic_settings(payload);
    syncUI();
    toast(res.applied_to_disk ? "GlobalBasicSettings_13.xml обновлён! ⚡" : "Настройки сохранены");
  };

  document.getElementById("btnCleanCache").onclick = async () => {
    const res = await pywebview.api.clean_cache();
    if (res.ok) toast(`Кэш очищен! Освобождено ${res.freed_mb} МБ 🧹`);
  };
  document.getElementById("btnRepairRoblox").onclick = async () => {
    const res = await pywebview.api.repair_roblox();
    toast(res.ok ? res.message : (res.error || "Ошибка"), res.ok ? "ok" : "err");
  };
  document.getElementById("btnTrimRam").onclick = async () => {
    const res = await pywebview.api.trim_ram();
    toast(res.ok ? `Rust Eco-Mode: сжато окон Roblox — ${res.trimmed}` : "Нет активных окон Roblox", res.ok ? "ok" : "err");
  };

  document.querySelectorAll("#presetChips .chip").forEach((c) => {
    c.onclick = async () => {
      const res = await pywebview.api.set_fastflags_preset(c.dataset.preset);
      if (res.ok) { STATE.config.fastflags = res.fastflags; syncUI(); renderFastFlagsCatalog(document.getElementById("flagSearch").value); toast(`Пресет: ${c.dataset.preset}`); }
    };
  });
  document.getElementById("flagSearch").oninput = (e) => renderFastFlagsCatalog(e.target.value);

  const runDoctor = async (apply) => {
    const raw = document.getElementById("doctorInput").value;
    const rep = await pywebview.api.run_config_doctor(raw, apply);
    const box = document.getElementById("doctorReport");
    box.classList.add("visible");
    if (!rep.ok) { box.innerHTML = `<strong style="color:#fb7185;">❌ ${rep.error}</strong>`; return; }
    document.getElementById("doctorInput").value = JSON.stringify(rep.valid_flags, null, 2);
    box.innerHTML = `<strong style="color:#4ade80;">✅ Безопасных флагов: ${Object.keys(rep.valid_flags).length}</strong><br/>• Вырезано опасных: <b>${rep.removed_dangerous.length}</b> • Вне Allowlist: <b>${rep.removed_non_allowlist.length}</b>`;
    if (apply) { STATE.config.fastflags.preset = "custom"; STATE.config.fastflags.custom_json = rep.valid_flags; syncUI(); toast("Очищенный конфиг применён! 🩺"); }
  };
  document.getElementById("btnDoctorScan").onclick = () => runDoctor(false);
  document.getElementById("btnDoctorApply").onclick = () => runDoctor(true);

  document.getElementById("btnExportBundle").onclick = async () => { const r = await pywebview.api.export_bundle(); if (r.ok) toast("Экспортировано в .ssstrap 📦"); };
  document.getElementById("btnImportBundle").onclick = async () => {
    const r = await pywebview.api.import_bundle();
    if (r.ok) { STATE.config = r.config; syncUI(); renderFastFlagsCatalog(); toast("Сборка .ssstrap загружена! 🔥"); }
  };

  document.getElementById("inBlur").oninput = async (e) => { STATE.config.ui.glass_blur = Number(e.target.value); applyTheme(); await pywebview.api.update_ui({ glass_blur: STATE.config.ui.glass_blur }); };
  document.getElementById("inRadius").oninput = async (e) => { STATE.config.ui.corner_radius = Number(e.target.value); applyTheme(); await pywebview.api.update_ui({ corner_radius: STATE.config.ui.corner_radius }); };
  document.getElementById("inAccent").oninput = async (e) => { STATE.config.ui.accent_override = e.target.value; applyTheme(); await pywebview.api.update_ui({ accent_override: e.target.value }); };
  document.getElementById("btnResetAccent").onclick = async () => { STATE.config.ui.accent_override = ""; applyTheme(); await pywebview.api.update_ui({ accent_override: "" }); };
  document.getElementById("swAnim").onchange = async (e) => { STATE.config.ui.animations = e.target.checked; applyTheme(); await pywebview.api.update_ui({ animations: e.target.checked }); };
  document.getElementById("btnPickBg").onclick = async () => {
    const r = await pywebview.api.pick_custom_background();
    if (r.ok) { STATE.config.ui.custom_bg = r.custom_bg; applyTheme(); toast(`Фон: ${r.filename}`); }
  };
  document.getElementById("btnClearBg").onclick = async () => { await pywebview.api.clear_custom_background(); STATE.config.ui.custom_bg = ""; applyTheme(); toast("Фон сброшен"); };
  document.getElementById("selLanguage").onchange = async (e) => {
    STATE.config.ui.language = e.target.value;
    await pywebview.api.update_ui({ language: e.target.value });
    applyI18n();
    renderFastFlagsCatalog(document.getElementById("flagSearch").value);
    toast("Язык обновлён 🌍");
  };
}

window.addEventListener("pywebviewready", async () => {
  STATE = await pywebview.api.get_initial_state();
  renderStaticGrids();
  bindEvents();
  syncUI();
  renderFastFlagsCatalog();
});
