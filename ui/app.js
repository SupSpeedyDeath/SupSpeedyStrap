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
  if (pref === "auto") return STATE?.system_language || "ru";
  return pref;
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
  if (theme === "auto") {
    theme = STATE.system_theme === "light" ? "light" : "cyber";
  }
  document.body.setAttribute("data-theme", theme);
  document.documentElement.style.setProperty("--blur", `${ui.glass_blur ?? 18}px`);
  document.documentElement.style.setProperty("--radius", `${ui.corner_radius ?? 16}px`);

  if (ui.accent_override) {
    document.documentElement.style.setProperty("--accent", ui.accent_override);
  } else {
    document.documentElement.style.removeProperty("--accent");
  }

  document.body.classList.toggle("no-anim", ui.animations === false);

  const bgLayer = document.getElementById("customBgLayer");
  bgLayer.style.backgroundImage = ui.custom_bg ? `url("${ui.custom_bg}")` : "none";

  // Update active card in theme grid
  document.querySelectorAll(".theme-card").forEach((c) => {
    c.classList.toggle("active", c.dataset.themeId === (ui.theme || "auto"));
  });
}

function renderThemesGrid() {
  const grid = document.getElementById("themeGrid");
  grid.innerHTML = "";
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
    grid.appendChild(card);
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

    let controlHtml = "";
    if (item.type === "bool") {
      const checked = curVal === true ? "checked" : "";
      controlHtml = `<label class="switch"><input type="checkbox" data-flag="${item.flag}" ${checked} /><span class="slider"></span></label>`;
    } else {
      const val = curVal !== undefined ? curVal : item.default;
      controlHtml = `<input type="number" data-flag-int="${item.flag}" min="${item.min}" max="${item.max}" value="${val}" style="width:92px;" />`;
    }

    row.innerHTML = `
      <div>
        <strong>${title}</strong> <span class="pill-tag">${item.flag}</span>
        <div class="card-desc">${desc}</div>
      </div>
      ${controlHtml}
    `;
    box.appendChild(row);
  });

  box.querySelectorAll("input[data-flag]").forEach((inp) => {
    inp.onchange = async () => {
      const res = await pywebview.api.update_fastflag_value(inp.dataset.flag, inp.checked);
      if (res.ok) {
        STATE.config.fastflags = res.fastflags;
        syncUI();
        toast(`${inp.dataset.flag} = ${inp.checked}`);
      }
    };
  });

  box.querySelectorAll("input[data-flag-int]").forEach((inp) => {
    inp.onchange = async () => {
      const v = parseInt(inp.value, 10);
      const res = await pywebview.api.update_fastflag_value(inp.dataset.flagInt, v);
      if (res.ok) {
        STATE.config.fastflags = res.fastflags;
        syncUI();
        toast(`${inp.dataset.flagInt} = ${v}`);
      }
    };
  });
}

