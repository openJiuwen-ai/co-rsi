// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { randomUUID } = require("node:crypto");

const [action, port, directory] = process.argv.slice(2);
const job = path.resolve(directory);
const sessionFile = path.join(job, "native-session.json");
const viewId = randomUUID();
const mode = "agent.code.normal";
const ws = new WebSocket(`ws://127.0.0.1:${Number(port)}/ws`);
const pending = new Map();
let notify = () => {};
let disconnected = () => {};
let closing = false;

function send(method, params, stream = false) {
  return new Promise((resolve, reject) => {
    const id = randomUUID();
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(new Error(`${method} 请求超时`));
    }, 45000);
    pending.set(id, { resolve, reject, timer });
    ws.send(JSON.stringify({ type: "req", id, method, params, ...(stream && { is_stream: true }) }));
  });
}

ws.addEventListener("message", (message) => {
  let frame;
  try { frame = JSON.parse(message.data); } catch { return; }
  if (frame.type === "res") {
    const request = pending.get(frame.id);
    if (!request) return;
    pending.delete(frame.id);
    clearTimeout(request.timer);
    if (frame.ok) request.resolve(frame.payload || {});
    else request.reject(new Error(frame.error || frame.code || "Gateway 请求失败"));
    return;
  }
  if (frame.type === "event") notify(frame.event, frame.payload || {}, frame.session_id);
});
ws.addEventListener("close", () => {
  const error = new Error("WorkSwarm Gateway 已断开，请在桌面端核对任务");
  for (const request of pending.values()) {
    clearTimeout(request.timer);
    request.reject(error);
  }
  pending.clear();
  disconnected(error);
});

function save(state) {
  const temp = sessionFile + ".tmp";
  fs.writeFileSync(temp, JSON.stringify(state));
  fs.renameSync(temp, sessionFile);
}

async function run() {
  const status = JSON.parse(fs.readFileSync(path.join(job, "status.json"), "utf8"));
  const workspace = path.join(job, "workspace");
  const assistant = status.kind === "experiment-assistant";
  // Creation belongs to the injected SDK service. This adapter only uses the
  // ordinary desktop chat/approval channel for that persisted native session.
  const state = JSON.parse(fs.readFileSync(sessionFile, "utf8"));
  if (!state.session_id || !state.project_id) throw new Error("原生任务尚未由 SDK 创建");
  const { session_id: sessionId, project_id: projectId } = state;
  if (fs.existsSync(path.join(job, "cancel.request"))) return 130;

  const finished = new Promise((resolve, reject) => {
    let final = false;
    disconnected = reject;
    notify = (event, payload, outerSession) => {
      if ((payload.session_id || outerSession) !== sessionId) return;
      if (event === "chat.tool_call") {
        state.tool_calls++;
        state.progress = "WorkSwarm 正在执行工具";
        save(state);
      } else if (event === "chat.ask_user_question") {
        state.progress = "请在桌面任务中回答问题";
        save(state);
      } else if (event === "chat.final") {
        if (payload.event_type !== "runtime.accepted") final = true;
      } else if (event === "chat.error") {
        if (fs.existsSync(path.join(job, "cancel.request"))) resolve(130);
        else reject(new Error("WorkSwarm 原生任务报错，请查看桌面会话"));
      } else if (event === "chat.interrupt_result" && payload.success !== false
          && (payload.intent === "cancel" || payload.action === "cancel" || payload.cancelled === true)) {
        resolve(130);
      } else if (event === "chat.processing_status" && payload.is_complete && !payload.is_processing) {
        if (!final || fs.existsSync(path.join(job, "cancel.request"))) resolve(130);
        else resolve(0);
      }
    };
  });
  // Attach immediately because a terminal frame can precede the send response.
  finished.catch(() => {});
  try {
    await send("chat.send", {
      session_id: sessionId, mode, work_mode: "code", project_id: projectId, project_dir: workspace,
      content: fs.readFileSync(path.join(job, "request.txt"), "utf8"), view_id: viewId,
    }, true);
    state.progress = assistant ? (action === "revise" ? "WorkSwarm 正在修改实验方案" : "WorkSwarm 正在整理实验方案")
      : action === "repair" ? "WorkSwarm 正在修正验证问题" : "WorkSwarm 正在适配";
    save(state);
    if (fs.existsSync(path.join(job, "cancel.request"))) {
      await send("chat.interrupt", { session_id: sessionId, mode, intent: "cancel" });
    }
    const code = await finished;
    state.progress = code === 0 ? "桌面任务已结束" : "桌面任务已取消";
    save(state);
    return code;
  } finally {
    notify = () => {};
    disconnected = () => {};
  }
}

async function cancel() {
  if (!fs.existsSync(sessionFile)) return 0;
  const { session_id: sessionId } = JSON.parse(fs.readFileSync(sessionFile, "utf8"));
  if (!sessionId) return 0;
  const response = await send("chat.interrupt", { session_id: sessionId, mode, intent: "cancel" });
  if (response.success === false) throw new Error("WorkSwarm 未确认取消，请在桌面任务里核对");
  return 0;
}

const connecting = setTimeout(() => {
  console.error("无法连接 WorkSwarm Gateway");
  process.exitCode = 1;
  ws.close();
}, 10000);
ws.addEventListener("error", () => {
  if (closing) return;
  clearTimeout(connecting);
  console.error("WorkSwarm Gateway 连接异常");
  process.exitCode = 1;
});
ws.addEventListener("open", async () => {
  clearTimeout(connecting);
  try {
    process.exitCode = await (action === "cancel" ? cancel() : run());
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  } finally {
    closing = true;
    ws.close();
  }
});
