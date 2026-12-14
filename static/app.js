const state = {
  meta: {
    gouvernorats: [],
    statuts: [],
    categories: [],
    sources: [],
    default_whatsapp_template: "",
    whatsapp_template: "",
    apify_configured: false,
    apify_token_masked: "",
  },
  clearApifyToken: false,
  activeJobId: null,
  pollTimer: null,
  filterTimer: null,
  currentView: "latest",
  currentRappel: "",
  lastItems: [],
  map: null,
  markersLayer: null,
};

const els = {
  tabBtns: document.querySelectorAll(".tab-btn[data-tab]"),
  tabPanels: document.querySelectorAll(".tab-panel"),
  navTotalBadge: document.getElementById("navTotalBadge"),

  // Onglet 1
  scrapeForm: document.getElementById("scrapeForm"),
  keyword: document.getElementById("keyword"),
  gouvernorat: document.getElementById("gouvernorat"),
  ville: document.getElementById("ville"),
  maxResults: document.getElementById("maxResults"),
  maxResultsVal: document.getElementById("maxResultsVal"),
  btnLaunch: document.getElementById("btnLaunch"),
  idleState: document.getElementById("idleState"),
  progressArea: document.getElementById("progressArea"),
  progressMsg: document.getElementById("progressMsg"),
  progressPct: document.getElementById("progressPct"),
  progressBar: document.getElementById("progressBar"),
  liveNewCount: document.getElementById("liveNewCount"),
  liveDupCount: document.getElementById("liveDupCount"),
  liveFoundCount: document.getElementById("liveFoundCount"),
  warningsBox: document.getElementById("warningsBox"),
  logsList: document.getElementById("logsList"),
  doneActions: document.getElementById("doneActions"),
  btnGoToBase: document.getElementById("btnGoToBase"),

  // Onglet 2
  viewBtns: document.querySelectorAll(".view-btn"),
  badgeLatest: document.getElementById("badgeLatest"),
  badgeFavorites: document.getElementById("badgeFavorites"),
  badgeAll: document.getElementById("badgeAll"),
  btnRappelToday: document.getElementById("btnRappelToday"),
  btnRappelOverdue: document.getElementById("btnRappelOverdue"),
  badgeRappelToday: document.getElementById("badgeRappelToday"),
  badgeRappelOverdue: document.getElementById("badgeRappelOverdue"),
  btnCleanup: document.getElementById("btnCleanup"),
  kpiTotal: document.getElementById("kpiTotal"),
  kpiNouveaux: document.getElementById("kpiNouveaux"),
  kpiContactes: document.getElementById("kpiContactes"),
  kpiInteresses: document.getElementById("kpiInteresses"),
  filterSearch: document.getElementById("filterSearch"),
  filterGouv: document.getElementById("filterGouv"),
  filterCategorie: document.getElementById("filterCategorie"),
  filterActivite: document.getElementById("filterActivite"),
  filterSource: document.getElementById("filterSource"),
  filterStatut: document.getElementById("filterStatut"),
  filteredCountLabel: document.getElementById("filteredCountLabel"),
  btnResetFilters: document.getElementById("btnResetFilters"),
  btnExportExcel: document.getElementById("btnExportExcel"),
  prospectsBody: document.getElementById("prospectsBody"),
  toast: document.getElementById("toast"),

  // Onglet 3 (Carte Terrain)
  mapCountBadge: document.getElementById("mapCountBadge"),
  mapSubtitle: document.getElementById("mapSubtitle"),
  btnMapToFilters: document.getElementById("btnMapToFilters"),

  // Modales
  confirmModal: document.getElementById("confirmModal"),
  modalTitle: document.getElementById("modalTitle"),
  modalBody: document.getElementById("modalBody"),
  modalConfirmBtn: document.getElementById("modalConfirmBtn"),
  modalCancelBtn: document.getElementById("modalCancelBtn"),
  modalCloseBtn: document.getElementById("modalCloseBtn"),

  btnOpenSettings: document.getElementById("btnOpenSettings"),
  settingsModal: document.getElementById("settingsModal"),
  settingsCloseBtn: document.getElementById("settingsCloseBtn"),
  settingsCancelBtn: document.getElementById("settingsCancelBtn"),
  settingsSaveBtn: document.getElementById("settingsSaveBtn"),
  btnResetTpl: document.getElementById("btnResetTpl"),
  whatsappTplInput: document.getElementById("whatsappTplInput"),
  apifyTokenInput: document.getElementById("apifyTokenInput"),
  apifyModalStatus: document.getElementById("apifyModalStatus"),
  btnToggleToken: document.getElementById("btnToggleToken"),
  btnClearToken: document.getElementById("btnClearToken"),

  apifyBadge: document.getElementById("apifyBadge"),
  apifyNotice: document.getElementById("apifyNotice"),
  btnApifyConfig: document.getElementById("btnApifyConfig"),
  apifyForm: document.getElementById("apifyForm"),
  apifyKeyword: document.getElementById("apifyKeyword"),
  apifyLocation: document.getElementById("apifyLocation"),
  apifyMaxResults: document.getElementById("apifyMaxResults"),
  btnLaunchApify: document.getElementById("btnLaunchApify"),

  lastKpis: null,
};

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    els.toast.classList.add("hidden");
  }, 2400);
}

