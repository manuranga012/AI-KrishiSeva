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
      const items = data.notifications || [];
      if (!items.length) {
        listEl.innerHTML = "<p style='color:var(--muted);'>No notifications yet.</p>";
        return;
      }
      listEl.innerHTML = items
        .map((n) => `
          <div style="border:1px solid var(--border); border-radius:10px; padding:10px 12px; margin-bottom:8px; ${n.is_read ? 'opacity:0.75;' : 'border-color:var(--emerald);'}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <strong>${escapeHtml(n.title)}</strong>
              <span class="pill ${n.is_read ? 'pill-gray' : 'pill-green'}">${n.is_read ? 'Read' : 'New'}</span>
            </div>
            <div style="font-size:0.86rem; color:var(--muted); margin:4px 0;">${escapeHtml(n.message)}</div>
            <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.78rem; color:var(--muted);">
              <span>${new Date(n.created_at).toLocaleString()}</span>
              <div style="display:flex; gap:6px;">
                ${n.link_tab && onNavigateTab ? `<button type="button" class="btn btn-outline btn-sm" data-notif-tab="${escapeHtml(n.link_tab)}" data-notif-id="${n.id}">Open</button>` : ""}
                ${!n.is_read ? `<button type="button" class="btn btn-primary btn-sm" data-notif-read="${n.id}">Mark Read</button>` : ""}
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
      showToast("All notifications marked as read.", "success");
      await refresh();
    });
  }

  refresh();
  return { refresh };
}

/* SVG Line Chart for Market Intelligence */
function renderMarketChart(containerEl, series) {
  if (!containerEl) return;
  if (!series || series.length === 0) {
    containerEl.innerHTML = "<p style='color:var(--muted)'>No historical data available.</p>";
    return;
  }
  const w = 640;
  const h = 210;
  const pad = 36;
  const vals = series.map((s) => Number(s.modal_price));
  const minV = Math.min(...vals) * 0.95;
  const maxV = Math.max(...vals) * 1.05 || 100;
  const range = maxV - minV || 1;

  const pts = series.map((s, idx) => {
    const x = pad + (idx / Math.max(1, series.length - 1)) * (w - pad * 2);
    const y = h - pad - ((Number(s.modal_price) - minV) / range) * (h - pad * 2);
    return { x, y, label: s.date.slice(5), val: s.modal_price, mandi: s.mandi };
  });

  const polyline = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = `${pts[0].x},${h - pad} ${polyline} ${pts[pts.length - 1].x},${h - pad}`;

  containerEl.innerHTML = `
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
        <circle cx="${p.x}" cy="${p.y}" r="4.5" fill="#4ade80" stroke="#052e16" stroke-width="1.5">
          <title>${p.label} (${escapeHtml(p.mandi)}): ₹${p.val}</title>
        </circle>
        <text x="${p.x}" y="${h - 12}" text-anchor="middle" font-size="10" fill="#cbd5e1">${p.label}</text>
      `
        )
        .join("")}
      <text x="${pad}" y="16" font-size="11" fill="#86efac" font-weight="700">Max: ₹${Math.round(maxV)}</text>
      <text x="${pad + 110}" y="16" font-size="11" fill="#cbd5e1">Min: ₹${Math.round(minV)}</text>
    </svg>
  `;
}

function renderMandiBars(containerEl, mandis) {
  if (!containerEl) return;
  if (!mandis || mandis.length === 0) {
    containerEl.innerHTML = "<p style='color:var(--muted)'>No mandi comparisons available.</p>";
    return;
  }
  const top = Math.max(...mandis.map((m) => m.avg_modal), 1);
  containerEl.innerHTML = mandis
    .map((m) => {
      const pct = Math.max(12, Math.round((m.avg_modal / top) * 100));
      return `
      <div style="margin-bottom:10px;">
        <div style="display:flex;justify-content:space-between;font-size:0.86rem;font-weight:600;color:var(--text);">
          <span>${escapeHtml(m.mandi_name)} (${escapeHtml(m.state)})</span>
          <span style="color:#86efac;">${formatINR(m.avg_modal)} / qtl</span>
        </div>
        <div style="background:rgba(255,255,255,0.12);border-radius:999px;height:10px;margin-top:4px;overflow:hidden;">
          <div style="width:${pct}%;height:100%;background:linear-gradient(90deg,#16a34a,#4ade80);"></div>
        </div>
      </div>`;
    })
    .join("");
}

