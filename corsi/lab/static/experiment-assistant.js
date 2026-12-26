// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// Floating bee shortcut wired to the shared window.rsiAssistantStore.
// Visible on non-agent pages whenever the assistant is enabled; shares the same session with #/agent.
(() => {
  const rt = () => (typeof window !== "undefined" && window.rsiLabApp) || globalThis;
  const $ = (...args) => rt().$(...args);
  const api = (...args) => rt().api(...args);
  const post = (...args) => rt().post(...args);
  const toast = (...args) => rt().toast(...args);
  const assistantEnabled = () => rt().assistantEnabled();
  const assistantJobKey = (root) => rt().assistantJobKey(root);
  const currentRoute = () => rt().currentRoute();
  const runRoute = (name) => rt().runRoute(name);
  const bee = $("experimentBee");
  const dialog = $("experimentAssistant");
  const form = $("assistantForm");
  const prompt = $("assistantPrompt");
  const status = $("assistantStatus");
  const review = $("assistantReview");
  const feedback = $("assistantFeedback");
  const reviseButton = $("assistantRevise");
  const planButton = $("assistantPlan");
  const runButton = $("assistantRun");
  const openHomeLink = $("assistantOpenHome");
  const conversation = $("assistantConversation");
  const messagesList = $("assistantMessages");
  const anchorKey = "rsiLabExperimentBee";
  let position;
  let drag;
  let suppressPointerClick = false;
  let job;
  let timer;
  let pending = false;
  let activeRoot = "";
  let revision = 0;

  if (!bee || !dialog || !form || !prompt || !status) return;

  function store() {
    return typeof window !== "undefined" ? window.rsiAssistantStore : null;
  }

  function beeVisible() {
    const shared = store();
    if (shared && typeof shared.beeEnabled === "function") return shared.beeEnabled();
    return Boolean(assistantEnabled());
  }

  try {
    position = JSON.parse(rt().labStorage.getItem(anchorKey) || "null");
  } catch {
    position = null;
  }

  function moveBee(x, y) {
    const { width, height } = bee.getBoundingClientRect();
    const margin = 10;
    const left = Math.min(Math.max(x, margin), Math.max(margin, innerWidth - width - margin));
    const top = Math.min(Math.max(y, margin), Math.max(margin, innerHeight - height - margin));
    bee.style.left = left + "px";
    bee.style.top = top + "px";
    bee.style.right = "auto";
    bee.style.bottom = "auto";
    position = { left, top };
  }

  function updateRoute() {
    bee.hidden = !beeVisible() || currentRoute().page === "agent";
    if (bee.hidden && dialog.open) dialog.close();
    if (!bee.hidden && Number.isFinite(position?.left) && Number.isFinite(position?.top)) {
      moveBee(position.left, position.top);
    }
  }

  bee.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || drag) return;
    const bounds = bee.getBoundingClientRect();
    suppressPointerClick = false;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, left: bounds.left, top: bounds.top };
    bee.setPointerCapture(event.pointerId);
  });

  bee.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    drag.moved = true;
    moveBee(drag.left + dx, drag.top + dy);
  });

  function endDrag(event) {
    if (drag?.id !== event.pointerId) return;
    suppressPointerClick = Boolean(drag.moved);
    if (drag.moved) rt().labStorage.setItem(anchorKey, JSON.stringify(position));
    if (bee.hasPointerCapture(event.pointerId)) bee.releasePointerCapture(event.pointerId);
    drag = null;
  }

  bee.addEventListener("pointerup", endDrag);
  bee.addEventListener("pointercancel", endDrag);
  window.addEventListener("resize", updateRoute);
  window.addEventListener("hashchange", updateRoute);
  window.addEventListener("rsi-lab-ready", updateRoute);
  updateRoute();

  function setStatus(message, invalid = false) {
    status.hidden = !message;
    status.textContent = message || "";
    status.dataset.invalid = String(invalid);
  }

  function updateButtons() {
    const planning = job?.status === "planning";
    const reviewed = job?.status === "review";
    planButton.disabled = pending || planning;
    runButton.disabled = pending;
    runButton.hidden = !reviewed;
    review.hidden = !reviewed;
    $("assistantRevision").hidden = !job?.can_revise;
    feedback.disabled = pending || planning;
    reviseButton.disabled = pending || !feedback.value.trim();
    prompt.disabled = pending || planning;
    if (openHomeLink) {
      openHomeLink.hidden = !assistantEnabled();
      openHomeLink.href = job?.id ? `#/agent/${job.id}` : "#/agent";
    }
  }

  function renderSummary(summary) {
    const counts = summary.counts;
    const budget = summary.token_limit == null ? "未设上限" : Number(summary.token_limit).toLocaleString("zh-CN");
    const rows = [
      ["数据集 / 场景", summary.dataset],
      ["优化对象", summary.optimization_object === "artifact" ? "产物" : "Harness"],
      ["Harness 底座", { liteagent: "LiteAgent", jiuwenswarm: "JiuwenSwarm" }[summary.backend] || summary.backend],
      ["方法", summary.method?.toUpperCase() || "沿用模板"],
      ["计划轮数", summary.round_limit || null],
      ["每周期轮数", summary.rounds_per_epoch || null],
      ["最大尝试次数", summary.max_attempts],
      [
        "Train / Validation / Test",
        counts ? [counts.train, counts.val ?? counts.gate, counts.test ?? counts.sealed].join(" / ") : null,
      ],
      ["Token 预算", budget],
      ["费用上限", summary.cost_limit],
      ["模型", summary.model],
      ["任务模板", summary.template],
    ];
    const terms = [];
    for (const [label, value] of rows) {
      if (value == null || value === "") continue;
      const key = document.createElement("dt");
      const detail = document.createElement("dd");
      key.textContent = label;
      detail.textContent = String(value);
      terms.push(key, detail);
    }
    $("assistantSummary").replaceChildren(...terms);
  }

  function clearConversation() {
    if (messagesList) messagesList.replaceChildren();
    if (conversation) conversation.hidden = true;
  }

  function renderConversation(result, cachedMessages) {
    if (!conversation || !messagesList) return;
    const entries = [];
    if (Array.isArray(cachedMessages) && cachedMessages.length > 0) {
      for (const entry of cachedMessages) {
        if (!entry || typeof entry !== "object") continue;
        const role = entry.role === "user" || entry.user ? "user" : "assistant";
        const text = String(entry.text || "").trim();
        const stepLabels = Array.isArray(entry.steps)
          ? entry.steps.map((st) => String(st?.label || st?.title || "").trim()).filter(Boolean)
          : [];
        const display = text || stepLabels.join(" · ");
        if (!display) continue;
        entries.push({ role, text: display });
      }
    } else if (result && typeof result === "object") {
      if (Array.isArray(result.events) && result.events.length > 0) {
        const eventText = result.events
          .map((ev) => String(ev ?? "").trim())
          .filter(Boolean)
          .join("\n");
        if (eventText) entries.push({ role: "assistant", text: eventText });
      }
      const bodyText = String(result.stream?.text || result.reply || result.message || "").trim();
      if (bodyText && !entries.some((item) => item.text === bodyText)) {
        entries.push({ role: "assistant", text: bodyText });
      }
    }
    const items = entries.map((entry) => {
      const item = document.createElement("li");
      item.className = `assistant-msg assistant-msg-${entry.role}`;
      const roleNode = document.createElement("div");
      roleNode.className = "assistant-msg-role";
      roleNode.textContent = entry.role === "user" ? "你" : "入口助手";
      const textNode = document.createElement("p");
      textNode.className = "assistant-msg-text";
      textNode.textContent = entry.text;
      item.appendChild(roleNode);
      item.appendChild(textNode);
      return item;
    });
    messagesList.replaceChildren(...items);
    conversation.hidden = items.length === 0;
  }

  function renderJob(result, cachedMessages) {
    job = result;
    const shared = store();
    renderConversation(
      result,
      Array.isArray(cachedMessages) ? cachedMessages : shared?.getConversation?.(activeRoot, result?.id),
    );
    setStatus(result.message, result.status === "failed");
    if (result.status === "review") {
      if (result.summary) renderSummary(result.summary);
      $("assistantYaml").textContent = result.preview || "";
    }
    updateButtons();
    clearTimeout(timer);
    if (dialog.open && result.status === "planning") {
      timer = setTimeout(() => refresh(result.id), 1600);
    }
  }

  async function refresh(id) {
    const request = revision;
    const root = activeRoot;
    try {
      const shared = store();
      const result = shared
        ? await shared.fetchStatus(root, id, "bee")
        : await api("/api/experiment-assistant?" + new URLSearchParams({ root, id }));
      if (request === revision && dialog.open && root === rt().state.root) {
        shared?.commitJob?.(root, result, "bee", { remember: true });
        renderJob(result);
      }
    } catch (error) {
      if (request !== revision || !dialog.open) return;
      job = null;
      setStatus(error.message, true);
      updateButtons();
    }
  }

  store()?.subscribe?.(({ root, job: updated, source, cleared, messages }) => {
    if (source === "bee" || root !== activeRoot) return;
    if (cleared) {
      clearTimeout(timer);
      revision++;
      job = null;
      feedback.value = "";
      $("assistantSummary").replaceChildren();
      $("assistantYaml").textContent = "";
      clearConversation();
      setStatus("");
      updateButtons();
      return;
    }
    if (!updated?.id || !dialog.open) return;
    if (job && job.id !== updated.id) return;
    renderJob(updated, messages || store()?.getConversation?.(activeRoot, updated.id));
  });

  openHomeLink?.addEventListener("click", () => {
    if (dialog.open) dialog.close();
  });

  bee.addEventListener("click", (event) => {
    if (suppressPointerClick && event.detail) {
      suppressPointerClick = false;
      return;
    }
    if (!rt().state.root || !rt().state.catalog) {
      toast("请先连接 CO-RSI 平台目录", "warn");
      return;
    }
    if (activeRoot !== rt().state.root) {
      activeRoot = rt().state.root;
      job = null;
      prompt.value = "";
      feedback.value = "";
      clearConversation();
      setStatus("");
    }
    const shared = store();
    const id = shared ? shared.storedJobId(activeRoot) : rt().labStorage.getItem(assistantJobKey(activeRoot));
    if (!id) {
      job = null;
      feedback.value = "";
      clearConversation();
      setStatus("");
    } else if (job?.id !== id) {
      job = null;
      feedback.value = "";
      setStatus("正在加载方案…");
    }
    revision++;
    updateButtons();
    renderConversation(job, shared?.getConversation?.(activeRoot, id));
    dialog.showModal();
    if (id) refresh(id);
  });

  $("assistantClose").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    clearTimeout(timer);
    if (!pending) revision++;
    if (!bee.hidden) bee.focus();
  });

  prompt.addEventListener("input", () => {
    if (!job || job.status === "planning") return;
    job = null;
    feedback.value = "";
    revision++;
    const shared = store();
    if (shared) shared.clearJob(activeRoot, "bee");
    else rt().labStorage.removeItem(assistantJobKey(activeRoot));
    clearConversation();
    setStatus("");
    updateButtons();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const description = prompt.value.trim();
    if (!description || pending || job?.status === "planning") return;
    const root = activeRoot;
    pending = true;
    revision++;
    const request = revision;
    job = null;
    setStatus("正在提交实验需求…");
    updateButtons();
    try {
      const shared = store();
      const result = shared
        ? await shared.submitPlan({ root, prompt: description }, "bee")
        : await post("/api/experiment-assistant", { root, action: "plan", prompt: description });
      if (!shared && result?.id) rt().labStorage.setItem(assistantJobKey(root), result.id);
      if (root === rt().state.root && request === revision) {
        const prev = shared?.getConversation?.(root, result?.id) || [];
        const replyText = String(result?.reply || result?.message || "").trim();
        const messages = [...prev, { role: "user", text: description }];
        if (replyText) messages.push({ role: "assistant", text: replyText });
        shared?.commitJob?.(root, result, "bee", { remember: true, messages });
        renderJob(result, messages);
      }
    } catch (error) {
      if (request === revision) setStatus(error.message, true);
    } finally {
      pending = false;
      updateButtons();
    }
  });

  feedback.addEventListener("input", updateButtons);
  reviseButton.addEventListener("click", async () => {
    const instruction = feedback.value.trim();
    if (!instruction || pending || !job?.can_revise || activeRoot !== rt().state.root) return;
    pending = true;
    revision++;
    const request = revision;
    const root = activeRoot;
    updateButtons();
    setStatus("正在把修改意见发给原会话…");
    try {
      const shared = store();
      const result = shared
        ? await shared.submitPlan({ root, id: job.id, revision: job.revision, prompt: instruction }, "bee")
        : await post("/api/experiment-assistant", {
            root,
            action: "plan",
            id: job.id,
            revision: job.revision,
            prompt: instruction,
          });
      if (request === revision && root === rt().state.root) {
        feedback.value = "";
        const prev = shared?.getConversation?.(root, result?.id) || [];
        const replyText = String(result?.reply || result?.message || "").trim();
        const messages = [...prev, { role: "user", text: instruction }];
        if (replyText) messages.push({ role: "assistant", text: replyText });
        shared?.commitJob?.(root, result, "bee", { remember: true, messages });
        renderJob(result, messages);
      }
    } catch (error) {
      if (request === revision) setStatus(error.message, true);
    } finally {
      pending = false;
      updateButtons();
    }
  });

  runButton.addEventListener("click", async () => {
    if (pending || job?.status !== "review" || activeRoot !== rt().state.root) return;
    pending = true;
    updateButtons();
    setStatus("正在启动已确认的实验…");
    try {
      const shared = store();
      const result = shared
        ? await shared.startExperiment({ root: activeRoot, id: job.id, revision: job.revision }, "bee")
        : await post("/api/experiment-assistant", {
            root: activeRoot,
            action: "start",
            id: job.id,
            revision: job.revision,
            confirm: true,
          });
      shared?.commitJob?.(activeRoot, result, "bee", { remember: true });
      renderJob(result);
      if (dialog.open) dialog.close();
      location.hash = runRoute(result.run_name);
    } catch (error) {
      setStatus(error.message, true);
    } finally {
      pending = false;
      updateButtons();
    }
  });
})();