function syncUI() {
  const cfg = STATE.config;

  // Rust core pill
  const rustText = document.getElementById("rustCoreText");
  const rustDot = document.getElementById("rustCoreDot");
  if (STATE.rust.native_rust) {
    rustText.textContent = "🦀 Rust Core: Active";
    rustDot.className = "dot";
  } else {
    rustText.textContent = "🐍 Python Core (Dev)";
    rustDot.className = "dot warn";
  }

  // Top stealth badge
  document.getElementById("stealthTopBadge").style.display = cfg.launch.stealth_mode ? "inline-flex" : "none";

  // Dashboard status
  document.getElementById("stPlayerFound").textContent = STATE.roblox.player_found ? "✅ Найден" : "❌ Не найден";
  document.getElementById("stPlayerVer").textContent = STATE.roblox.player_version || "—";
  document.getElementById("stProtocol").textContent = STATE.protocol_registered ? "✅ Активен" : "Выкл";
  document.getElementById("stFpsCap").textContent = `${cfg.basic_settings.fps_cap} FPS`;
  document.getElementById("stPreset").textContent = cfg.fastflags.preset;

  // Sync mirrored checkboxes
  const h = !!cfg.avatar_mods.headless_enabled;
  const k = !!cfg.avatar_mods.korblox_enabled;
  const s = !!cfg.launch.stealth_mode;
  const m = !!cfg.launch.multi_instance;

  document.getElementById("qHeadless").checked = h;
  document.getElementById("swHeadless").checked = h;
  document.getElementById("qKorblox").checked = k;
  document.getElementById("swKorblox").checked = k;
  document.getElementById("qStealth").checked = s;
  document.getElementById("swStealth").checked = s;
  document.getElementById("qMulti").checked = m;
  document.getElementById("swMulti").checked = m;
  document.getElementById("swAutoReapply").checked = cfg.avatar_mods.auto_reapply_on_update !== false;
  document.getElementById("swProtocol").checked = !!STATE.protocol_registered;
  document.getElementById("swSplash").checked = cfg.launch.show_splash !== false;
  document.getElementById("swStudio").checked = !!cfg.launch.studio_mode;

  // Basic settings
  document.getElementById("inFpsCap").value = cfg.basic_settings.fps_cap;
  document.querySelectorAll("#fpsChips .chip").forEach((c) => {
    c.classList.toggle("active", Number(c.dataset.fps) === Number(cfg.basic_settings.fps_cap));
  });
  document.getElementById("inGraphics").value = cfg.basic_settings.graphics_quality;
  document.getElementById("lblGraphics").textContent =
    Number(cfg.basic_settings.graphics_quality) === 0 ? "Авто (0)" : `${cfg.basic_settings.graphics_quality} / 21`;
  document.getElementById("inSens").value = cfg.basic_settings.mouse_sensitivity;
  document.getElementById("inFullscreen").checked = !!cfg.basic_settings.fullscreen;
  document.getElementById("inReducedMotion").checked = !!cfg.basic_settings.reduced_motion;

  // Preset chips
  document.querySelectorAll("#presetChips .chip").forEach((c) => {
    c.classList.toggle("active", c.dataset.preset === cfg.fastflags.preset);
  });

  // UI sliders & language
  document.getElementById("inBlur").value = cfg.ui.glass_blur ?? 18;
  document.getElementById("inRadius").value = cfg.ui.corner_radius ?? 16;
  document.getElementById("swAnim").checked = cfg.ui.animations !== false;
  document.getElementById("selLanguage").value = cfg.ui.language || "auto";

  renderMeshes(STATE.avatar_status?.meshes);
  applyTheme();
  applyI18n();
}

