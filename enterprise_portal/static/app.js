(() => {
  const state = {
    rerunEngineUrl: "http://127.0.0.1:9090",
    usecases: [],
    uploads: [],
    activeId: "warehouse",
    activePreset: "anomaly",
    engineerMode: false,
    tourActive: false,
    currentRecordingUrl: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 3200);
  }

  function setOverlay(visible, text = "Generating multimodal digital twin…") {
    const overlay = $("viewerOverlay");
    $("overlayText").textContent = text;
    overlay.classList.toggle("hidden", !visible);
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function buildViewerSrc(recordingPath) {
    const absUrl = `${window.location.origin}${recordingPath}`;
    const params = new URLSearchParams({
      url: absUrl,
      hide_welcome_screen: "true",
    });
    return `${state.rerunEngineUrl}/?${params.toString()}`;
  }

  function renderSidebar() {
    const list = $("usecaseList");
    list.innerHTML = "";
    for (const uc of state.usecases) {
      const btn = document.createElement("button");
      btn.className = `uc-card ${uc.id === state.activeId ? "active" : ""}`;
      btn.innerHTML = `
        <div class="uc-card-top">
          <span class="uc-code">${uc.code}</span>
          <span class="uc-domain">${uc.domain}</span>
        </div>
        <div class="uc-card-title">${uc.title}</div>
        <div class="uc-card-sub">${uc.subtitle}</div>
      `;
      btn.addEventListener("click", () => selectUseCase(uc.id));
      list.appendChild(btn);
    }
    renderUploads();
  }

  function renderUploads() {
    const container = $("uploadList");
    container.innerHTML = "";
    for (const up of state.uploads) {
      const item = document.createElement("div");
      item.className = "upload-item";
      item.innerHTML = `
        <span>📄 ${up.filename}</span>
        <span>${formatBytes(up.size_bytes)}</span>
      `;
      item.addEventListener("click", () => {
        loadCustomRecording(up.recording_url, up.filename, up.size_bytes);
      });
      container.appendChild(item);
    }
  }

  function renderKPIs(kpis) {
    const strip = $("kpiStrip");
    strip.innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card">
        <div class="kpi-label">${k.label}</div>
        <div class="kpi-value">${k.value}</div>
        <div class="kpi-delta tone-${k.tone}">${k.delta}</div>
      </div>
    `
      )
      .join("");
  }

  function renderAlerts(alerts) {
    const tbody = $("alertTableBody");
    const openCount = alerts.filter((a) => !a.acknowledged).length;
    $("alertCountBadge").textContent = String(openCount);

    tbody.innerHTML = "";
    for (const alert of alerts) {
      const tr = document.createElement("tr");
      const statusHtml = alert.acknowledged
        ? `<span class="wo-badge">✓ Ack · ${alert.work_order || "Logged"}</span>`
        : `<button class="btn btn-secondary btn-ack" data-id="${alert.id}">Ack &amp; Create WO</button>`;
      tr.innerHTML = `
        <td><span class="sev-pill sev-${alert.severity}">${alert.severity}</span></td>
        <td><strong>${alert.id}</strong></td>
        <td>${alert.timestamp}</td>
        <td>${alert.asset}</td>
        <td>
          <div>${alert.message}</div>
          <div style="color:var(--text-muted);font-size:11px;margin-top:2px;">Action: ${alert.recommended_action}</div>
        </td>
        <td>${statusHtml}</td>
      `;
      tbody.appendChild(tr);
    }

    tbody.querySelectorAll(".btn-ack").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const alertId = btn.getAttribute("data-id");
        btn.disabled = true;
        btn.textContent = "Creating…";
        const resp = await fetch(`/api/alerts/${encodeURIComponent(alertId)}/ack`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ operator: "Enterprise Ops Lead", create_work_order: true }),
        });
        const data = await resp.json();
        const uc = state.usecases.find((u) => u.id === state.activeId);
        if (uc) {
          const target = uc.alerts.find((a) => a.id === alertId);
          if (target) Object.assign(target, data);
          renderAlerts(uc.alerts);
        }
        showToast(`Alert ${alertId} acknowledged — created ${data.work_order}`);
      });
    });
  }

  function renderBrief(uc) {
    $("executivePitchText").textContent = uc.executive_pitch;
    $("capabilityChips").innerHTML = uc.capabilities
      .map((c) => `<span class="cap-chip">${c}</span>`)
      .join("");
  }

  function renderROI(uc, customUnits = null) {
    const roi = uc.roi_model;
    if (!roi) return;
    const units = customUnits ?? roi.default_units;
    $("roiUnitLabel").textContent = roi.unit_label;
    $("roiUnitsSlider").value = String(units);
    $("roiUnitsValue").textContent = String(units);

    const annualSavings = units * roi.savings_per_unit_usd;
    $("roiAnnualSavings").textContent = `$${annualSavings.toLocaleString("en-US")}/yr`;
    $("roiMttr").textContent = `${roi.mttr_before} → ${roi.mttr_after}`;
    $("roiDowntime").textContent = `${roi.downtime_avoided_pct}%`;
    $("roiPayback").textContent = `${roi.payback_months} mo`;

    $("beforeAfterBody").innerHTML = roi.before_after
      .map(
        (row) => `
      <tr>
        <td><strong>${row.metric}</strong></td>
        <td style="color:var(--text-secondary)">${row.legacy}</td>
        <td class="tone-good"><strong>${row.nexusops}</strong></td>
      </tr>
    `
      )
      .join("");
  }

  function renderTech(uc) {
    const tech = uc.tech_integration;
    if (!tech) return;
    $("techProtocols").innerHTML = tech.protocols
      .map((p) => `<span class="cap-chip">${p}</span>`)
      .join("");
    $("techEntities").innerHTML = tech.entity_paths
      .map((e) => `<span class="entity-pill">${e}</span>`)
      .join("");
    $("techSnippet").textContent = tech.snippet;
  }

  function renderTourBanner() {
    const banner = $("tourBanner");
    banner.classList.toggle("hidden", !state.tourActive);
    if (!state.tourActive) return;

    const idx = state.usecases.findIndex((u) => u.id === state.activeId);
    const uc = state.usecases[idx];
    if (!uc) return;

    $("tourStepBadge").textContent = `Step ${idx + 1} / ${state.usecases.length}`;
    $("tourScenarioTitle").textContent = `${uc.code}: ${uc.title}`;
    $("tourVisualCue").textContent = uc.tour?.visual_cue || "";
    $("tourBizImpact").textContent = uc.tour?.business_impact || "";
    $("tourTechDiff").textContent = uc.tour?.tech_differentiator || "";
    $("btnTourPrev").disabled = idx <= 0;
    $("btnTourNext").textContent = idx >= state.usecases.length - 1 ? "Finish Tour" : "Next →";
  }

  function updatePresetButtons(presetName) {
    state.activePreset = presetName;
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-preset") === presetName);
    });
  }

  function loadCustomRecording(recordingUrl, filename, sizeBytes) {
    state.currentRecordingUrl = recordingUrl;
    setOverlay(true, `Loading customer recording ${filename}…`);
    const frame = $("rerunFrame");
    frame.src = buildViewerSrc(recordingUrl);
    $("recordingMeta").textContent = `Custom Upload: ${filename} (${formatBytes(sizeBytes)})`;
    setTimeout(() => setOverlay(false), 1200);
    showToast(`Loaded ${filename} in white-labeled viewport`);
  }

  async function runActiveScenario(customSteps = null) {
    const uc = state.usecases.find((u) => u.id === state.activeId);
    if (!uc) return;

    const steps = customSteps ?? Number($("stepsSlider").value);
    const modeLabel = state.engineerMode ? "Engineer View" : "Customer View";
    setOverlay(true, `Generating ${uc.title} (${modeLabel})…`);

    try {
      const resp = await fetch(`/api/usecases/${encodeURIComponent(uc.id)}/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ steps, engineer_mode: state.engineerMode }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();

      uc.kpis = data.kpis;
      uc.alerts = data.alerts;
      renderKPIs(data.kpis);
      renderAlerts(data.alerts);

      state.currentRecordingUrl = data.recording_url;
      const frame = $("rerunFrame");
      frame.src = buildViewerSrc(data.recording_url);

      $("recordingMeta").textContent =
        `Active Stream: ${data.filename} · ${formatBytes(data.size_bytes)} · Built in ${data.generated_ms} ms · ${modeLabel}`;

      setTimeout(() => setOverlay(false), 900);
    } catch (err) {
      setOverlay(false);
      showToast(`Failed to generate scenario: ${err.message}`);
    }
  }

  function selectUseCase(id) {
    state.activeId = id;
    const uc = state.usecases.find((u) => u.id === id);
    if (!uc) return;

    renderSidebar();
    $("activeSiteText").textContent = uc.site;
    $("ucCodeBadge").textContent = uc.code;
    $("ucTitle").textContent = uc.title;
    $("ucSubtitle").textContent = uc.subtitle;

    const slider = $("stepsSlider");
    slider.min = uc.min_steps;
    slider.max = uc.max_steps;
    slider.value = uc.default_steps;
    $("stepsLabel").textContent = uc.step_label;
    $("stepsValue").textContent = String(uc.default_steps);

    renderKPIs(uc.kpis);
    renderAlerts(uc.alerts);
    renderBrief(uc);
    renderROI(uc);
    renderTech(uc);
    updatePresetButtons("anomaly");
    renderTourBanner();

    runActiveScenario(uc.default_steps);
  }

  async function uploadRrdFile(file) {
    if (!file) return;
    setOverlay(true, `Uploading ${file.name}…`);
    try {
      const resp = await fetch("/api/upload", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": file.name,
        },
        body: file,
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Upload failed");
      state.uploads.unshift(data);
      renderUploads();
      loadCustomRecording(data.recording_url, data.filename, data.size_bytes);
    } catch (err) {
      setOverlay(false);
      showToast(`Upload error: ${err.message}`);
    }
  }

  async function checkHealth() {
    try {
      const resp = await fetch("/api/health");
      const data = await resp.json();
      const online = data.rerun_engine_online;
      $("engineDot").className = `dot ${online ? "dot-good" : "dot-crit"}`;
      $("engineStatusText").textContent = online
        ? "WebGPU Engine Online · Zero Docker"
        : "Engine Offline";
    } catch {
      $("engineDot").className = "dot dot-crit";
      $("engineStatusText").textContent = "API Unreachable";
    }
  }

  function wireEvents() {
    $("stepsSlider").addEventListener("input", (e) => {
      $("stepsValue").textContent = e.target.value;
    });

    $("btnRunScenario").addEventListener("click", () => runActiveScenario());

    $("btnReloadViewer").addEventListener("click", () => {
      if (state.currentRecordingUrl) {
        $("rerunFrame").src = buildViewerSrc(state.currentRecordingUrl);
        showToast("Reloaded embedded visualization");
      }
    });

    $("btnFullscreen").addEventListener("click", () => {
      const stage = $("viewerStage");
      if (!document.fullscreenElement) {
        stage.requestFullscreen?.();
      } else {
        document.exitFullscreen?.();
      }
    });

    $("btnCustomerMode").addEventListener("click", () => {
      if (!state.engineerMode) return;
      state.engineerMode = false;
      $("btnCustomerMode").classList.add("active");
      $("btnEngineerMode").classList.remove("active");
      showToast("Switched to Customer View (white-labeled, no developer chrome)");
      runActiveScenario();
    });

    $("btnEngineerMode").addEventListener("click", () => {
      if (state.engineerMode) return;
      state.engineerMode = true;
      $("btnEngineerMode").classList.add("active");
      $("btnCustomerMode").classList.remove("active");
      showToast("Switched to Engineer View (full inspector & timeline unlocked)");
      runActiveScenario();
    });

    $("btnExportReport").addEventListener("click", () => {
      window.open(`/api/reports/${encodeURIComponent(state.activeId)}`, "_blank");
      showToast(`Exported Executive Report for ${state.activeId}`);
    });

    $("btnThemeToggle").addEventListener("click", () => {
      const html = document.documentElement;
      const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
      html.setAttribute("data-theme", next);
    });

    // Scenario presets (Normal / Anomaly / Stress)
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const preset = btn.getAttribute("data-preset");
        const uc = state.usecases.find((u) => u.id === state.activeId);
        if (!uc || !uc.presets?.[preset]) return;
        const steps = uc.presets[preset];
        $("stepsSlider").value = String(steps);
        $("stepsValue").textContent = String(steps);
        updatePresetButtons(preset);
        showToast(`Applying "${preset.toUpperCase()}" preset (${steps} steps)…`);
        runActiveScenario(steps);
      });
    });

    // ROI rollout scale slider
    $("roiUnitsSlider").addEventListener("input", (e) => {
      const uc = state.usecases.find((u) => u.id === state.activeId);
      if (uc) renderROI(uc, Number(e.target.value));
    });

    // Copy SDK snippet
    $("btnCopySnippet").addEventListener("click", async () => {
      const text = $("techSnippet").textContent || "";
      try {
        await navigator.clipboard.writeText(text);
        showToast("Copied Python / Edge SDK snippet to clipboard");
      } catch {
        showToast("Snippet ready to copy from code box");
      }
    });

    // Guided Stakeholder Tour controls
    $("btnStartTour").addEventListener("click", () => {
      state.tourActive = true;
      selectUseCase(state.usecases[0]?.id || "warehouse");
      showToast("Guided 5-Step Stakeholder Demo Tour started");
    });

    $("btnTourExit").addEventListener("click", () => {
      state.tourActive = false;
      renderTourBanner();
    });

    $("btnTourPrev").addEventListener("click", () => {
      const idx = state.usecases.findIndex((u) => u.id === state.activeId);
      if (idx > 0) selectUseCase(state.usecases[idx - 1].id);
    });

    $("btnTourNext").addEventListener("click", () => {
      const idx = state.usecases.findIndex((u) => u.id === state.activeId);
      if (idx < state.usecases.length - 1) {
        selectUseCase(state.usecases[idx + 1].id);
      } else {
        state.tourActive = false;
        renderTourBanner();
        showToast("Completed 5-Step Physical AI Stakeholder Tour!");
      }
    });

    // Bottom tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-tab");
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
        btn.classList.add("active");
        $(`tab-${target}`).classList.add("active");
      });
    });

    // Architecture modal
    $("btnArchModal").addEventListener("click", () => $("archModal").classList.remove("hidden"));
    $("btnCloseModal").addEventListener("click", () => $("archModal").classList.add("hidden"));
    $("archModal").addEventListener("click", (e) => {
      if (e.target === $("archModal")) $("archModal").classList.add("hidden");
    });

    // Upload drag & drop
    const dz = $("uploadDropzone");
    const input = $("rrdFileInput");
    input.addEventListener("change", () => {
      if (input.files?.[0]) uploadRrdFile(input.files[0]);
      input.value = "";
    });
    dz.addEventListener("dragover", (e) => {
      e.preventDefault();
      dz.classList.add("dragover");
    });
    dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("dragover");
      if (e.dataTransfer?.files?.[0]) uploadRrdFile(e.dataTransfer.files[0]);
    });
  }

  async function init() {
    wireEvents();
    await checkHealth();
    const resp = await fetch("/api/usecases");
    const data = await resp.json();
    state.rerunEngineUrl = data.rerun_engine_url;
    state.usecases = data.usecases;
    state.uploads = data.uploads || [];
    if (state.usecases.length > 0) {
      selectUseCase(state.usecases[0].id);
    }
  }

  init();
})();
