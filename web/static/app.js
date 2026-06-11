const els = {
  queryInput: document.querySelector("#queryInput"),
  runButton: document.querySelector("#runButton"),
  reviewToggle: document.querySelector("#reviewToggle"),
  debugToggle: document.querySelector("#debugToggle"),
  embeddingBackend: document.querySelector("#embeddingBackend"),
  agentBackend: document.querySelector("#agentBackend"),
  responseMode: document.querySelector("#responseMode"),
  healthState: document.querySelector("#healthState"),
  verdictBadge: document.querySelector("#verdictBadge"),
  answerOutput: document.querySelector("#answerOutput"),
  citationCount: document.querySelector("#citationCount"),
  citationsOutput: document.querySelector("#citationsOutput"),
  routerOutput: document.querySelector("#routerOutput"),
  reviewTrace: document.querySelector("#reviewTrace"),
};

function badgeClass(status) {
  if (!status || status === "pending") return "badge";
  if (status === "approved") return "badge ok";
  if (status === "revised_by_review") return "badge danger";
  return "badge warn";
}

function setVerdict(status) {
  els.verdictBadge.textContent = status || "pending";
  els.verdictBadge.className = badgeClass(status);
}

function citationTemplate(item, index) {
  const score = Number(item.score || 0).toFixed(4);
  return `
    <article class="citation-item">
      <div class="citation-title">
        <span>[${index + 1}] ${escapeHtml(item.title || item.chunk_id || "source")}</span>
        <span>${score}</span>
      </div>
      <p>${escapeHtml(item.source || "")}</p>
      <p>${escapeHtml(item.snippet || "")}</p>
    </article>
  `;
}

function reviewTemplate(item) {
  return `
    <article class="review-item">
      <div class="review-title">
        <span>${escapeHtml(item.agent || "reviewer")}</span>
        <span>${escapeHtml(item.severity || "")}</span>
      </div>
      <p>${escapeHtml(item.decision || "")}</p>
      <p>${escapeHtml(item.message || "")}</p>
    </article>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function render(payload) {
  const finalResponse = payload.final_response || payload.response || {};
  const verdict = payload.review_verdict || {};
  const citations = finalResponse.citations || [];
  const trace = payload.review_trace || [];

  els.answerOutput.textContent = finalResponse.answer || "";
  els.citationCount.textContent = String(citations.length);
  els.citationsOutput.innerHTML = citations.length
    ? citations.map(citationTemplate).join("")
    : '<div class="citation-item"><p>No citations on this path.</p></div>';
  els.routerOutput.textContent = JSON.stringify(payload.router_decision || {}, null, 2);
  els.reviewTrace.innerHTML = trace.length
    ? trace.map(reviewTemplate).join("")
    : '<div class="review-item"><p>Review loop is off for this run.</p></div>';
  setVerdict(verdict.status || payload.mode || "draft_only");
}

async function runQuery() {
  const query = els.queryInput.value.trim();
  if (!query) {
    setVerdict("empty_query");
    return;
  }

  els.runButton.disabled = true;
  els.healthState.textContent = "running";
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        review_loop: els.reviewToggle.checked,
        debug: els.debugToggle.checked,
        embedding_backend: els.embeddingBackend.value,
        agent_backend: els.agentBackend.value,
        response_mode: els.responseMode.value,
      }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Request failed");
    }
    render(payload);
    els.healthState.textContent = "ready";
  } catch (error) {
    els.answerOutput.textContent = error.message;
    setVerdict("error");
    els.healthState.textContent = "error";
  } finally {
    els.runButton.disabled = false;
  }
}

els.runButton.addEventListener("click", runQuery);
els.queryInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    runQuery();
  }
});

fetch("/api/health")
  .then((response) => response.json())
  .then(() => {
    els.healthState.textContent = "ready";
  })
  .catch(() => {
    els.healthState.textContent = "offline";
  });