function openConfirmModal({ title, bodyHtml, confirmLabel = "Confirmer" }) {
  return new Promise((resolve) => {
    els.modalTitle.textContent = title;
    els.modalBody.innerHTML = bodyHtml;
    els.modalConfirmBtn.textContent = confirmLabel;
    els.confirmModal.classList.remove("hidden");

    const close = (result) => {
      els.confirmModal.classList.add("hidden");
      els.modalConfirmBtn.removeEventListener("click", onConfirm);
      els.modalCancelBtn.removeEventListener("click", onCancel);
      els.modalCloseBtn.removeEventListener("click", onCancel);
      els.confirmModal.removeEventListener("click", onBackdrop);
      resolve(result);
    };
    const onConfirm = () => close(true);
    const onCancel = () => close(false);
    const onBackdrop = (e) => {
      if (e.target === els.confirmModal) close(false);
    };

    els.modalConfirmBtn.addEventListener("click", onConfirm);
    els.modalCancelBtn.addEventListener("click", onCancel);
    els.modalCloseBtn.addEventListener("click", onCancel);
    els.confirmModal.addEventListener("click", onBackdrop);
  });
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function todayIso() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function buildWhatsappUrl(prospect) {
  const digits = String(prospect.telephone_digits || prospect.telephone || "").replace(/\D/g, "");
  if (digits.length !== 8) return "";
  const tpl =
    state.meta.whatsapp_template ||
    state.meta.default_whatsapp_template ||
    "Bonjour, nous accompagnons les professionnels de {activite} pour développer leur projet.";
  const activite = prospect.activite || prospect.mot_cle || prospect.categorie || "votre secteur";
  const msg = tpl
    .replaceAll("{activite}", activite)
    .replaceAll("{nom}", prospect.nom || "")
    .replaceAll("{gouvernorat}", prospect.gouvernorat || "Tunisie");
  return `https://wa.me/216${digits}?text=${encodeURIComponent(msg)}`;
}

function resetAllFiltersAndForm() {
  // Réinitialise les filtres du tableau
  els.filterSearch.value = "";
  els.filterGouv.value = "";
  els.filterCategorie.value = "";
  els.filterActivite.value = "";
  els.filterSource.value = "";
  els.filterStatut.value = "";
  state.currentRappel = "";
  els.btnRappelToday.classList.remove("active");
  els.btnRappelOverdue.classList.remove("active");
  setActiveView("latest", false);

  // Réinitialise le formulaire de recherche Web et Apify
  els.keyword.value = "";
  els.gouvernorat.value = "Toute la Tunisie";
  els.ville.value = "";
  els.maxResults.value = "15";
  els.maxResultsVal.textContent = "15";
  document.querySelectorAll('input[name="source"]').forEach((cb) => {
    cb.checked = true;
  });
  if (els.apifyKeyword) els.apifyKeyword.value = "";
  if (els.apifyLocation) els.apifyLocation.value = "";
  if (els.apifyMaxResults) els.apifyMaxResults.value = "15";

  // Remet le panneau de progression à zéro si aucune collecte n'est en cours
  if (!state.pollTimer) {
    els.idleState.classList.remove("hidden");
    els.progressArea.classList.add("hidden");
    els.doneActions.classList.add("hidden");
    els.warningsBox.classList.add("hidden");
    els.warningsBox.innerHTML = "";
    els.logsList.innerHTML = "";
    els.progressBar.style.width = "0%";
    els.progressPct.textContent = "0%";
    els.progressMsg.textContent = "En attente...";
    els.liveNewCount.textContent = "0";
    els.liveDupCount.textContent = "0";
    els.liveFoundCount.textContent = "0";
  }
}

function switchTab(tabName, viewOverride = null) {
  els.tabBtns.forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  els.tabPanels.forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  if (tabName === "search") {
    resetAllFiltersAndForm();
    loadProspects();
  } else if (tabName === "prospects") {
    if (viewOverride) {
      setActiveView(viewOverride, false);
    }
    loadProspects();
  } else if (tabName === "map") {
    loadProspects().then(() => renderTerrainMap());
  }
}

function setActiveView(viewName, reload = true) {
  state.currentView = viewName;
  els.viewBtns.forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
  if (reload) loadProspects();
}

function updateApifyStatusUI() {
  const configured = Boolean(state.meta.apify_configured);
  if (els.apifyBadge) {
    els.apifyBadge.textContent = configured ? "Clé API configurée ✓" : "Clé non configurée";
    els.apifyBadge.className = `apify-badge ${configured ? "is-set" : "not-set"}`;
  }
  if (els.apifyModalStatus) {
    els.apifyModalStatus.textContent = configured
      ? `Configurée (${state.meta.apify_token_masked || "✓"})`
      : "Non configurée";
    els.apifyModalStatus.className = `apify-badge ${configured ? "is-set" : "not-set"}`;
  }
  if (els.apifyNotice) {
    els.apifyNotice.classList.toggle("hidden", configured);
  }
  if (els.btnLaunchApify && !state.pollTimer) {
    els.btnLaunchApify.disabled = !configured;
  }
}

async function initMeta() {
  const res = await fetch("/api/meta");
  state.meta = await res.json();

  state.meta.gouvernorats.forEach((g) => {
    els.gouvernorat.add(new Option(g, g));
    els.filterGouv.add(new Option(g, g));
  });
  state.meta.categories.forEach((c) => els.filterCategorie.add(new Option(c, c)));
  state.meta.sources.forEach((s) => els.filterSource.add(new Option(s, s)));
  state.meta.statuts.forEach((st) => els.filterStatut.add(new Option(st, st)));
  updateApifyStatusUI();
}

function buildFilterQuery() {
  const params = new URLSearchParams();
  params.set("view", state.currentView);
  if (state.currentRappel) params.set("rappel", state.currentRappel);
  if (els.filterGouv.value) params.set("gouvernorat", els.filterGouv.value);
  if (els.filterCategorie.value) params.set("categorie", els.filterCategorie.value);
  if (els.filterActivite.value.trim()) params.set("activite", els.filterActivite.value.trim());
  if (els.filterSource.value) params.set("source", els.filterSource.value);
  if (els.filterStatut.value) params.set("statut", els.filterStatut.value);
  if (els.filterSearch.value.trim()) params.set("search", els.filterSearch.value.trim());
  return params.toString();
}

function updateKpis(kpis) {
  if (!kpis) return;
  els.lastKpis = kpis;
  els.kpiTotal.textContent = kpis.total ?? 0;
  els.navTotalBadge.textContent = kpis.total ?? 0;
  els.kpiNouveaux.textContent = kpis.nouveaux ?? 0;
  els.kpiContactes.textContent = kpis.contactes ?? 0;
  els.kpiInteresses.textContent = kpis.interesses ?? 0;
  if (els.badgeLatest) els.badgeLatest.textContent = kpis.latest ?? 0;
  if (els.badgeFavorites) els.badgeFavorites.textContent = kpis.favoris ?? 0;
  if (els.badgeAll) els.badgeAll.textContent = kpis.total ?? 0;
  if (els.badgeRappelToday) els.badgeRappelToday.textContent = kpis.rappels_aujourdhui ?? 0;
  if (els.badgeRappelOverdue) els.badgeRappelOverdue.textContent = kpis.rappels_en_retard ?? 0;
  if (els.btnCleanup) {
    const cleanable = kpis.cleanable ?? 0;
    els.btnCleanup.textContent = `🧹 Nettoyer les non-retenus (${cleanable})`;
    els.btnCleanup.disabled = cleanable === 0;
  }
}

function statusCssClass(statut) {
  return "status-" + String(statut || "Nouveau").replace(/\s+/g, "-");
}

function catCssClass(cat) {
  if (!cat) return "cat-Services";
  if (cat.startsWith("Production")) return "cat-Production";
  return "cat-" + cat;
}

async function loadProspects() {
  const qs = buildFilterQuery();
  const res = await fetch(`/api/prospects?${qs}`);
  const data = await res.json();
  state.lastItems = data.items || [];

  updateKpis(data.kpis);
  const count = data.count || 0;
  els.filteredCountLabel.textContent =
    count <= 1 ? `${count} prospect affiché` : `${count} prospects affichés`;

  if (!state.lastItems.length) {
    const emptyMsg =
      state.currentRappel
        ? "Aucune relance prévue pour cette alerte."
        : state.currentView === "favorites"
        ? "Aucun favori ou prospect retenu pour le moment. Cliquez sur ☆ ou changez un statut (À appeler / Contacté / Intéressé) pour le conserver ici."
        : "Aucun prospect trouvé pour ces critères. Lancez une recherche dans l'onglet 1 ou modifiez vos filtres.";
    els.prospectsBody.innerHTML = `
      <tr>
        <td colspan="10" class="empty-cell">${emptyMsg}</td>
      </tr>`;
    return;
  }

  const today = todayIso();
  els.prospectsBody.innerHTML = state.lastItems
    .map((p) => {
      const loc = [p.gouvernorat, p.ville].filter(Boolean).join(" — ") || "Non précisé";
      const waUrl = buildWhatsappUrl(p);
      const phoneHtml = p.telephone
        ? `<div class="contact-cell">
             <span class="phone-badge">📞 ${escapeHtml(p.telephone)}</span>
             ${
               waUrl
                 ? `<a class="btn-whatsapp" href="${escapeHtml(waUrl)}" target="_blank" rel="noopener noreferrer">💬 WhatsApp</a>`
                 : ""
             }
           </div>`
        : `<span class="text-muted">Non disponible</span>`;

      const sourceHtml = p.url_source
        ? `<a class="source-link" href="${escapeHtml(p.url_source)}" target="_blank" rel="noopener noreferrer">${escapeHtml(p.source)} ↗</a>`
        : `<span>${escapeHtml(p.source)}</span>`;

      const optionsHtml = state.meta.statuts
        .map(
          (st) =>
            `<option value="${escapeHtml(st)}" ${st === p.statut ? "selected" : ""}>${escapeHtml(st)}</option>`
        )
        .join("");

      const isFav = Number(p.favori) === 1;
      const rappelVal = p.date_rappel || "";
      let rappelClass = "rappel-input";
      if (rappelVal && p.statut !== "Non intéressé") {
        if (rappelVal < today) rappelClass += " is-overdue";
        else if (rappelVal === today) rappelClass += " is-today";
      }

      return `
        <tr data-id="${p.id}">
          <td>
            <button
              type="button"
              class="btn-star ${isFav ? "starred" : ""}"
              data-action="favorite"
              data-id="${p.id}"
              data-fav="${isFav ? "1" : "0"}"
              title="${isFav ? "Retirer des favoris" : "Ajouter aux favoris"}"
            >${isFav ? "★" : "☆"}</button>
          </td>
          <td>
            <div class="prospect-name">${escapeHtml(p.nom)}</div>
            <small class="text-muted">${escapeHtml(p.date_ajout)}</small>
          </td>
          <td>
            <div>${escapeHtml(p.activite || p.mot_cle || "-")}</div>
            <span class="cat-badge ${catCssClass(p.categorie)}">${escapeHtml(p.categorie)}</span>
          </td>
          <td>${escapeHtml(loc)}</td>
          <td>${phoneHtml}</td>
          <td>${sourceHtml}</td>
          <td>
            <input
              type="date"
              class="${rappelClass}"
              data-action="rappel"
              data-id="${p.id}"
              value="${escapeHtml(rappelVal)}"
              title="Date de rappel"
            />
          </td>
          <td>
            <select class="status-select ${statusCssClass(p.statut)}" data-action="status" data-id="${p.id}">
              ${optionsHtml}
            </select>
          </td>
          <td>
            <textarea
              rows="2"
              class="note-input"
              data-action="note"
              data-id="${p.id}"
              placeholder="Ajouter une note..."
            >${escapeHtml(p.note || "")}</textarea>
          </td>
          <td>
            <button type="button" class="btn-delete" data-action="delete" data-id="${p.id}" title="Supprimer">🗑️</button>
          </td>
        </tr>`;
    })
    .join("");
}

function renderTerrainMap() {
  if (typeof L === "undefined") return;

  if (!state.map) {
    state.map = L.map("terrainMap").setView([35.6, 9.8], 7);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap",
    }).addTo(state.map);
    state.markersLayer = L.layerGroup().addTo(state.map);
  }

  setTimeout(() => {
    state.map.invalidateSize();
  }, 150);

  state.markersLayer.clearLayers();
  const items = state.lastItems || [];
  els.mapCountBadge.textContent =
    items.length <= 1 ? `${items.length} point affiché` : `${items.length} points affichés`;

  const bounds = [];
  items.forEach((p) => {
    if (p.lat == null || p.lng == null) return;
    const lat = Number(p.lat);
    const lng = Number(p.lng);
    bounds.push([lat, lng]);

    const waUrl = buildWhatsappUrl(p);
    const dirUrl = p.exact_geo
      ? `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`
      : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
          `${p.nom} ${p.ville || ""} ${p.gouvernorat || ""} Tunisie`
        )}`;

    const popupHtml = `
      <div class="map-popup">
        <h4>${escapeHtml(p.nom)}</h4>
        <p><strong>Activité :</strong> ${escapeHtml(p.activite || p.mot_cle || "-")}</p>
        <p><strong>Lieu :</strong> ${escapeHtml([p.gouvernorat, p.ville].filter(Boolean).join(" — ") || "Tunisie")}</p>
        <p><strong>Tél :</strong> ${escapeHtml(p.telephone || "Non disponible")}</p>
        <p><strong>Statut :</strong> ${escapeHtml(p.statut)}</p>
        <div class="map-popup-actions">
          ${
            waUrl
              ? `<a class="btn-whatsapp" href="${escapeHtml(waUrl)}" target="_blank" rel="noopener noreferrer">💬 WhatsApp</a>`
              : ""
          }
          <a class="btn-gmaps-dir" href="${escapeHtml(dirUrl)}" target="_blank" rel="noopener noreferrer">📍 Itinéraire Google Maps</a>
        </div>
      </div>
    `;

    const markerColor = p.statut === "Intéressé" ? "#008237" : p.favori ? "#eab308" : "#005f27";
    const marker = L.circleMarker([lat, lng], {
      radius: 8,
      fillColor: markerColor,
      color: "#ffffff",
      weight: 2,
      opacity: 1,
      fillOpacity: 0.92,
    }).bindPopup(popupHtml);

    state.markersLayer.addLayer(marker);
  });

  if (bounds.length > 0) {
    state.map.fitBounds(bounds, { padding: [35, 35], maxZoom: 13 });
  } else {
    state.map.setView([35.6, 9.8], 7);
  }
}

async function saveProspectField(id, payload, el = null) {
  const res = await fetch(`/api/prospects/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    const data = await res.json();
    updateKpis(data.kpis);
    if (el && payload.statut) {
      el.className = `status-select ${statusCssClass(payload.statut)}`;
      const row = el.closest("tr");
      const starBtn = row?.querySelector("button[data-action='favorite']");
      if (starBtn && data.item) {
        const isFav = Number(data.item.favori) === 1;
        starBtn.dataset.fav = isFav ? "1" : "0";
        starBtn.classList.toggle("starred", isFav);
        starBtn.textContent = isFav ? "★" : "☆";
      }
    }
    if (el && payload.date_rappel !== undefined) {
      const today = todayIso();
      let cls = "rappel-input";
      if (payload.date_rappel) {
        if (payload.date_rappel < today) cls += " is-overdue";
        else if (payload.date_rappel === today) cls += " is-today";
      }
      el.className = cls;
    }
    showToast("Sauvegardé dans SQLite ✓");
  }
}