function renderDemandRecommendations(containerEl, data, onSelectCrop = null) {
  if (!containerEl || !data) return;
  const df = data.demand_forecast || {};
  const rec = data.recommendations || {};
  const outlook = data.forward_outlook || [];
  const topCrops = rec.top_demand_crops || [];

  const demandBadge = df.demand_score >= 75 ? "pill-green" : df.demand_score >= 58 ? "pill-amber" : "pill-gray";

  containerEl.innerHTML = `
    <div class="grid grid-2" style="align-items:start; margin-top:16px;">
      <div class="card" style="box-shadow:none;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <h3 style="margin:0;">Demand Forecast &amp; Market Recommendation</h3>
          <span class="pill ${demandBadge}">${escapeHtml(df.demand_level || "Steady")} • ${df.demand_score || 60}/100</span>
        </div>
        <div class="alert-banner alert-success" style="margin-top:12px;">
          <strong>Recommended Action:</strong> ${escapeHtml(rec.timing_action || "")}<br>
          <span style="font-size:0.88rem;">${escapeHtml(rec.timing_reason || "")}</span>
        </div>
        <div style="display:flex; gap:14px; flex-wrap:wrap; font-size:0.88rem; color:var(--muted);">
          <span>7-Day Demand: <strong style="color:var(--text);">${df.forecasted_7d_demand_tonnes || 0} Tonnes</strong></span>
          <span>Live Bid Interest: <strong style="color:var(--text);">${df.bids_per_lot || 0} bids/lot</strong></span>
          <span>Suggested Reserve: <strong style="color:var(--emerald);">${formatINR(rec.recommended_reserve_price)}/qtl</strong></span>
        </div>
        <div class="table-wrap" style="margin-top:12px;">
          <table>
            <thead><tr><th>Horizon</th><th>Projected Price</th><th>Projected Demand</th></tr></thead>
            <tbody>
              ${outlook.map((o) => `<tr><td>${escapeHtml(o.horizon)}</td><td><strong>${formatINR(o.projected_modal_price)}</strong></td><td>${o.projected_demand_tonnes} T</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card" style="box-shadow:none;">
        <h3 style="margin-top:0;">High-Demand Crops Right Now</h3>
        <p style="color:var(--muted); font-size:0.86rem; margin-top:0;">Ranked by Agmarknet arrival absorption, price trend &amp; live buyer bidding activity.</p>
        <div class="grid" style="gap:10px;">
          ${topCrops.map((c) => `
            <div style="border:1px solid var(--border); border-radius:10px; padding:10px 12px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <div>
                <strong>${escapeHtml(c.crop_name)}</strong>
                <div style="font-size:0.82rem; color:var(--muted);">Forecast: ${formatINR(c.predicted_modal_price)}/qtl • ${c.forecasted_7d_demand_tonnes}T/wk</div>
              </div>
              <div style="display:flex; gap:6px; align-items:center;">
                <span class="pill ${c.demand_score >= 75 ? 'pill-green' : 'pill-amber'}">${c.demand_score}/100</span>
                ${onSelectCrop ? `<button type="button" class="btn btn-outline btn-sm" data-rec-crop="${escapeHtml(c.crop_name)}">View</button>` : ""}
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
    if (msgText) appendMsg(msgText, "user");
    try {
      const data = await apiFetch("/api/ai/chat/", {
        method: "POST",
        body: { message: msgText, language: lang, action: actionHint },
      });
      appendMsg(data.reply, "bot");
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
