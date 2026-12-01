/* Shared client utilities for AgriConnect AI */

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return "";
}

async function apiFetch(url, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  opts.headers = opts.headers ? { ...options.headers } : {};

  if (!(opts.body instanceof FormData)) {
    if (opts.body && typeof opts.body === "object") {
      opts.body = JSON.stringify(opts.body);
      opts.headers["Content-Type"] = "application/json";
    }
  }
  const csrf = getCookie("csrftoken");
  if (csrf) {
    opts.headers["X-CSRFToken"] = csrf;
  }

  const res = await fetch(url, opts);
  let data = {};
  try {
    data = await res.json();
  } catch (e) {
    data = {};
  }
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function showToast(message, type = "info") {
  let container = document.getElementById("toastContainer");
  if (!container) {
    container = document.createElement("div");
    container.id = "toastContainer";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

function formatINR(val) {
  const num = Number(val || 0);
  return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function connectLiveStream(handlers = {}) {
  if (!window.EventSource) return null;
  const es = new EventSource("/api/events/stream/");
  Object.entries(handlers).forEach(([eventName, fn]) => {
    es.addEventListener(eventName, (ev) => {
      try {
        const data = JSON.parse(ev.data);
        fn(data);
      } catch (err) {
        console.warn("SSE parse error", err);
      }
    });
  });
  es.onerror = () => {
    console.warn("SSE stream reconnecting or session expired.");
  };
  return es;
}

async function logoutUser(redirectUrl = "/") {
  try {
    await apiFetch("/api/auth/logout/", { method: "POST" });
  } catch (err) {
    console.warn("Logout notice:", err);
  }
  window.location.href = redirectUrl;
}

/* Role-Scoped Database Notification Center */
function initNotificationCenter(onNavigateTab = null) {
  const bellBtn = document.getElementById("notifBellBtn");
  const badge = document.getElementById("notifBadge");
  const modal = document.getElementById("notifModal");
  const listEl = document.getElementById("notifList");
  const markAllBtn = document.getElementById("notifMarkAllBtn");
  if (!bellBtn || !modal || !listEl) return { refresh: async () => {} };

  async function refresh() {
    try {
      const data = await apiFetch("/api/notifications/");
      if (badge) {
        badge.textContent = data.unread_count || 0;
        badge.style.display = data.unread_count > 0 ? "inline-flex" : "none";
      }
      const _i = window.KrishiI18n || null;
      const isKn = _i && _i.getSiteLang() === "kn";
      const items = data.notifications || [];
      if (!items.length) {
        listEl.innerHTML = `<p style='color:var(--muted);'>${isKn ? _i.t("modal.no_notifications") : "No notifications yet."}</p>`;
        return;
      }
      listEl.innerHTML = items
        .map((n) => `
          <div style="border:1px solid var(--border); border-radius:10px; padding:10px 12px; margin-bottom:8px; ${n.is_read ? 'opacity:0.75;' : 'border-color:var(--emerald);'}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <strong>${escapeHtml(n.title)}</strong>
              <span class="pill ${n.is_read ? 'pill-gray' : 'pill-green'}">${n.is_read ? (isKn ? 'ಓದಲಾಗಿದೆ' : 'Read') : (isKn ? 'ಹೊಸದು' : 'New')}</span>
            </div>
            <div style="font-size:0.86rem; color:var(--muted); margin:4px 0;">${escapeHtml(n.message)}</div>
            <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.78rem; color:var(--muted);">
              <span>${new Date(n.created_at).toLocaleString()}</span>
              <div style="display:flex; gap:6px;">
                ${n.link_tab && onNavigateTab ? `<button type="button" class="btn btn-outline btn-sm" data-notif-tab="${escapeHtml(n.link_tab)}" data-notif-id="${n.id}">${isKn ? 'ತೆರೆಯಿರಿ' : 'Open'}</button>` : ""}
                ${!n.is_read ? `<button type="button" class="btn btn-primary btn-sm" data-notif-read="${n.id}">${isKn ? 'ಓದಿದಂತೆ ಗುರುತಿಸಿ' : 'Mark Read'}</button>` : ""}
              </div>
            </div>
          </div>
        `)
        .join("");

      listEl.querySelectorAll("[data-notif-read]").forEach((b) => {
        b.addEventListener("click", async () => {
          await apiFetch("/api/notifications/read/", {
            method: "POST",
            body: { notification_id: Number(b.getAttribute("data-notif-read")) },
          });
          await refresh();
        });
      });
      listEl.querySelectorAll("[data-notif-tab]").forEach((b) => {
        b.addEventListener("click", async () => {
          const tab = b.getAttribute("data-notif-tab");
          const nid = Number(b.getAttribute("data-notif-id"));
          await apiFetch("/api/notifications/read/", { method: "POST", body: { notification_id: nid } });
          modal.classList.remove("open");
          if (onNavigateTab) onNavigateTab(tab);
          await refresh();
        });
      });
    } catch (err) {
      console.warn("Notifications load failed:", err);
    }
  }

  bellBtn.addEventListener("click", async () => {
    modal.classList.add("open");
    await refresh();
  });

  if (markAllBtn) {
    markAllBtn.addEventListener("click", async () => {
      await apiFetch("/api/notifications/read/", { method: "POST", body: {} });
      const _i = window.KrishiI18n || null;
      showToast(_i && _i.getSiteLang() === "kn" ? _i.t("modal.all_read_toast") : "All notifications marked as read.", "success");
      await refresh();
    });
  }

  refresh();
  return { refresh };
}

/* SVG Line Chart for Market Intelligence */
function renderMarketChart(containerEl, series, predictedPrice = null, isDemoData = true) {
  if (!containerEl) return;
  if (!series || series.length === 0) {
    containerEl.innerHTML = "<p style='color:var(--muted)'>No observed mandi observations available for the selected filters.</p>";
    return;
  }
  const w = 640;
  const h = 230;
  const pad = 38;
  const hasForecast = predictedPrice !== null && predictedPrice !== undefined && Number(predictedPrice) > 0;
  const vals = series.map((s) => Number(s.modal_price));
  if (hasForecast) vals.push(Number(predictedPrice));
  const minV = Math.min(...vals) * 0.94;
  const maxV = Math.max(...vals) * 1.06 || 100;
  const range = maxV - minV || 1;
  const totalSlots = series.length + (hasForecast ? 1 : 0);

  const pts = series.map((s, idx) => {
    const x = pad + (idx / Math.max(1, totalSlots - 1)) * (w - pad * 2);
    const y = h - pad - ((Number(s.modal_price) - minV) / range) * (h - pad * 2);
    return {
      x,
      y,
      label: s.date.slice(5),
      val: s.modal_price,
      minP: s.min_price,
      maxP: s.max_price,
      mandi: s.mandi,
    };
  });

  let forecastSvg = "";
  if (hasForecast && pts.length) {
    const fx = pad + ((totalSlots - 1) / Math.max(1, totalSlots - 1)) * (w - pad * 2);
    const fy = h - pad - ((Number(predictedPrice) - minV) / range) * (h - pad * 2);
    const lastPt = pts[pts.length - 1];
    forecastSvg = `
      <line x1="${lastPt.x.toFixed(1)}" y1="${lastPt.y.toFixed(1)}" x2="${fx.toFixed(1)}" y2="${fy.toFixed(1)}"
            stroke="#fbbf24" stroke-width="2.5" stroke-dasharray="6,4" />
      <circle cx="${fx.toFixed(1)}" cy="${fy.toFixed(1)}" r="5.5" fill="#fbbf24" stroke="#1c1917" stroke-width="1.5">
        <title>Predicted Modal Price (Not Guaranteed): ₹${predictedPrice}</title>
      </circle>
      <text x="${fx.toFixed(1)}" y="${h - 12}" text-anchor="middle" font-size="10" fill="#fde68a" font-weight="700">Predicted</text>
    `;
  }

  const polyline = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = `${pts[0].x},${h - pad} ${polyline} ${pts[pts.length - 1].x},${h - pad}`;
  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");
  const observedLabel = isKn
    ? (isDemoData ? "ದಾಖಲಾದ ಐತಿಹಾಸಿಕ ಬೆಲೆ (ಡೆಮೊ ಮಾದರಿ)" : "ದಾಖಲಾದ ಲೈವ್ ಬೆಲೆ (AGMARKNET / data.gov.in)")
    : (isDemoData ? "Observed Historical Price (Demo Sample)" : "Observed Live Price (AGMARKNET / data.gov.in)");
  const predictedLegend = isKn ? "ಅಂದಾಜು ಬೆಲೆ (ಖಚಿತವಲ್ಲದ ಮುನ್ಸೂಚನೆ)" : "Predicted Price Estimate (Not Guaranteed)";

  containerEl.innerHTML = `
    <div style="display:flex; gap:14px; flex-wrap:wrap; font-size:0.78rem; color:var(--muted); margin-bottom:6px;">
      <span><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#4ade80;margin-right:4px;"></span>${observedLabel}</span>
      ${hasForecast ? `<span><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#fbbf24;margin-right:4px;"></span>${predictedLegend}</span>` : ""}
    </div>
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;">
      <defs>
        <linearGradient id="agriGrad" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stop-color="#16a34a" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#16a34a" stop-opacity="0.02"/>
        </linearGradient>
      </defs>
      <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="rgba(148,163,184,0.35)"/>
      <polygon points="${area}" fill="url(#agriGrad)"/>
      <polyline points="${polyline}" fill="none" stroke="#4ade80" stroke-width="3" stroke-linecap="round"/>
      ${pts
        .map(
          (p) => `
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4.5" fill="#4ade80" stroke="#052e16" stroke-width="1.5">
          <title>${p.label} (${escapeHtml(p.mandi)}): Modal ₹${p.val}${p.minP ? ` (Min ₹${p.minP} - Max ₹${p.maxP})` : ""}</title>
        </circle>
        <text x="${p.x.toFixed(1)}" y="${h - 12}" text-anchor="middle" font-size="10" fill="#cbd5e1">${p.label}</text>
      `
        )
        .join("")}
      ${forecastSvg}
      <text x="${pad}" y="16" font-size="11" fill="#86efac" font-weight="700">Max: ₹${Math.round(maxV)}</text>
      <text x="${pad + 110}" y="16" font-size="11" fill="#cbd5e1">Min: ₹${Math.round(minV)}</text>
    </svg>
  `;
}

function renderMandiBars(containerEl, mandis) {
  if (!containerEl) return;
  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");
  if (!mandis || mandis.length === 0) {
    containerEl.innerHTML = `<p style='color:var(--muted)'>${isKn ? "ಆಯ್ಕೆಮಾಡಿದ ಫಿಲ್ಟರ್‌ಗಳಿಗೆ ಯಾವುದೇ ಮಂಡಿ ಹೋಲಿಕೆ ಲಭ್ಯವಿಲ್ಲ." : "No mandi comparisons available for the selected filters."}</p>`;
    return;
  }
  const top = Math.max(...mandis.map((m) => m.avg_modal), 1);
  containerEl.innerHTML = mandis
    .map((m) => {
      const pct = Math.max(12, Math.round((m.avg_modal / top) * 100));
      const locLabel = [m.district, m.state].filter(Boolean).join(", ");
      const unitTxt = isKn ? "ಕ್ವಿಂಟಾಲ್" : "qtl";
      const minLbl = isKn ? "ಕನಿಷ್ಠ" : "Min";
      const maxLbl = isKn ? "ಗರಿಷ್ಠ" : "Max";
      const dateLbl = isKn ? "ದಿನಾಂಕ" : "Date";
      const badgeLbl = isKn ? (m.is_demo ? "ಡೆಮೊ ದತ್ತಾಂಶ" : "ಲೈವ್ ದತ್ತಾಂಶ") : (m.is_demo ? "DEMO DATA" : "LIVE DATA");
      return `
      <div style="margin-bottom:10px;">
        <div style="display:flex;justify-content:space-between;font-size:0.86rem;font-weight:600;color:var(--text);">
          <span>${escapeHtml(m.mandi_name)}${locLabel ? ` (${escapeHtml(locLabel)})` : ""}</span>
          <span style="color:#86efac;">${formatINR(m.avg_modal)} / ${unitTxt}</span>
        </div>
        <div style="font-size:0.74rem;color:var(--muted);margin-top:2px;">
          ${minLbl} ${formatINR(m.avg_min)} • ${maxLbl} ${formatINR(m.avg_max)} • ${dateLbl}: ${escapeHtml(m.price_date || "")} • ${badgeLbl}
        </div>
        <div style="background:rgba(255,255,255,0.12);border-radius:999px;height:10px;margin-top:4px;overflow:hidden;">
          <div style="width:${pct}%;height:100%;background:linear-gradient(90deg,#16a34a,#4ade80);"></div>
        </div>
      </div>`;
    })
    .join("");
}

function renderMarketRecordsTable(containerEl, rows, liveUnavailable = false) {
  if (!containerEl) return;
  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");
  if (!rows || rows.length === 0) {
    if (isKn) {
      containerEl.innerHTML = liveUnavailable
        ? "<p style='color:#fde68a;margin:0;'>ಪರಿಶೀಲಿಸಿದ ಲೈವ್ AGMARKNET ದಾಖಲೆಗಳು ಇನ್ನೂ ಲಭ್ಯವಿಲ್ಲ. ಡೆಮೊ ಮೋಡ್‌ಗೆ ಬದಲಾಯಿಸಿ ಅಥವಾ ನಿರ್ವಾಹಕರ ಮೂಲಕ ಸಿಂಕ್ ಮಾಡಿ.</p>"
        : "<p style='color:var(--muted);margin:0;'>ಈ ಫಿಲ್ಟರ್‌ಗಳಿಗೆ ಹೊಂದಾಣಿಕೆಯಾಗುವ ಮಾರುಕಟ್ಟೆ ಬೆಲೆ ದಾಖಲೆಗಳಿಲ್ಲ.</p>";
      return;
    }
    containerEl.innerHTML = liveUnavailable
      ? "<p style='color:#fde68a;margin:0;'>No verified live AGMARKNET records available yet. Configure <code>DATA_GOV_IN_API_KEY</code> and run Market Sync, or switch to Demo Mode.</p>"
      : "<p style='color:var(--muted);margin:0;'>No observed market price records match these filters.</p>";
    return;
  }
  const col = (key, fb) => (isKn ? _i.t(key) : fb);
  containerEl.innerHTML = `
    <div class="table-wrap" style="max-height:280px; overflow:auto;">
      <table>
        <thead>
          <tr>
            <th>${col("intel.th_crop_var", "Crop / Variety")}</th>
            <th>${col("intel.th_grade", "Grade")}</th>
            <th>${col("intel.th_mandi", "Market (Mandi)")}</th>
            <th>${col("intel.th_dist_state", "District / State")}</th>
            <th>${col("intel.th_minmax", "Min–Max (₹/qtl)")}</th>
            <th>${col("intel.th_modal", "Modal Rate")}</th>
            <th>${col("intel.th_arrivals", "Arrivals")}</th>
            <th>${col("intel.th_date_src", "Date & Source")}</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td><strong>${escapeHtml(isKn ? _i.tCrop(r.crop_name) : r.crop_name)}</strong><br><small style="color:var(--muted);">${escapeHtml(r.variety || "FAQ")}</small></td>
              <td>${escapeHtml(r.grade || "FAQ")}</td>
              <td>${escapeHtml(r.mandi_name)}</td>
              <td>${escapeHtml([r.district, r.state].filter(Boolean).join(", ") || "—")}</td>
              <td>${formatINR(r.min_price)} – ${formatINR(r.max_price)}</td>
              <td><strong style="color:#86efac;">${formatINR(r.modal_price)}</strong></td>
              <td>${r.arrival_tonnes !== null && r.arrival_tonnes !== undefined ? `${escapeHtml(r.arrival_tonnes)} ${isKn ? "ಟನ್" : "T"}` : col("intel.not_reported", "Not reported")}</td>
              <td>
                <div>${escapeHtml(r.price_date)}</div>
                <span class="pill ${r.is_demo ? "pill-amber" : "pill-green"}" style="font-size:0.68rem;">${isKn ? (r.is_demo ? "ಡೆಮೊ ದತ್ತಾಂಶ" : "ಲೈವ್ ದತ್ತಾಂಶ") : (r.is_demo ? "DEMO DATA" : "LIVE DATA")}</span>
                <small style="display:block;color:var(--muted);">${escapeHtml(r.source)}</small>
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function populateFilterSelect(selectEl, values, allLabel, preserveCurrent = true) {
  if (!selectEl) return;
  const prev = preserveCurrent ? selectEl.value : "";
  const opts = [`<option value="">${escapeHtml(allLabel)}</option>`].concat(
    (values || []).map((v) => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`)
  );
  selectEl.innerHTML = opts.join("");
  if (prev && (values || []).includes(prev)) {
    selectEl.value = prev;
  }
}

function renderDemandRecommendations(containerEl, data, onSelectCrop = null) {
  if (!containerEl || !data) return;
  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");
  const df = data.demand_forecast || {};
  const rec = data.recommendations || {};
  const outlook = data.forward_outlook || [];
  const topCrops = rec.top_demand_crops || [];

  const demandBadge = df.demand_score >= 75 ? "pill-green" : df.demand_score >= 58 ? "pill-amber" : "pill-gray";
  const demLevelTxt = isKn ? _i.tDemand(df.demand_level || "Steady") : (df.demand_level || "Steady");

  containerEl.innerHTML = `
    <div class="grid grid-2" style="align-items:start; margin-top:16px;">
      <div class="card" style="box-shadow:none;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0;">${isKn ? "ಬೇಡಿಕೆ ಮುನ್ಸೂಚನೆ ಮತ್ತು ಮಾರುಕಟ್ಟೆ ಶಿಫಾರಸು" : "Demand Forecast &amp; Market Recommendation"}</h3>
          <span class="pill ${demandBadge}">${escapeHtml(demLevelTxt)} • ${df.demand_score || 60}/100</span>
        </div>
        <div class="alert-banner alert-success" style="margin-top:12px;">
          <strong>${isKn ? "ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:" : "Recommended Action:"}</strong> ${escapeHtml(rec.timing_action || "")}<br>
          <span style="font-size:0.88rem;">${escapeHtml(rec.timing_reason || "")}</span>
        </div>
        <div style="display:flex; gap:14px; flex-wrap:wrap; font-size:0.88rem; color:var(--muted);">
          <span>${isKn ? "7-ದಿನಗಳ ಬೇಡಿಕೆ:" : "7-Day Demand:"} <strong style="color:var(--text);">${df.forecasted_7d_demand_tonnes || 0} ${isKn ? "ಟನ್" : "Tonnes"}</strong></span>
          <span>${isKn ? "ನೇರ ಬಿಡ್ ಆಸಕ್ತಿ:" : "Live Bid Interest:"} <strong style="color:var(--text);">${df.bids_per_lot || 0} ${isKn ? "ಬಿಡ್/ಲಾಟ್" : "bids/lot"}</strong></span>
          <span>${isKn ? "ಸೂಚಿತ ಮೀಸಲು ಬೆಲೆ:" : "Suggested Reserve:"} <strong style="color:var(--emerald);">${rec.recommended_reserve_price ? formatINR(rec.recommended_reserve_price) : "—"}${isKn ? "/ಕ್ವಿಂಟಾಲ್" : "/qtl"}</strong></span>
        </div>
        <div class="table-wrap" style="margin-top:12px;">
          <table>
            <thead><tr><th>${isKn ? "ಅವಧಿ" : "Horizon"}</th><th>${isKn ? "ಅಂದಾಜು ಬೆಲೆ" : "Projected Price"}</th><th>${isKn ? "ಶ್ರೇಣಿ (ಕನಿಷ್ಠ–ಗರಿಷ್ಠ)" : "Interval (Low–High)"}</th></tr></thead>
            <tbody>
              ${outlook.length ? outlook.map((o) => `<tr><td>${escapeHtml(o.horizon)}</td><td><strong>${formatINR(o.projected_modal_price)}</strong></td><td>${o.low ? `${formatINR(o.low)} – ${formatINR(o.high)}` : "—"}</td></tr>`).join("") : `<tr><td colspan='3' style='color:var(--muted);'>${isKn ? "ಅವಧಿ ಕೋಷ್ಟಕಕ್ಕಾಗಿ ಸಾಕಷ್ಟು ಐತಿಹಾಸಿಕ ದಾಖಲೆಗಳಿಲ್ಲ." : "Insufficient historical records for horizon table."}</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card" style="box-shadow:none;">
        <h3 style="margin-top:0;">${isKn ? "ಪ್ರಸ್ತುತ ಹೆಚ್ಚಿನ ಬೇಡಿಕೆಯ ಬೆಳೆಗಳು" : "High-Demand Crops Right Now"}</h3>
        <p style="color:var(--muted); font-size:0.86rem; margin-top:0;">${isKn ? "ಮಂಡಿ ಆವಕ, ಬೆಲೆ ಪ್ರವೃತ್ತಿ ಮತ್ತು ನೇರ ಖರೀದಿದಾರರ ಬಿಡ್ ಚಟುವಟಿಕೆಯ ಆಧಾರದ ಮೇಲೆ ಶ್ರೇಣೀಕರಿಸಲಾಗಿದೆ." : "Ranked by Agmarknet arrival absorption, price trend &amp; live buyer bidding activity."}</p>
        <div class="grid" style="gap:10px;">
          ${topCrops.map((c) => `
            <div style="border:1px solid var(--border); border-radius:10px; padding:10px 12px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <div>
                <strong>${escapeHtml(isKn ? _i.tCrop(c.crop_name) : c.crop_name)}</strong>
                <div style="font-size:0.82rem; color:var(--muted);">${isKn ? "ಅಂದಾಜು:" : "Forecast:"} ${c.predicted_modal_price ? formatINR(c.predicted_modal_price) : "—"}${isKn ? "/ಕ್ವಿಂ" : "/qtl"} • ${c.forecasted_7d_demand_tonnes}${isKn ? "ಟನ್/ವಾರ" : "T/wk"}</div>
              </div>
              <div style="display:flex; gap:6px; align-items:center;">
                <span class="pill ${c.demand_score >= 75 ? 'pill-green' : 'pill-amber'}">${c.demand_score}/100</span>
                ${onSelectCrop ? `<button type="button" class="btn btn-outline btn-sm" data-rec-crop="${escapeHtml(c.crop_name)}">${isKn ? "ನೋಡಿ" : "View"}</button>` : ""}
              </div>
            </div>
          `).join("")}
        </div>
      </div>
    </div>
  `;

  if (onSelectCrop) {
    containerEl.querySelectorAll("[data-rec-crop]").forEach((btn) => {
      btn.addEventListener("click", () => onSelectCrop(btn.getAttribute("data-rec-crop")));
    });
  }
}

function renderDemandForecastDashboard(containerEl, payload) {
  if (!containerEl || !payload) return;
  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");
  const sel = payload.selected_crop || {};
  const series = sel.demand_history_series || [];
  const crops = payload.crop_wise_demand || [];
  const high = payload.high_demand_crops || [];
  const low = payload.low_demand_crops || [];
  const locs = payload.location_trends || [];
  const dispCrop = isKn ? _i.tCrop(sel.crop_name || "") : (sel.crop_name || "");

  const maxDem = Math.max(1, ...series.map((s) => Number(s.estimated_demand_index_qtl || 0)));
  const barsHtml = series.length
    ? series.map((s) => {
        const pct = Math.max(10, Math.round((Number(s.estimated_demand_index_qtl || 0) / maxDem) * 100));
        return `
          <div style="flex:1; min-width:24px; display:flex; flex-direction:column; align-items:center; gap:4px;">
            <div title="${escapeHtml(s.date)}: Est. Demand ${s.estimated_demand_index_qtl} qtl (Arrivals ${s.arrival_tonnes}T)"
                 style="width:100%; height:${Math.round(pct * 1.1)}px; background:linear-gradient(180deg,#fbbf24,#d97706); border-radius:4px 4px 0 0;"></div>
            <span style="font-size:0.68rem; color:var(--muted);">${escapeHtml(s.date.slice(5))}</span>
          </div>`;
      }).join("")
    : `<p style='color:var(--muted);'>${isKn ? "ಈ ಬೆಳೆಗೆ ಇನ್ನೂ ಐತಿಹಾಸಿಕ ಆವಕ/ಬೇಡಿಕೆ ಅಂಕಿಅಂಶಗಳು ದಾಖಲಾಗಿಲ್ಲ." : "No historical arrival/demand points recorded for this crop yet."}</p>`;

  containerEl.innerHTML = `
    <div class="card" style="margin-top:16px; border-color:rgba(251,191,36,0.38);">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <div>
          <span class="pill pill-amber">${isKn ? "ಸ್ವತಂತ್ರ ಬೇಡಿಕೆ ಮುನ್ಸೂಚನೆ ವಿಭಾಗ" : "INDEPENDENT DEMAND FORECASTING MODULE"}</span>
          <h3 style="margin:6px 0 2px;">${isKn ? `ಖರೀದಿದಾರರ ಬೇಡಿಕೆ ಮತ್ತು ಪೂರೈಕೆ ಸಮತೋಲನ — ${escapeHtml(dispCrop)}` : `Buyer Demand &amp; Supply-Balance Dashboard — ${escapeHtml(dispCrop)}`}</h3>
          <div style="font-size:0.82rem; color:var(--muted);">${escapeHtml(isKn ? (sel.limitations || sel.methodology_note || "") : (sel.methodology_note || ""))} ${isKn ? "ಮುನ್ಸೂಚನೆ ಅವಧಿ:" : "Forecast Period:"} <strong>${isKn ? "ಮುಂದಿನ 7 ರಿಂದ 30 ದಿನಗಳು" : escapeHtml(payload.forecast_period || "")}</strong></div>
        </div>
        <span class="pill ${sel.demand_score >= 70 ? "pill-green" : "pill-amber"}">${escapeHtml(isKn ? _i.tDemand(sel.demand_level || "") : (sel.demand_level || ""))} (${sel.demand_score || 0}/100)</span>
      </div>

      <div class="grid grid-4" style="margin-top:12px;">
        <div class="kpi-card"><div class="kpi-label">${isKn ? "ನಿರೀಕ್ಷಿತ 7-ದಿನಗಳ ಬೇಡಿಕೆ" : "Expected 7-Day Demand"}</div><div class="kpi-value" style="font-size:1.3rem;">${sel.expected_7d_demand_quintals || 0} ${isKn ? "ಕ್ವಿಂ" : "qtl"}</div></div>
        <div class="kpi-card"><div class="kpi-label">${isKn ? "ನಿರೀಕ್ಷಿತ 30-ದಿನಗಳ ಬೇಡಿಕೆ" : "Expected 30-Day Demand"}</div><div class="kpi-value" style="font-size:1.3rem;">${sel.expected_30d_demand_quintals || 0} ${isKn ? "ಕ್ವಿಂ" : "qtl"}</div></div>
        <div class="kpi-card"><div class="kpi-label">${isKn ? "ಖರೀದಿದಾರರ ಚಟುವಟಿಕೆ / ಹುಡುಕಾಟ" : "Buyer Activity / Searches"}</div><div class="kpi-value" style="font-size:1.25rem;">${sel.total_bids || 0} ${isKn ? "ಬಿಡ್" : "bids"} • ${sel.search_interest_hits || 0} ${isKn ? "ಹುಡುಕಾಟ" : "hits"}</div></div>
        <div class="kpi-card"><div class="kpi-label">${isKn ? "ಪೂರೈಕೆ-ಬೇಡಿಕೆ ಸಮತೋಲನ" : "Supply-Demand Balance"}</div><div class="kpi-value" style="font-size:0.95rem;">${escapeHtml(isKn ? _i.tDemand(sel.supply_demand_imbalance || "") : (sel.supply_demand_imbalance || ""))}</div></div>
      </div>

      <div class="grid grid-2" style="margin-top:14px; align-items:start;">
        <div class="card" style="box-shadow:none;">
          <h4 style="margin-top:0;">${isKn ? `ಐತಿಹಾಸಿಕ ಆವಕ ಮತ್ತು ಬೇಡಿಕೆ ಪ್ರವೃತ್ತಿ (${escapeHtml(dispCrop)})` : `Historical Arrival &amp; Demand Trend (${escapeHtml(dispCrop)})`}</h4>
          <div style="display:flex; align-items:flex-end; gap:6px; height:140px; padding-top:14px; border-bottom:1px solid var(--border);">${barsHtml}</div>
          <div style="margin-top:12px; display:flex; gap:14px; flex-wrap:wrap; font-size:0.82rem;">
            <div><strong style="color:#86efac;">${isKn ? "ಹೆಚ್ಚು ಬೇಡಿಕೆಯ ಬೆಳೆಗಳು:" : "High-Demand Crops:"}</strong> ${high.map((c) => `${escapeHtml(isKn ? _i.tCrop(c.crop_name) : c.crop_name)} (${c.demand_score})`).join(", ") || "—"}</div>
            <div><strong style="color:#fde68a;">${isKn ? "ಕಡಿಮೆ ಬೇಡಿಕೆಯ ಬೆಳೆಗಳು:" : "Lower-Demand Crops:"}</strong> ${low.slice(0, 4).map((c) => `${escapeHtml(isKn ? _i.tCrop(c.crop_name) : c.crop_name)} (${c.demand_score})`).join(", ") || "—"}</div>
          </div>
        </div>
        <div class="card" style="box-shadow:none;">
          <h4 style="margin-top:0;">${isKn ? "ಸ್ಥಳ ಮತ್ತು ಬೆಳೆ ಪ್ರಕಾರ ಬೇಡಿಕೆ ಪ್ರವೃತ್ತಿ" : "Demand Trends by Location &amp; Crop"}</h4>
          <div class="table-wrap" style="max-height:220px; overflow:auto;">
            <table>
              <thead><tr><th>${isKn ? "ಬೆಳೆ" : "Crop"}</th><th>${isKn ? "ಮಟ್ಟ" : "Level"}</th><th>${isKn ? "ಅಂಕ" : "Score"}</th><th>${isKn ? "7-ದಿನ ಅಂದಾಜು" : "7d Est."}</th><th>${isKn ? "ಸಮತೋಲನ" : "Balance"}</th></tr></thead>
              <tbody>
                ${crops.slice(0, 8).map((c) => `
                  <tr>
                    <td><strong>${escapeHtml(isKn ? _i.tCrop(c.crop_name) : c.crop_name)}</strong></td>
                    <td><span class="pill ${c.demand_score >= 70 ? "pill-green" : "pill-amber"}">${escapeHtml(isKn ? _i.tDemand(c.demand_level) : c.demand_level)}</span></td>
                    <td>${c.demand_score}/100</td>
                    <td>${c.expected_7d_demand_quintals} ${isKn ? "ಕ್ವಿಂ" : "qtl"}</td>
                    <td style="font-size:0.78rem;">${escapeHtml(isKn ? _i.tDemand(c.supply_demand_imbalance) : c.supply_demand_imbalance)}</td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>
          <div style="margin-top:10px; font-size:0.78rem; color:var(--muted);">
            <strong>${isKn ? "ಸಕ್ರಿಯ ಮಾರುಕಟ್ಟೆ ಸ್ಥಳಗಳು:" : "Top Active Locations:"}</strong> ${locs.slice(0, 5).map((l) => `${escapeHtml(l.location)} (${l.total_bids} ${isKn ? "ಬಿಡ್" : "bids"})`).join(" • ") || "—"}
          </div>
        </div>
      </div>
    </div>
  `;
}

function stopVoicePlayback() {
  if ("speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
    } catch (err) {
      console.warn("Unable to stop speech synthesis", err);
    }
  }
}

function speakOutLoud(text, speechCode = "en-IN") {
  if (!text || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = speechCode || "en-IN";
    window.speechSynthesis.speak(utter);
  } catch (err) {
    console.warn("TTS unavailable", err);
  }
}

function startVoiceCapture({ langCode = "en", languages = [], onStart, onResult, onError, onEnd }) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    showToast("Speech recognition is not supported in this browser; please type or use quick voice buttons.", "error");
    if (onError) onError(new Error("SpeechRecognition unsupported"));
    return null;
  }
  const selected = (languages || []).find((l) => l.code === langCode);
  const rec = new SpeechRecognition();
  rec.lang = selected ? selected.speech_code : "en-IN";
  rec.interimResults = false;
  if (onStart) onStart();
  rec.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    if (onResult) onResult(transcript);
  };
  rec.onerror = (err) => {
    showToast("Could not capture voice input. Try typing or check mic permissions.", "error");
    if (onError) onError(err);
  };
  rec.onend = () => {
    if (onEnd) onEnd();
  };
  rec.start();
  return rec;
}

/* Multilingual AI + Voice Assistant Widget */
function initAIAssistantWidget(prefix, languages, onAction = null) {
  const langSelect = document.getElementById(`${prefix}Lang`);
  const chatLog = document.getElementById(`${prefix}ChatLog`);
  const input = document.getElementById(`${prefix}Input`);
  const sendBtn = document.getElementById(`${prefix}SendBtn`);
  const micBtn = document.getElementById(`${prefix}MicBtn`);
  const stopSpeakBtn = document.getElementById(`${prefix}StopSpeakBtn`);
  const speakToggle = document.getElementById(`${prefix}SpeakToggle`);
  if (!langSelect || !chatLog || !input || !sendBtn) return;

  function appendMsg(text, who) {
    const div = document.createElement("div");
    div.className = `chat-msg ${who}`;
    div.textContent = text;
    chatLog.appendChild(div);
    chatLog.scrollTop = chatLog.scrollHeight;
  }

  function speakText(text, speechCode) {
    if (!speakToggle || !speakToggle.checked) return;
    speakOutLoud(text, speechCode);
  }

  if (stopSpeakBtn) {
    stopSpeakBtn.addEventListener("click", () => {
      stopVoicePlayback();
      showToast("Speaker stopped.", "info");
    });
  }

  if (speakToggle) {
    speakToggle.addEventListener("change", () => {
      if (!speakToggle.checked) {
        stopVoicePlayback();
      }
    });
  }

  async function askAI(msgText, silent = false, actionHint = "") {
    const lang = langSelect.value || "en";
    const activeModeEl = document.getElementById("intelMode") || document.getElementById("bIntelMode");
    const dataMode = activeModeEl ? activeModeEl.value : "auto";
    if (msgText) appendMsg(msgText, "user");
    try {
      const data = await apiFetch("/api/ai/chat/", {
        method: "POST",
        body: { message: msgText, language: lang, action: actionHint, mode: dataMode },
      });

      const wrap = document.createElement("div");
      wrap.className = "chat-msg bot";
      wrap.style.maxWidth = "95%";

      let html = `<div style="white-space:pre-line;">${escapeHtml(data.reply)}</div>`;

      if (data.service_notice) {
        html += `<div style="font-size:0.78rem; color:#fde68a; margin-top:6px;">${escapeHtml(data.service_notice)}</div>`;
      }

      if (Array.isArray(data.price_comparison) && data.price_comparison.length) {
        const cards = data.price_comparison.map((m, i) => `
          <div style="border:1px solid ${i === 0 ? "var(--emerald)" : "var(--border)"}; border-radius:8px; padding:8px 10px; background:rgba(8,22,14,0.65); min-width:160px; flex:1 1 160px;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:4px;">
              <strong style="font-size:0.86rem;">${escapeHtml(m.mandi_name)}</strong>
              ${i === 0 ? `<span class="pill pill-green" style="font-size:0.68rem;">Top Rate</span>` : ""}
            </div>
            <div style="font-size:1.02rem; font-weight:800; color:#86efac; margin:4px 0;">${formatINR(m.modal_price)}/qtl</div>
            <div style="font-size:0.74rem; color:var(--muted);">Min ${formatINR(m.min_price)} • Max ${formatINR(m.max_price)}<br>${m.district ? `District: ${escapeHtml(m.district)}<br>` : ""}Date: ${escapeHtml(m.price_date)} • <span style="color:${m.is_demo ? "#fde68a" : "#86efac"};font-weight:700;">${m.is_demo ? "DEMO DATA" : "LIVE DATA"}</span></div>
          </div>`).join("");
        html += `<div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:10px;">${cards}</div>`;
      }

      if (data.forecast_card) {
        const fc = data.forecast_card;
        html += `
          <div style="border:1px solid rgba(251,191,36,0.45); border-radius:8px; padding:8px 10px; margin-top:10px; background:rgba(30,24,10,0.45); font-size:0.82rem;">
            <strong>ML Forecast (${escapeHtml(fc.horizon)}):</strong> ${escapeHtml(fc.trend)} • Est. <strong>${formatINR(fc.predicted_price)}/qtl</strong>
            (Range ${formatINR(fc.low)} – ${formatINR(fc.high)}) • Validation Accuracy: <strong>${fc.confidence_pct ? `${fc.confidence_pct}%` : "N/A"}</strong>
          </div>`;
      }

      const chartId = `aiChatChart-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
      const hasChart = Array.isArray(data.historical_series) && data.historical_series.length > 0 && ((data.price_comparison && data.price_comparison.length) || data.forecast_card);
      if (hasChart) {
        html += `<div id="${chartId}" style="margin-top:10px;"></div>`;
      }

      if (data.data_source && ((data.price_comparison && data.price_comparison.length) || data.forecast_card)) {
        const upd = data.last_updated ? new Date(data.last_updated).toLocaleString() : "";
        html += `<div style="font-size:0.72rem; color:var(--muted); margin-top:8px;">Source [${escapeHtml(data.data_mode_label || (data.is_demo_data ? "DEMO DATA" : "LIVE DATA"))}]: ${escapeHtml(data.data_source)}${upd ? ` • Updated: ${escapeHtml(upd)}` : ""}</div>`;
      }

      wrap.innerHTML = html;
      chatLog.appendChild(wrap);
      if (hasChart) {
        renderMarketChart(
          document.getElementById(chartId),
          data.historical_series,
          data.forecast_card ? data.forecast_card.predicted_price : null,
          Boolean(data.is_demo_data)
        );
      }
      chatLog.scrollTop = chatLog.scrollHeight;

      if (!silent) {
        speakText(data.reply, data.language?.speech_code);
      }
      if (onAction && data.ui_action) {
        onAction(data);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  sendBtn.addEventListener("click", () => {
    const val = input.value.trim();
    if (!val) return;
    input.value = "";
    askAI(val);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      sendBtn.click();
    }
  });

  document.querySelectorAll(`[data-ai-prompt-${prefix}]`).forEach((btn) => {
    btn.addEventListener("click", () => {
      askAI(btn.getAttribute(`data-ai-prompt-${prefix}`));
    });
  });

  if (micBtn) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      micBtn.title = "Browser speech input unsupported; type your query.";
    }
    micBtn.addEventListener("click", () => {
      startVoiceCapture({
        langCode: langSelect.value,
        languages,
        onStart: () => {
          micBtn.textContent = "Listening...";
        },
        onResult: (transcript) => {
          input.value = transcript;
          askAI(transcript);
        },
        onEnd: () => {
          micBtn.textContent = "Voice Mic";
        },
      });
    });
  }

  // Initial localized greeting (silent on page load until user interacts)
  askAI("", true);
}

/* Helper to generate a clean test payment screenshot PNG in-browser for quick hackathon demos */
function generateDemoReceiptPngFile(utrText, amountText) {
  return new Promise((resolve) => {
    const canvas = document.createElement("canvas");
    canvas.width = 520;
    canvas.height = 300;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#f0fdf4";
    ctx.fillRect(0, 0, 520, 300);
    ctx.strokeStyle = "#15803d";
    ctx.lineWidth = 4;
    ctx.strokeRect(10, 10, 500, 280);
    ctx.fillStyle = "#14532d";
    ctx.font = "bold 22px sans-serif";
    ctx.fillText("UPI PAYMENT SUCCESSFUL", 30, 55);
    ctx.fillStyle = "#152218";
    ctx.font = "16px sans-serif";
    ctx.fillText(`Amount Paid: ${amountText}`, 30, 110);
    ctx.fillText(`UTR Reference: ${utrText}`, 30, 150);
    ctx.fillText("Paid To: AI-KrishiSeva Direct Escrow", 30, 190);
    ctx.fillText(`Timestamp: ${new Date().toLocaleString()}`, 30, 230);
    canvas.toBlob((blob) => {
      resolve(new File([blob], `payment_${utrText}.png`, { type: "image/png" }));
    }, "image/png");
  });
}

function scrollPageToTop() {
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openFooterPolicyModal(kind) {
  const modal = document.getElementById("footerPolicyModal");
  const titleEl = document.getElementById("footerPolicyTitle");
  const bodyEl = document.getElementById("footerPolicyBody");
  if (!modal || !titleEl || !bodyEl) return;

  const _i = window.KrishiI18n || null;
  const isKn = Boolean(_i && _i.getSiteLang() === "kn");

  const contentMap = isKn
    ? {
        privacy: {
          title: "ಗೌಪ್ಯತಾ ನೀತಿ — AI-KrishiSeva",
          html:
            "<p><strong>ಆಧಾರ್ KYC ಗೌಪ್ಯತೆ:</strong> 12-ಅಂಕಿಯ ಆಧಾರ್ ಸಂಖ್ಯೆಯನ್ನು ಸರ್ವರ್‌ನಲ್ಲಿ SHA-256 ಹ್ಯಾಶ್ ಮಾಡಿ ಸಂಗ್ರಹಿಸಲಾಗುತ್ತದೆ; ಸಂಪೂರ್ಣ ಸಂಖ್ಯೆಯನ್ನು ಎಂದಿಗೂ ತೋರಿಸಲಾಗುವುದಿಲ್ಲ (ಕೇವಲ <code>XXXX-XXXX-1234</code> ರೂಪದಲ್ಲಿ ಪ್ರದರ್ಶಿಸಲಾಗುತ್ತದೆ).</p>" +
            "<p><strong>ಪಾವತಿ ಪುರಾವೆ ಮತ್ತು ದೃಢೀಕರಣ:</strong> ಖರೀದಿದಾರರ ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಶಾಟ್‌ಗಳು ಮತ್ತು UTR ಉಲ್ಲೇಖಗಳು ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ನಿರ್ವಾಹಕರು ಹಾಗೂ ಸಂಬಂಧಿತ ರೈತ ಮತ್ತು ಖರೀದಿದಾರರಿಗೆ ಮಾತ್ರ ಲಭ್ಯವಿರುತ್ತವೆ.</p>",
        },
        terms: {
          title: "ನಿಯಮಗಳು ಮತ್ತು ಷರತ್ತುಗಳು — AI-KrishiSeva",
          html:
            "<p><strong>ಪಾತ್ರ-ಆಧಾರಿತ ವ್ಯಾಪಾರ:</strong> ರೈತರು ಶೂನ್ಯ ಶುಲ್ಕದಲ್ಲಿ ಬೆಳೆಗಳನ್ನು ಪಟ್ಟಿ ಮಾಡಬಹುದು, ಸ್ಪರ್ಧಾತ್ಮಕ ಬಿಡ್‌ಗಳನ್ನು ಪರಿಶೀಲಿಸಬಹುದು ಮತ್ತು ಉತ್ತಮ ದರವನ್ನು ಒಪ್ಪಿಕೊಳ್ಳಬಹುದು.</p>" +
            "<p><strong>ಗುಣಮಟ್ಟ ಶ್ರೇಣಿಗಳು ಮತ್ತು ಬಹುಮಾನ:</strong> ಶ್ರೇಣಿ A/B/C ರೈತ ಘೋಷಿತ ವರ್ಗೀಕರಣಗಳಾಗಿವೆ (ಅಧಿಕೃತ AGMARK ಪ್ರಮಾಣಪತ್ರವಲ್ಲ). ಲಾಯಲ್ಟಿ ಪಾಯಿಂಟ್‌ಗಳು ಕೃಷಿ ಉಪಕರಣ ರಿಯಾಯಿತಿಗೆ ಮಾತ್ರ ಬಳಸಬಹುದಾದ ನಗದು ರಹಿತ ಬಹುಮಾನಗಳಾಗಿವೆ.</p>",
        },
        disclaimer: {
          title: "ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಮತ್ತು ದತ್ತಾಂಶ ಹಕ್ಕು ನಿರಾಕರಣೆ",
          html:
            "<p><strong>ಮಾರುಕಟ್ಟೆ ದತ್ತಾಂಶ ಮತ್ತು ML ಮುನ್ಸೂಚನೆ:</strong> ಲಭ್ಯವಿದ್ದಾಗ ಅಧಿಕೃತ AGMARKNET / data.gov.in ದತ್ತಾಂಶ ಮತ್ತು ಪ್ರತ್ಯೇಕವಾಗಿ ಗುರುತಿಸಲಾದ ಡೆಮೊ ಮಾದರಿಗಳನ್ನು ಬಳಸಲಾಗುತ್ತದೆ. ಭವಿಷ್ಯದ ಮಂಡಿ ಬೆಲೆಗಳು ಖಚಿತವಲ್ಲ.</p>" +
            "<p><strong>ಪಾವತಿ ಮತ್ತು ಸಹಾಯವಾಣಿ:</strong> ಸಂಪರ್ಕ ವಿವರಗಳು (<code>krishiseva012@gmail.com</code>, <code>1800123465</code>) ಯೋಜನೆಯ ಸಹಾಯ ಚಾನೆಲ್‌ಗಳಾಗಿವೆ.</p>",
        },
      }
    : {
        privacy: {
          title: "Privacy Policy — AI-KrishiSeva",
          html:
            "<p><strong>Aadhaar KYC Privacy:</strong> 12-digit Aadhaar inputs are keyed-SHA256 hashed on the server and never stored or displayed in plaintext (only masked format <code>XXXX-XXXX-1234</code> is shown).</p>" +
            "<p><strong>Payment Proofs &amp; Authorization:</strong> Buyer payment screenshots and UTR references are accessible strictly to Platform Administrators and the deal's buyer and farmer. Buyer search trend logging is stored purely as aggregated keyword counters without user identifiers.</p>",
        },
        terms: {
          title: "Terms &amp; Conditions — AI-KrishiSeva",
          html:
            "<p><strong>Role-Separated Trading:</strong> Farmers may list crops with zero listing fee, review competing buyer bids, and accept offers. Buyers submit authentic UTR numbers and payment screenshots subject to Admin verification.</p>" +
            "<p><strong>Quality Grades &amp; Rewards:</strong> Listed Grade A/B/C tiers are seller-declared platform classifications (not official AGMARK certification). Loyalty points are non-cash rewards redeemable solely for Equipment Marketplace discounts.</p>",
        },
        disclaimer: {
          title: "Platform &amp; Data Disclaimer",
          html:
            "<p><strong>Market Data &amp; ML Forecasts:</strong> Historical prices combine official AGMARKNET / data.gov.in / e-NAM references (when configured) and clearly marked demonstration sample series. Price and demand forecasts are analytical estimates and do not guarantee future mandi rates.</p>" +
            "<p><strong>Payments &amp; Support Contact:</strong> Wallet top-ups marked Sandbox operate strictly in demonstration mode. Support details (<code>krishiseva012@gmail.com</code>, <code>1800123465</code>) are project-supplied contact channels and not an external government helpline.</p>",
        },
      };

  const entry = contentMap[kind] || contentMap.disclaimer;
  titleEl.innerHTML = entry.title;
  bodyEl.innerHTML = entry.html;
  modal.classList.add("open");
}

function activateDashboardTabFromHash() {
  const hash = (window.location.hash || "").slice(1);
  if (!hash) return;
  const tabBtn = document.querySelector(`.tab-btn[data-tab="${hash}"]`);
  if (tabBtn) {
    tabBtn.click();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

window.addEventListener("DOMContentLoaded", activateDashboardTabFromHash);
window.addEventListener("hashchange", activateDashboardTabFromHash);

function getDefaultCropImageUrl() {
  return document.body?.dataset?.defaultCropImg || "/static/img/krishiseva_logo.jpg";
}

function getCropGradeFallbackUrl(cropName, qualityGrade) {
  const base = document.body?.dataset?.cropsStaticUrl || "/static/images/crops/";
  const cleanName = String(cropName || "Crop").trim().replace(/\s+/g, "_");
  const cleanGrade = String(qualityGrade || "A").trim().replace(/[^A-Za-z0-9]+/g, "").toUpperCase() || "A";
  return `${base}${encodeURIComponent(cleanName)}_Grade_${encodeURIComponent(cleanGrade)}.jpg`;
}

function handleCropImgError(imgEl) {
  if (!imgEl) return;
  const fallback = imgEl.dataset.fallbackSrc || getDefaultCropImageUrl();
  if (imgEl.dataset.fallbackApplied === "1") {
    imgEl.onerror = null;
    return;
  }
  imgEl.dataset.fallbackApplied = "1";
  imgEl.onerror = null;
  imgEl.classList.add("crop-thumb-placeholder");
  imgEl.src = fallback;
}

function renderCropImageTag(listing, className = "crop-thumb") {
  const defaultImg = listing?.default_image_url || getDefaultCropImageUrl();
  const primaryImg =
    listing?.display_image_url ||
    (listing?.grade_image_exists ? listing.grade_image_url : "") ||
    listing?.photo_url ||
    defaultImg;
  const isPlaceholder = Boolean(listing?.is_placeholder_image) || primaryImg === defaultImg;
  const classes = `${className}${isPlaceholder ? " crop-thumb-placeholder" : ""}`.trim();
  const alt = `${listing?.crop_name || "Crop"} Grade ${listing?.quality_grade || "A"}`;
  return `<img src="${escapeHtml(primaryImg)}" data-fallback-src="${escapeHtml(defaultImg)}" onerror="handleCropImgError(this)" class="${escapeHtml(classes)}" alt="${escapeHtml(alt)}" loading="lazy">`;
}