async function startScrapeSearch(customPayload = null) {
  const sources =
    customPayload?.sources ||
    Array.from(document.querySelectorAll('input[name="source"]:checked')).map((el) => el.value);

  const keyword = customPayload ? customPayload.keyword : els.keyword.value.trim();
  const gouvernorat = customPayload ? customPayload.gouvernorat : els.gouvernorat.value;
  const ville = customPayload ? customPayload.ville : els.ville.value.trim();
  const max_results = customPayload ? customPayload.max_results : Number(els.maxResults.value);

  if (!keyword) {
    showToast("Veuillez saisir un mot-clé ou choisir un thème");
    (customPayload ? els.apifyKeyword : els.keyword).focus();
    return;
  }
  if (sources.length === 0) {
    showToast("Veuillez cocher au moins une source");
    return;
  }

  els.btnLaunch.disabled = true;
  els.btnLaunch.textContent = "⏳ Collecte en cours...";
  if (els.btnLaunchApify) els.btnLaunchApify.disabled = true;
  els.idleState.classList.add("hidden");
  els.progressArea.classList.remove("hidden");
  els.doneActions.classList.add("hidden");
  els.warningsBox.classList.add("hidden");
  els.progressBar.style.width = "3%";
  els.progressPct.textContent = "3%";

  const res = await fetch("/api/scrape", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      keyword,
      gouvernorat,
      ville,
      max_results,
      sources,
    }),
  });

  if (!res.ok) {
    const err = await res.json();
    showToast(err.detail || "Erreur lors du lancement");
    els.btnLaunch.disabled = false;
    els.btnLaunch.textContent = "🚀 Lancer la recherche Web";
    updateApifyStatusUI();
    return;
  }

  const { job_id } = await res.json();
  state.activeJobId = job_id;
  clearInterval(state.pollTimer);
  state.pollTimer = setInterval(() => pollJob(job_id), 800);
  pollJob(job_id);
}

