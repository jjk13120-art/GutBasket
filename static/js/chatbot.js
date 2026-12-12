/* Brew Buddy Hybrid AI Assistant Client */

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const messagesBox = document.getElementById("chat-messages");
  const modeBadge = document.getElementById("mode-indicator");
  const fallbackAlert = document.getElementById("fallback-alert");
  const fallbackAlertText = document.getElementById("fallback-alert-text");
  const strategySelect = document.getElementById("strategy-select");
  const clearBtn = document.getElementById("clear-chat-btn");
  const evalBtn = document.getElementById("run-eval-btn");
  const evalPanel = document.getElementById("eval-results-panel");
  const evalBody = document.getElementById("eval-results-body");
  const latencyLabel = document.getElementById("last-latency");

  if (!form || !messagesBox) return;

  let history = [];

  function appendMessage(role, text, metaText = "") {
    const div = document.createElement("div");
    div.className = `msg-bubble ${role}`;
    div.textContent = text;
    if (metaText) {
      const meta = document.createElement("div");
      meta.className = "msg-meta";
      meta.textContent = metaText;
      div.appendChild(meta);
    }
    messagesBox.appendChild(div);
    messagesBox.scrollTop = messagesBox.scrollHeight;
  }

  function showTyping() {
    const typing = document.createElement("div");
    typing.id = "typing-indicator";
    typing.className = "typing-indicator";
    typing.innerHTML = `<span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>`;
    messagesBox.appendChild(typing);
    messagesBox.scrollTop = messagesBox.scrollHeight;
  }

  function hideTyping() {
    document.getElementById("typing-indicator")?.remove();
  }

  function updateModeUI(data) {
    if (!modeBadge) return;
    const isAI = data.mode === "ai";
    modeBadge.className = `mode-badge ${isAI ? "ai" : "rule_based"}`;
    modeBadge.textContent = isAI ? `● AI Mode (${data.provider || "LLM"})` : "● Rule-Based Mode";

    if (data.fallback_reason && fallbackAlert && fallbackAlertText) {
      fallbackAlert.style.display = "block";
      fallbackAlertText.textContent = `Switched automatically to local Rule-Based Mode (reason: ${data.fallback_reason}).`;
    }
    if (latencyLabel && data.latency_ms !== undefined) {
      latencyLabel.textContent = `Latency: ${data.latency_ms} ms${data.cached ? " (cached)" : ""}`;
    }
  }

  async function sendQuestion(text) {
    const trimmed = text.trim();
    if (!trimmed) return;

    appendMessage("user", trimmed);
    history.push({ role: "user", content: trimmed });
    input.value = "";
    showTyping();

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          history: history.slice(-6),
          strategy: strategySelect?.value || "optimized",
        }),
      });
      const data = await res.json();
      hideTyping();

      if (!res.ok) {
        appendMessage("assistant", data.error || "Unable to process your request.");
        return;
      }

      updateModeUI(data);
      const modeLabel = data.mode === "ai" ? "AI Mode" : "Rule-Based Mode";
      const meta = `${modeLabel} • intent: ${data.intent || "general"}${data.cached ? " • cached" : ""}`;
      appendMessage("assistant", data.reply, meta);
      history.push({ role: "assistant", content: data.reply });
    } catch {
      hideTyping();
      appendMessage("assistant", "Network error reaching server. Please verify Flask is running.");
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    sendQuestion(input.value);
  });

  document.querySelectorAll(".suggested-q").forEach((btn) => {
    btn.addEventListener("click", () => sendQuestion(btn.textContent));
  });

  clearBtn?.addEventListener("click", async () => {
    history = [];
    messagesBox.innerHTML = "";
    await fetch("/api/chat/clear", { method: "POST" });
    appendMessage("assistant", "Conversation cleared. How can I help you today?", "Brew Buddy • Ready");
  });

  evalBtn?.addEventListener("click", async () => {
    if (!evalPanel || !evalBody) return;
    evalPanel.style.display = "block";
    evalBody.textContent = "Running 15 evaluation questions on Baseline and Optimized strategies...";
    try {
      const [baseRes, optRes] = await Promise.all([
        fetch("/api/chat/evaluate?strategy=baseline").then((r) => r.json()),
        fetch("/api/chat/evaluate?strategy=optimized").then((r) => r.json()),
      ]);

      evalBody.innerHTML = `
        <div class="table-wrap">
          <table class="orders-table">
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Correct / 15</th>
                <th>Accuracy</th>
                <th>Avg Latency</th>
                <th>Input Tokens</th>
                <th>Output Tokens</th>
                <th>AI Calls / Fallback</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Baseline (Full KB)</strong></td>
                <td>${baseRes.correct_answers} / ${baseRes.total_questions}</td>
                <td>${baseRes.accuracy_percent}%</td>
                <td>${baseRes.avg_latency_ms} ms</td>
                <td>${baseRes.total_input_tokens}</td>
                <td>${baseRes.total_output_tokens}</td>
                <td>${baseRes.ai_calls} AI / ${baseRes.fallback_calls} Fallback</td>
              </tr>
              <tr>
                <td><strong>Optimized (Retrieval + Cache)</strong></td>
                <td>${optRes.correct_answers} / ${optRes.total_questions}</td>
                <td>${optRes.accuracy_percent}%</td>
                <td>${optRes.avg_latency_ms} ms</td>
                <td>${optRes.total_input_tokens}</td>
                <td>${optRes.total_output_tokens}</td>
                <td>${optRes.ai_calls} AI / ${optRes.fallback_calls} Fallback</td>
              </tr>
            </tbody>
          </table>
        </div>`;
    } catch {
      evalBody.textContent = "Failed to run evaluation.";
    }
  });
});