function bindEvents() {
  // Navigation
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.view;
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
      document.getElementById(`view-${target}`).classList.add("active");
      const titleEl = document.getElementById("viewTitle");
      const span = btn.querySelector("[data-i18n]");
      titleEl.setAttribute("data-i18n", span.getAttribute("data-i18n"));
      titleEl.textContent = span.textContent;
    };
  });

  // Launch Roblox
  document.getElementById("btnLaunchRoblox").onclick = async () => {
    toast("Запускаем Roblox...");
    const res = await pywebview.api.launch_roblox();
    if (res.ok) toast("Roblox запущен! Приятной катки 🔥", "ok");
    else toast(res.error || "Ошибка запуска", "err");
  };

  // Headless toggle (both quick and avatar tab)
  const onHeadless = async (checked) => {
    STATE.config.avatar_mods.headless_enabled = checked;
    const res = await pywebview.api.toggle_headless(checked);
    if (res.status) STATE.avatar_status = res.status;
    syncUI();
    if (res.ok) toast(checked ? "Headless включён! 👻" : "Headless отключён (оригинал возвращён)");
    else toast(res.error || "Ошибка", "err");
  };
  document.getElementById("qHeadless").onchange = (e) => onHeadless(e.target.checked);
  document.getElementById("swHeadless").onchange = (e) => onHeadless(e.target.checked);

  // Korblox toggle
  const onKorblox = async (checked) => {
    STATE.config.avatar_mods.korblox_enabled = checked;
    const res = await pywebview.api.toggle_korblox(checked);
    if (res.status) STATE.avatar_status = res.status;
    syncUI();
    if (res.ok) toast(checked ? "Korblox применён! 🦵" : "Korblox откачен к оригиналу");
    else toast(res.error || "Ошибка", "err");
  };
  document.getElementById("qKorblox").onchange = (e) => onKorblox(e.target.checked);
  document.getElementById("swKorblox").onchange = (e) => onKorblox(e.target.checked);

  document.getElementById("swAutoReapply").onchange = async (e) => {
    STATE.config.avatar_mods.auto_reapply_on_update = e.target.checked;
    await pywebview.api.update_avatar_settings({ auto_reapply_on_update: e.target.checked });
    toast("Защита от слёта обновлена");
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
    if (res.ok) {
      STATE.avatar_status.meshes = res.meshes;
      syncUI();
      toast(`Загружен файл: ${res.name}`);
    } else if (!res.cancelled) {
      toast(res.error || "Ошибка импорта", "err");
    }
  };

  // Stealth & Multi-Instance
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
    toast(checked ? "Multi-Instance активирован (можно 2+ окна)" : "Multi-Instance выключен");
  };
  document.getElementById("qMulti").onchange = (e) => onMulti(e.target.checked);
  document.getElementById("swMulti").onchange = (e) => onMulti(e.target.checked);

  document.getElementById("swProtocol").onchange = async (e) => {
    const res = await pywebview.api.toggle_protocol(e.target.checked);
    if (res.ok) {
      STATE.protocol_registered = res.registered;
      syncUI();
      toast(res.registered ? "Перехват roblox-player: включён!" : "Восстановлен стандартный запуск");
    } else {
      toast(res.error || "Ошибка реестра", "err");
    }
  };

  document.getElementById("swSplash").onchange = async (e) => {
    STATE.config.launch.show_splash = e.target.checked;
    await pywebview.api.update_launch({ show_splash: e.target.checked });
  };

  document.getElementById("swStudio").onchange = async (e) => {
    STATE.config.launch.studio_mode = e.target.checked;
    await pywebview.api.update_launch({ studio_mode: e.target.checked });
    toast(e.target.checked ? "Режим Studio: все флаги разрешены в Докторе" : "Режим Player: строгий Allowlist");
  };

  // Basic Settings (FPS / Graphics / Sens)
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
    if (res.applied_to_disk) toast("GlobalBasicSettings_13.xml обновлён! ⚡");
    else toast("Настройки сохранены (применятся после запуска Roblox)");
  };

  // Cache & Repair & Eco RAM
  document.getElementById("btnCleanCache").onclick = async () => {
    const res = await pywebview.api.clean_cache();
    if (res.ok) toast(`Кэш очищен! Освобождено ${res.freed_mb} МБ 🧹`);
    else toast("Ошибка очистки", "err");
  };

  document.getElementById("btnRepairRoblox").onclick = async () => {
    const res = await pywebview.api.repair_roblox();
    if (res.ok) toast(res.message);
    else toast(res.error || "Ошибка", "err");
  };

  document.getElementById("btnTrimRam").onclick = async () => {
    const res = await pywebview.api.trim_ram();
    if (res.ok) toast(`Rust Eco-Mode: сжато окон Roblox — ${res.trimmed}`);
    else toast(res.error || "Нет активных окон Roblox", "err");
  };

  // FastFlags presets & search & Doctor
  document.querySelectorAll("#presetChips .chip").forEach((c) => {
    c.onclick = async () => {
      const res = await pywebview.api.set_fastflags_preset(c.dataset.preset);
      if (res.ok) {
        STATE.config.fastflags = res.fastflags;
        syncUI();
        renderFastFlagsCatalog(document.getElementById("flagSearch").value);
        toast(`Пресет применён: ${c.dataset.preset}`);
      }
    };
  });

  document.getElementById("flagSearch").oninput = (e) => renderFastFlagsCatalog(e.target.value);

  const runDoctor = async (apply) => {
    const raw = document.getElementById("doctorInput").value;
    const rep = await pywebview.api.run_config_doctor(raw, apply);
    const box = document.getElementById("doctorReport");
    box.classList.add("visible");
    if (!rep.ok) {
      box.innerHTML = `<strong style="color:#fb7185;">❌ ${rep.error}</strong>`;
      return;
    }
    const validCount = Object.keys(rep.valid_flags || {}).length;
    document.getElementById("doctorInput").value = JSON.stringify(rep.valid_flags, null, 2);
    box.innerHTML = `
      <strong style="color:#4ade80;">✅ Проверка завершена! Безопасных флагов: ${validCount}</strong><br/>
      • Починен синтаксис JSON: <b>${rep.fixed_syntax ? "Да" : "Не требовалось"}</b><br/>
      • Вырезано опасных/палевных флагов: <b>${rep.removed_dangerous.length}</b> ${rep.removed_dangerous.length ? `(${rep.removed_dangerous.join(", ")})` : ""}<br/>
      • Вырезано вне Allowlist: <b>${rep.removed_non_allowlist.length}</b> ${rep.removed_non_allowlist.length ? `(${rep.removed_non_allowlist.slice(0, 6).join(", ")})` : ""}<br/>
      • Исправлено типов/конфликтов: <b>${rep.fixed_types.length}</b>
    `;
    if (apply) {
      STATE.config.fastflags.preset = "custom";
      STATE.config.fastflags.custom_json = rep.valid_flags;
      syncUI();
      toast("Очищенный конфиг применён! 🩺");
    }
  };
  document.getElementById("btnDoctorScan").onclick = () => runDoctor(false);
  document.getElementById("btnDoctorApply").onclick = () => runDoctor(true);

  // Export / Import .ssstrap
  document.getElementById("btnExportBundle").onclick = async () => {
    const res = await pywebview.api.export_bundle();
    if (res.ok) toast("Сборка сохранена в .ssstrap 📦");
  };
  document.getElementById("btnImportBundle").onclick = async () => {
    const res = await pywebview.api.import_bundle();
    if (res.ok) {
      STATE.config = res.config;
      syncUI();
      renderFastFlagsCatalog();
      toast("Сборка .ssstrap успешно загружена! 🔥");
    } else if (!res.cancelled) {
      toast(res.error || "Ошибка импорта", "err");
    }
  };

  // Theme customizer controls
  document.getElementById("inBlur").oninput = async (e) => {
    STATE.config.ui.glass_blur = Number(e.target.value);
    applyTheme();
    await pywebview.api.update_ui({ glass_blur: STATE.config.ui.glass_blur });
  };
  document.getElementById("inRadius").oninput = async (e) => {
    STATE.config.ui.corner_radius = Number(e.target.value);
    applyTheme();
    await pywebview.api.update_ui({ corner_radius: STATE.config.ui.corner_radius });
  };
  document.getElementById("inAccent").oninput = async (e) => {
    STATE.config.ui.accent_override = e.target.value;
    applyTheme();
    await pywebview.api.update_ui({ accent_override: e.target.value });
  };
  document.getElementById("btnResetAccent").onclick = async () => {
    STATE.config.ui.accent_override = "";
    applyTheme();
    await pywebview.api.update_ui({ accent_override: "" });
    toast("Акцент сброшен к теме");
  };
  document.getElementById("swAnim").onchange = async (e) => {
    STATE.config.ui.animations = e.target.checked;
    applyTheme();
    await pywebview.api.update_ui({ animations: e.target.checked });
  };
  document.getElementById("btnPickBg").onclick = async () => {
    const res = await pywebview.api.pick_custom_background();
    if (res.ok) {
      STATE.config.ui.custom_bg = res.custom_bg;
      applyTheme();
      toast(`Фон установлен: ${res.filename}`);
    }
  };
  document.getElementById("btnClearBg").onclick = async () => {
    await pywebview.api.clear_custom_background();
    STATE.config.ui.custom_bg = "";
    applyTheme();
    toast("Фон сброшен");
  };

  // Language switcher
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
  renderThemesGrid();
  bindEvents();
  syncUI();
  renderFastFlagsCatalog();
});