async function pollJob(jobId) {
  try {
    const res = await fetch(`/api/scrape/${jobId}`);
    if (!res.ok) return;
    const job = await res.json();

    els.progressPct.textContent = `${job.progress}%`;
    els.progressBar.style.width = `${job.progress}%`;
    els.progressMsg.textContent = job.message || "Traitement...";
    els.liveNewCount.textContent = job.new_count ?? 0;
    els.liveDupCount.textContent = job.duplicates_count ?? 0;
    els.liveFoundCount.textContent = job.found_count ?? 0;

    if (job.warnings && job.warnings.length > 0) {
      els.warningsBox.classList.remove("hidden");
      els.warningsBox.innerHTML = job.warnings
        .map((w) => `<div>⚠️ ${escapeHtml(w)}</div>`)
        .join("");
    } else {
      els.warningsBox.classList.add("hidden");
    }

    if (job.logs) {
      els.logsList.innerHTML = job.logs
        .map((line) => `<li>${escapeHtml(line)}</li>`)
        .join("");
      els.logsList.scrollTop = els.logsList.scrollHeight;
    }

    if (job.status === "completed" || job.status === "error") {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      els.btnLaunch.disabled = false;
      els.btnLaunch.textContent = "🚀 Lancer la recherche Web";
      updateApifyStatusUI();
      els.doneActions.classList.remove("hidden");
      loadProspects();
    }
  } catch (err) {
    console.error(err);
  }
}

