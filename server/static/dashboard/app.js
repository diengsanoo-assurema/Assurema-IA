(() => {
  "use strict";

  const REFRESH_MS = 8000;

  const settings = {
    get baseUrl() { return localStorage.getItem("assurema.baseUrl") || window.location.origin; },
    set baseUrl(v) { localStorage.setItem("assurema.baseUrl", v); },
    get apiKey() { return localStorage.getItem("assurema.apiKey") || ""; },
    set apiKey(v) { localStorage.setItem("assurema.apiKey", v); },
  };

  function api(path, options = {}) {
    const headers = Object.assign({}, options.headers);
    if (settings.apiKey) headers["X-API-Key"] = settings.apiKey;
    if (options.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    return fetch(settings.baseUrl.replace(/\/$/, "") + path, Object.assign({}, options, { headers }));
  }

  function escapeHtml(str) {
    return String(str ?? "").replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  function formatDate(iso) {
    if (!iso) return "—";
    try { return new Date(iso).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }); }
    catch { return iso; }
  }

  // ---------------------------------------------------------------- theme --
  const root = document.documentElement;
  function applyTheme(theme) {
    if (theme) root.setAttribute("data-theme", theme);
    else root.removeAttribute("data-theme");
  }
  applyTheme(localStorage.getItem("assurema.theme"));
  document.getElementById("theme-toggle").addEventListener("click", () => {
    const current = localStorage.getItem("assurema.theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const next = current === "dark" ? "light" : current === "light" ? null : (prefersDark ? "light" : "dark");
    if (next) localStorage.setItem("assurema.theme", next); else localStorage.removeItem("assurema.theme");
    applyTheme(next);
  });

  // ------------------------------------------------------------- settings --
  const dialog = document.getElementById("settings-dialog");
  document.getElementById("settings-btn").addEventListener("click", () => {
    document.getElementById("settings-base-url").value = settings.baseUrl;
    document.getElementById("settings-api-key").value = settings.apiKey;
    dialog.showModal();
  });
  document.getElementById("settings-dialog").querySelector("form").addEventListener("submit", () => {
    settings.baseUrl = document.getElementById("settings-base-url").value.trim() || window.location.origin;
    settings.apiKey = document.getElementById("settings-api-key").value.trim();
    refreshAll();
  });

  // --------------------------------------------------------------- health --
  async function refreshHealth() {
    const badge = document.getElementById("health-badge");
    try {
      const resp = await api("/health");
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      badge.textContent = `en ligne · ${data.store_backend}`;
      badge.className = "badge badge-good";
    } catch {
      badge.textContent = "hors ligne";
      badge.className = "badge badge-critical";
    }
  }

  // -------------------------------------------------------------- metrics --
  async function refreshMetrics() {
    try {
      const resp = await api("/metrics");
      if (!resp.ok) throw new Error();
      const m = await resp.json();
      document.getElementById("stat-messages").textContent = m.total_messages ?? "—";
      document.getElementById("stat-latency").textContent =
        m.avg_processing_time != null ? `${Math.round(m.avg_processing_time * 1000)} ms` : "—";
      document.getElementById("stat-conversations").textContent = m.active_conversations ?? "—";
      document.getElementById("stat-leads").textContent = m.leads_created ?? "—";
      document.getElementById("stat-tickets").textContent = m.tickets_created ?? "—";
    } catch { /* stat tiles stay at their last known value */ }
  }

  // ----------------------------------------------------------- bar charts --
  function renderBars(containerId, counts, colorFor) {
    const el = document.getElementById(containerId);
    const entries = Object.entries(counts).filter(([, n]) => n > 0);
    if (!entries.length) {
      el.innerHTML = '<div class="empty-row">Aucune donnée pour le moment.</div>';
      return;
    }
    const max = Math.max(...entries.map(([, n]) => n));
    el.innerHTML = entries.map(([label, count]) => `
      <div class="bar-row">
        <span class="bar-label">${escapeHtml(label)}</span>
        <span class="bar-track"><span class="bar-fill" style="width:${Math.max(4, (count / max) * 100)}%;background:${colorFor(label)}"></span></span>
        <span class="bar-count">${count}</span>
      </div>
    `).join("");
  }

  const LEAD_STATUS_LABELS = { new: "nouveau", qualified: "qualifié", won: "gagné", follow_up: "à relancer" };
  const LEAD_STATUS_COLOR = { new: "var(--text-muted)", qualified: "var(--series-1)", won: "var(--status-good)", follow_up: "var(--status-warning)" };
  const LEAD_STATUS_BADGE = { new: "badge-muted", qualified: "badge-info", won: "badge-good", follow_up: "badge-warning" };

  const TICKET_STATUS_LABELS = { open: "ouvert", escalated: "escaladé", resolved: "résolu" };
  const TICKET_STATUS_COLOR = { open: "var(--series-1)", escalated: "var(--status-critical)", resolved: "var(--status-good)" };
  const TICKET_STATUS_BADGE = { open: "badge-info", escalated: "badge-critical", resolved: "badge-good" };

  function badge(cls, label) {
    return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
  }

  // ---------------------------------------------------------------- leads --
  async function refreshLeads() {
    const banner = document.getElementById("leads-banner");
    const body = document.getElementById("leads-body");
    try {
      const resp = await api("/leads");
      if (resp.status === 401) {
        banner.textContent = "Clé API requise ou invalide pour consulter les leads — configurez-la dans Réglages.";
        banner.classList.remove("hidden");
        body.innerHTML = '<tr><td colspan="9" class="empty-row">Accès restreint.</td></tr>';
        renderBars("leads-bars", {}, () => "");
        return;
      }
      if (!resp.ok) throw new Error();
      banner.classList.add("hidden");
      const leads = await resp.json();

      const counts = {};
      for (const l of leads) counts[LEAD_STATUS_LABELS[l.status] || l.status] = (counts[LEAD_STATUS_LABELS[l.status] || l.status] || 0) + 1;
      renderBars("leads-bars", counts, (label) => {
        const key = Object.keys(LEAD_STATUS_LABELS).find((k) => LEAD_STATUS_LABELS[k] === label);
        return LEAD_STATUS_COLOR[key] || "var(--text-muted)";
      });

      body.innerHTML = leads.length ? leads.map((l) => `
        <tr>
          <td class="nowrap">${escapeHtml(l.email) || "—"}</td>
          <td class="nowrap">${escapeHtml(l.phone) || "—"}</td>
          <td class="wrap">${escapeHtml(l.budget) || "—"}</td>
          <td class="wrap">${escapeHtml(l.authority) || "—"}</td>
          <td class="wrap">${escapeHtml(l.need) || "—"}</td>
          <td class="wrap">${escapeHtml(l.timeline) || "—"}</td>
          <td class="nowrap">${Math.round((l.score || 0) * 100)}%</td>
          <td class="nowrap">${badge(LEAD_STATUS_BADGE[l.status] || "badge-muted", LEAD_STATUS_LABELS[l.status] || l.status)}</td>
          <td class="nowrap">${formatDate(l.created_at)}</td>
        </tr>
      `).join("") : '<tr><td colspan="9" class="empty-row">Aucun lead pour le moment.</td></tr>';
    } catch {
      body.innerHTML = '<tr><td colspan="9" class="empty-row">Impossible de charger les leads.</td></tr>';
    }
  }

  // -------------------------------------------------------------- tickets --
  async function refreshTickets() {
    const banner = document.getElementById("tickets-banner");
    const body = document.getElementById("tickets-body");
    try {
      const resp = await api("/tickets");
      if (resp.status === 401) {
        banner.textContent = "Clé API requise ou invalide pour consulter les tickets — configurez-la dans Réglages.";
        banner.classList.remove("hidden");
        body.innerHTML = '<tr><td colspan="7" class="empty-row">Accès restreint.</td></tr>';
        renderBars("tickets-bars", {}, () => "");
        return;
      }
      if (!resp.ok) throw new Error();
      banner.classList.add("hidden");
      const tickets = await resp.json();

      const counts = {};
      for (const t of tickets) counts[TICKET_STATUS_LABELS[t.status] || t.status] = (counts[TICKET_STATUS_LABELS[t.status] || t.status] || 0) + 1;
      renderBars("tickets-bars", counts, (label) => {
        const key = Object.keys(TICKET_STATUS_LABELS).find((k) => TICKET_STATUS_LABELS[k] === label);
        return TICKET_STATUS_COLOR[key] || "var(--text-muted)";
      });

      body.innerHTML = tickets.length ? tickets.map((t) => `
        <tr>
          <td class="nowrap">${escapeHtml(t.user_id)}</td>
          <td class="wrap">${escapeHtml(t.subject)}</td>
          <td class="nowrap">${escapeHtml(t.category) || "—"}</td>
          <td class="nowrap">${escapeHtml(t.priority)}</td>
          <td class="nowrap">${badge(TICKET_STATUS_BADGE[t.status] || "badge-muted", TICKET_STATUS_LABELS[t.status] || t.status)}</td>
          <td class="nowrap">${formatDate(t.created_at)}</td>
          <td class="nowrap">${formatDate(t.resolved_at)}</td>
        </tr>
      `).join("") : '<tr><td colspan="7" class="empty-row">Aucun ticket pour le moment.</td></tr>';
    } catch {
      body.innerHTML = '<tr><td colspan="7" class="empty-row">Impossible de charger les tickets.</td></tr>';
    }
  }

  // ------------------------------------------------------------ knowledge --
  async function refreshKnowledge() {
    const list = document.getElementById("knowledge-list");
    try {
      const resp = await api("/knowledge");
      if (!resp.ok) throw new Error();
      const articles = await resp.json();
      list.innerHTML = articles.length ? articles.map((a) => `
        <li>
          <div class="kb-item-title">${escapeHtml(a.title)}</div>
          <div class="kb-item-meta">${escapeHtml(a.category) || "général"} · ${(a.tags || []).map(escapeHtml).join(", ")}</div>
        </li>
      `).join("") : '<li class="empty-row">Aucun article.</li>';
    } catch {
      list.innerHTML = '<li class="empty-row">Impossible de charger la base de connaissances.</li>';
    }
  }

  document.getElementById("knowledge-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const banner = document.getElementById("kb-banner");
    const payload = {
      title: document.getElementById("kb-title").value.trim(),
      content: document.getElementById("kb-content").value.trim(),
      category: document.getElementById("kb-category").value.trim() || "général",
      tags: document.getElementById("kb-tags").value.split(",").map((t) => t.trim()).filter(Boolean),
    };
    try {
      const resp = await api("/knowledge", { method: "POST", body: JSON.stringify(payload) });
      if (resp.status === 401) {
        banner.textContent = "Clé API requise ou invalide — configurez-la dans Réglages.";
        banner.className = "inline-banner";
        return;
      }
      if (!resp.ok) throw new Error();
      banner.classList.add("hidden");
      e.target.reset();
      refreshKnowledge();
    } catch {
      banner.textContent = "Échec de l'ajout de l'article.";
      banner.className = "inline-banner";
    }
  });

  // ------------------------------------------------------------ chat test --
  const chatLog = document.getElementById("chat-log");
  function appendBubble(role, text) {
    const div = document.createElement("div");
    div.className = `chat-bubble ${role}`;
    div.textContent = text;
    chatLog.appendChild(div);
    chatLog.scrollTop = chatLog.scrollHeight;
  }

  let ws = null;
  function connectWs(userId) {
    if (ws) { try { ws.close(); } catch { /* noop */ } }
    let wsUrl;
    try {
      const base = new URL(settings.baseUrl);
      wsUrl = `${base.protocol === "https:" ? "wss:" : "ws:"}//${base.host}/ws/chat/${encodeURIComponent(userId)}`;
    } catch {
      ws = null;
      return;
    }
    ws = new WebSocket(wsUrl);
    ws.onopen = () => appendBubble("system", "Connecté (temps réel)");
    ws.onmessage = (evt) => {
      const data = JSON.parse(evt.data);
      if (data.error) { appendBubble("system", data.error); return; }
      appendBubble("agent", `${data.agent_name}: ${data.message}`);
    };
    ws.onclose = () => { ws = null; };
    ws.onerror = () => { ws = null; };
  }

  document.getElementById("chat-user-id").addEventListener("change", (e) => connectWs(e.target.value.trim()));
  document.getElementById("chat-reset").addEventListener("click", () => {
    const input = document.getElementById("chat-user-id");
    input.value = "dashboard-" + Math.random().toString(36).slice(2, 8);
    chatLog.innerHTML = "";
    connectWs(input.value);
  });

  document.getElementById("chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("chat-input");
    const message = input.value.trim();
    if (!message) return;
    const userId = document.getElementById("chat-user-id").value.trim() || "dashboard-test";
    const channel = document.getElementById("chat-channel").value;
    appendBubble("user", message);
    input.value = "";

    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ message, channel }));
      return;
    }
    try {
      const resp = await api("/chat", { method: "POST", body: JSON.stringify({ user_id: userId, message, channel }) });
      const data = await resp.json();
      if (!resp.ok) { appendBubble("system", data.detail || "Erreur"); return; }
      appendBubble("agent", `${data.agent_name}: ${data.message}`);
      refreshMetrics(); refreshLeads(); refreshTickets();
    } catch {
      appendBubble("system", "Impossible de contacter l'API.");
    }
  });

  // ------------------------------------------------------------- refresh --
  document.querySelectorAll("[data-refresh]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-refresh");
      if (target === "leads") refreshLeads();
      if (target === "tickets") refreshTickets();
      if (target === "knowledge") refreshKnowledge();
    });
  });

  function refreshAll() {
    refreshHealth();
    refreshMetrics();
    refreshLeads();
    refreshTickets();
    refreshKnowledge();
  }

  refreshAll();
  connectWs(document.getElementById("chat-user-id").value.trim());
  setInterval(refreshAll, REFRESH_MS);
})();