function bindEvents() {
  els.tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  els.viewBtns.forEach((btn) => {
    btn.addEventListener("click", () => setActiveView(btn.dataset.view));
  });

  [els.btnRappelToday, els.btnRappelOverdue].forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.rappel;
      state.currentRappel = state.currentRappel === target ? "" : target;
      els.btnRappelToday.classList.toggle("active", state.currentRappel === "today");
      els.btnRappelOverdue.classList.toggle("active", state.currentRappel === "overdue");
      if (state.currentRappel && state.currentView === "latest") {
        setActiveView("all", false);
      }
      loadProspects();
    });
  });

  els.btnGoToBase.addEventListener("click", () => switchTab("prospects", "latest"));
  els.btnMapToFilters.addEventListener("click", () => switchTab("prospects"));

  // Mots-clés saisonniers en 1 clic
  document.querySelectorAll(".chip-launch").forEach((chip) => {
    chip.addEventListener("click", () => {
      if (els.btnLaunch.disabled) return;
      els.keyword.value = chip.dataset.kw;
      startScrapeSearch();
    });
  });

  els.maxResults.addEventListener("input", () => {
    els.maxResultsVal.textContent = els.maxResults.value;
  });

  els.scrapeForm.addEventListener("submit", (e) => {
    e.preventDefault();
    startScrapeSearch();
  });

  if (els.apifyForm) {
    els.apifyForm.addEventListener("submit", (e) => {
      e.preventDefault();
      if (!state.meta.apify_configured) {
        showToast("Configurez d'abord votre clé API Apify dans Paramètres");
        els.btnOpenSettings.click();
        return;
      }
      const apifySources = Array.from(
        document.querySelectorAll('input[name="apifySource"]:checked')
      ).map((el) => el.value);
      const kw = els.apifyKeyword.value.trim() || els.keyword.value.trim();
      const loc = els.apifyLocation.value.trim();
      startScrapeSearch({
        keyword: kw,
        gouvernorat: "Toute la Tunisie",
        ville: loc,
        max_results: Math.max(3, Math.min(50, Number(els.apifyMaxResults.value) || 15)),
        sources: apifySources,
      });
    });
  }

  els.btnCleanup.addEventListener("click", async () => {
    const scope = state.currentView === "latest" ? "latest" : "all";
    const cleanCount = els.lastKpis?.cleanable ?? 0;
    const favCount = els.lastKpis?.favoris ?? 0;
    const scopeLabel = scope === "latest" ? "de la dernière recherche" : "de la base";
    const confirmed = await openConfirmModal({
      title: "Nettoyer les prospects non retenus",
      confirmLabel: "Oui, nettoyer",
      bodyHtml: `
        <p>Vous allez supprimer les prospects ${scopeLabel} restés en statut <strong>« Nouveau »</strong> ou <strong>« Non intéressé »</strong> (hors favoris).</p>
        <div class="modal-highlight">
          <strong>${cleanCount}</strong> prospect(s) non retenu(s) au total • <strong>${favCount}</strong> favori(s) / retenu(s) resteront conservés.
        </div>
      `,
    });
    if (!confirmed) return;
    const res = await fetch("/api/prospects/cleanup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scope }),
    });
    if (res.ok) {
      const data = await res.json();
      showToast(`${data.deleted_count} prospect(s) non retenu(s) nettoyé(s)`);
      loadProspects();
    }
  });

  // Paramètres (Apify + message WhatsApp)
  const openSettingsModal = () => {
    state.clearApifyToken = false;
    els.whatsappTplInput.value =
      state.meta.whatsapp_template || state.meta.default_whatsapp_template || "";
    els.apifyTokenInput.value = "";
    els.apifyTokenInput.placeholder = state.meta.apify_configured
      ? `Clé enregistrée (${state.meta.apify_token_masked}) — collez pour remplacer`
      : "apify_api_...";
    updateApifyStatusUI();
    els.settingsModal.classList.remove("hidden");
  };

  els.btnOpenSettings.addEventListener("click", openSettingsModal);
  if (els.btnApifyConfig) {
    els.btnApifyConfig.addEventListener("click", openSettingsModal);
  }

  if (els.btnToggleToken) {
    els.btnToggleToken.addEventListener("click", () => {
      els.apifyTokenInput.type = els.apifyTokenInput.type === "password" ? "text" : "password";
    });
  }

  if (els.btnClearToken) {
    els.btnClearToken.addEventListener("click", () => {
      els.apifyTokenInput.value = "";
      els.apifyTokenInput.placeholder = "Clé effacée (enregistrez pour confirmer)";
      state.clearApifyToken = true;
    });
  }

  const closeSettings = () => els.settingsModal.classList.add("hidden");
  els.settingsCloseBtn.addEventListener("click", closeSettings);
  els.settingsCancelBtn.addEventListener("click", closeSettings);
  els.settingsModal.addEventListener("click", (e) => {
    if (e.target === els.settingsModal) closeSettings();
  });

  document.querySelectorAll(".var-chip").forEach((c) => {
    c.addEventListener("click", () => {
      const ta = els.whatsappTplInput;
      const start = ta.selectionStart ?? ta.value.length;
      const end = ta.selectionEnd ?? ta.value.length;
      ta.value = ta.value.slice(0, start) + c.dataset.var + ta.value.slice(end);
      ta.focus();
    });
  });

  els.btnResetTpl.addEventListener("click", () => {
    els.whatsappTplInput.value = state.meta.default_whatsapp_template || "";
  });

  els.settingsSaveBtn.addEventListener("click", async () => {
    const body = { whatsapp_template: els.whatsappTplInput.value };
    const enteredToken = els.apifyTokenInput.value.trim();
    if (enteredToken) {
      body.apify_api_token = enteredToken;
    } else if (state.clearApifyToken) {
      body.apify_api_token = "";
    }

    const res = await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (res.ok) {
      const data = await res.json();
      state.meta.whatsapp_template = data.whatsapp_template;
      state.meta.apify_configured = data.apify_configured;
      state.meta.apify_token_masked = data.apify_token_masked;
      updateApifyStatusUI();
      closeSettings();
      showToast("Paramètres enregistrés ✓");
      loadProspects();
    }
  });

  // Filtres dynamiques
  const triggerFilter = () => {
    clearTimeout(state.filterTimer);
    state.filterTimer = setTimeout(loadProspects, 220);
  };
  [els.filterGouv, els.filterCategorie, els.filterSource, els.filterStatut].forEach((sel) =>
    sel.addEventListener("change", loadProspects)
  );
  [els.filterSearch, els.filterActivite].forEach((inp) =>
    inp.addEventListener("input", triggerFilter)
  );

  els.btnResetFilters.addEventListener("click", () => {
    els.filterSearch.value = "";
    els.filterGouv.value = "";
    els.filterCategorie.value = "";
    els.filterActivite.value = "";
    els.filterSource.value = "";
    els.filterStatut.value = "";
    state.currentRappel = "";
    els.btnRappelToday.classList.remove("active");
    els.btnRappelOverdue.classList.remove("active");
    loadProspects();
  });

  els.btnExportExcel.addEventListener("click", () => {
    const qs = buildFilterQuery();
    window.location.href = `/api/export?${qs}`;
  });

  // Actions directes dans le tableau (sauvegarde immédiate SQLite)
  const noteTimers = new Map();

  els.prospectsBody.addEventListener("input", (e) => {
    const target = e.target;
    const id = target.dataset.id;
    if (!id || target.dataset.action !== "note") return;
    clearTimeout(noteTimers.get(id));
    noteTimers.set(
      id,
      setTimeout(() => {
        saveProspectField(Number(id), { note: target.value });
      }, 600)
    );
  });

  els.prospectsBody.addEventListener("change", (e) => {
    const target = e.target;
    const id = target.dataset.id;
    if (!id) return;

    if (target.dataset.action === "status") {
      saveProspectField(Number(id), { statut: target.value }, target);
    } else if (target.dataset.action === "rappel") {
      saveProspectField(Number(id), { date_rappel: target.value }, target);
    } else if (target.dataset.action === "note") {
      clearTimeout(noteTimers.get(id));
      saveProspectField(Number(id), { note: target.value });
    }
  });

  els.prospectsBody.addEventListener("click", async (e) => {
    const starBtn = e.target.closest("[data-action='favorite']");
    if (starBtn) {
      const id = Number(starBtn.dataset.id);
      const nextFav = starBtn.dataset.fav !== "1";
      const res = await fetch(`/api/prospects/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ favori: nextFav }),
      });
      if (res.ok) {
        const data = await res.json();
        updateKpis(data.kpis);
        starBtn.dataset.fav = nextFav ? "1" : "0";
        starBtn.classList.toggle("starred", nextFav);
        starBtn.textContent = nextFav ? "★" : "☆";
        starBtn.title = nextFav ? "Retirer des favoris" : "Ajouter aux favoris";
        showToast(nextFav ? "Ajouté aux favoris ★" : "Retiré des favoris");
        if (!nextFav && state.currentView === "favorites") {
          loadProspects();
        }
      }
      return;
    }

    const btn = e.target.closest("[data-action='delete']");
    if (!btn) return;
    const id = Number(btn.dataset.id);
    const confirmed = await openConfirmModal({
      title: "Supprimer ce prospect",
      confirmLabel: "Supprimer",
      bodyHtml: "<p>Voulez-vous vraiment supprimer définitivement ce prospect de la base ?</p>",
    });
    if (!confirmed) return;
    const res = await fetch(`/api/prospects/${id}`, { method: "DELETE" });
    if (res.ok) {
      showToast("Prospect supprimé");
      loadProspects();
    }
  });
}

(async function bootstrap() {
  await initMeta();
  bindEvents();
  await loadProspects();
})();
