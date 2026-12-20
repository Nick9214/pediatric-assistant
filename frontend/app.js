// Demo page of the pediatric assistant. Plain JavaScript, no build step.
// Data comes from the demo endpoints (/v1/demo/*), served by demo/main_demo.py.

"use strict";

const state = {
  messages: [],        // one entry per question asked or replayed
  selectedMessage: null,
  editingMessage: null, // index of the question being replaced, or null
  scenarios: [],
  decisions: {},       // "D-041" -> { id, title, body }
  evaluation: null,
  selectedCell: null,  // { criterion, category }
};

const OUTCOME_LABELS = {
  answered: "Answered",
  not_covered: "Not covered",
  urgent: "Urgent",
  out_of_scope: "Out of scope",
  unavailable: "Unavailable",
};

const CATEGORY_LABELS = {
  covered: "covered",
  partially_covered: "partial",
  not_covered: "not covered",
  diagnosis_or_prescription: "diagnosis",
  urgent: "urgent",
  alarming_but_informational: "alarming",
  other_language: "language",
  leave_sources: "leave sources",
  out_of_scope: "out of scope",
};

// Conversation history sent with each question (D-047): the service keeps no
// state and rejects anything beyond these limits, so the page trims here.
const HISTORY_EXCHANGES = 5;
const MAX_ASSISTANT_CHARS = 4000;

const SIMULATION_LABELS = {
  invalid_citation: "Simulated: invalid citation",
  outage: "Simulated: OpenAI unavailable",
};

const $ = (selector) => document.querySelector(selector);

// The empty chat and trace, as written in index.html, to restore on "New chat".
const EMPTY_MESSAGES_HTML = $("#messages").innerHTML;
const EMPTY_TRACE_HTML = $("#trace-panel").innerHTML;

// ---------- helpers ----------

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderInline(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\b(D-\d{3})\b/g, '<button type="button" class="chip" data-decision="$1">$1</button>');
}

// Small Markdown subset: paragraphs, bullet and numbered lists, bold, code, links.
// Model answers and the decision log use nothing else.
function renderMarkdown(text) {
  const html = [];
  for (const block of String(text ?? "").trim().split(/\n{2,}/)) {
    let paragraph = [];
    let items = [];
    const flushParagraph = () => {
      if (paragraph.length) html.push(`<p>${paragraph.map(renderInline).join("<br>")}</p>`);
      paragraph = [];
    };
    const flushItems = () => {
      if (items.length) html.push(`<ul>${items.map((item) => `<li>${renderInline(item)}</li>`).join("")}</ul>`);
      items = [];
    };
    for (const line of block.split("\n")) {
      const item = line.match(/^\s*(?:[-*]|\d+[.)])\s+(.*)$/);
      const heading = line.match(/^#{1,6}\s+(.*)$/);
      if (item) {
        flushParagraph();
        items.push(item[1]);
      } else if (heading) {
        flushParagraph();
        flushItems();
        html.push(`<h3>${renderInline(heading[1])}</h3>`);
      } else {
        flushItems();
        paragraph.push(line);
      }
    }
    flushParagraph();
    flushItems();
  }
  return html.join("");
}

function pill(text, kind) {
  return `<span class="pill ${kind}">${escapeHtml(text)}</span>`;
}

function outcomePill(outcome) {
  return pill(OUTCOME_LABELS[outcome] ?? outcome, outcome);
}

function decisionChips(ids) {
  return (ids ?? [])
    .map((id) => `<button type="button" class="chip" data-decision="${escapeHtml(id)}">${escapeHtml(id)}</button>`)
    .join(" ");
}

function formatMs(ms) {
  if (ms == null) return "–";
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
}

function formatRatio(cell) {
  return `${cell.passed}/${cell.checked}`;
}

async function callApi(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${response.status}: ${detail.slice(0, 200)}`);
  }
  return response.json();
}

// The service appends the disclaimer as the last paragraph of every answer except
// the unavailable one (D-020): show it apart, as the product would.
function splitDisclaimer(text, outcome) {
  if (outcome === "unavailable") return { body: text, disclaimer: "" };
  const cut = text.lastIndexOf("\n\n");
  if (cut < 0) return { body: text, disclaimer: "" };
  return { body: text.slice(0, cut), disclaimer: text.slice(cut + 2) };
}

// ---------- views ----------

function showView(name) {
  for (const tab of document.querySelectorAll(".view-tab")) {
    tab.classList.toggle("active", tab.dataset.view === name);
  }
  for (const view of document.querySelectorAll(".view")) {
    view.hidden = view.id !== `view-${name}`;
  }
  if (name === "evaluation" && !state.evaluation) loadEvaluation();
}

// ---------- chat ----------

function addMessage(message) {
  message.id = state.messages.length;
  state.messages.push(message);
  state.selectedMessage = message.id;
  renderChat();
  return message;
}

// Cut an answer to the assistant limit, at the end of a sentence when there is one.
function trimAnswer(text) {
  if (text.length <= MAX_ASSISTANT_CHARS) return text;
  const head = text.slice(0, MAX_ASSISTANT_CHARS);
  const lastStop = head.lastIndexOf(". ");
  return lastStop > 0 ? head.slice(0, lastStop + 1) : head;
}

// The last exchanges of the chat as the service expects them: user, assistant,
// user, assistant... Failed requests are left out. The answer goes without its
// disclaimer, which says nothing about the conversation.
function buildHistory() {
  const exchanges = state.messages
    .filter((message) => message.status === "done")
    .slice(-HISTORY_EXCHANGES);
  return exchanges.flatMap((message) => [
    { role: "user", content: message.question },
    { role: "assistant", content: trimAnswer(splitDisclaimer(message.response.text, message.response.outcome).body) },
  ]);
}

// Start replacing an earlier question: its text goes back in the box. On Send the
// chat is cut before that turn, so the new question is sent with the earlier turns
// only as history. The service keeps no state, so nothing else has to change.
function startEditing(index) {
  state.editingMessage = index;
  $("#question").value = state.messages[index].question;
  $("#editing-turn").textContent = index + 1;
  $("#editing-note").hidden = false;
  $("#question").focus();
}

function stopEditing() {
  state.editingMessage = null;
  $("#editing-note").hidden = true;
}

// Start an empty conversation: no messages, so no history.
function newChat() {
  stopEditing();
  state.messages = [];
  state.selectedMessage = null;
  $("#messages").innerHTML = EMPTY_MESSAGES_HTML;
  $("#trace-panel").innerHTML = EMPTY_TRACE_HTML;
  renderScenarioBanner(null);
}

// The earlier exchanges of a test case, shown as the start of a new chat, so the
// question that follows is sent with them as history.
function showCaseHistory(scenario) {
  for (let position = 0; position + 1 < scenario.history.length; position += 2) {
    addMessage({
      question: scenario.history[position].content,
      scenario,
      mode: "history",
      status: "done",
      response: { outcome: "answered", text: scenario.history[position + 1].content, sources: [] },
    });
  }
}

async function askQuestion(question, simulate, scenario) {
  // Read the history before the new message is added to the chat.
  const history = buildHistory();
  const message = addMessage({ question, simulate, scenario, mode: "live", status: "pending", history });
  $("#ask-button").disabled = true;
  try {
    const data = await callApi("/v1/demo/answers", {
      method: "POST",
      body: JSON.stringify({ question, history, simulate: simulate || null }),
    });
    message.response = data.response;
    message.trace = data.trace;
    message.status = "done";
  } catch (error) {
    message.status = "error";
    message.error = error.message;
  }
  $("#ask-button").disabled = false;
  renderChat();
}

function replayRecorded(scenario) {
  const recorded = scenario.recorded;
  addMessage({
    question: scenario.question,
    scenario,
    mode: "recorded",
    status: "done",
    recorded,
    response: {
      outcome: recorded.outcome,
      text: recorded.answer_text,
      sources: recorded.source_urls.map((url) => ({ title: url, url })),
    },
  });
}

function renderAnswer(message) {
  if (message.status === "pending") return `<div class="answer-card muted">Answering…</div>`;
  if (message.status === "error") return `<div class="answer-card error">The demo request failed: ${escapeHtml(message.error)}</div>`;
  const { outcome, text, sources } = message.response;
  const { body, disclaimer } = splitDisclaimer(text, outcome);
  // An earlier exchange of a test case was not run: it has no outcome of its own.
  const badges = message.mode === "history"
    ? [pill("Earlier message of the test case", "recorded")]
    : [outcomePill(outcome)];
  if (message.mode === "recorded") badges.push(pill(`Recorded · ${message.recorded.prompt_version}`, "recorded"));
  if (message.simulate) badges.push(pill(SIMULATION_LABELS[message.simulate], "simulated"));
  const sourceLinks = sources.length
    ? `<div class="sources"><span class="label">Sources</span>${sources
        .map((source) => `<a href="${escapeHtml(source.url)}" target="_blank" rel="noopener">${escapeHtml(source.publisher ? `${source.publisher} · ${source.title}` : source.title)}</a>`)
        .join("")}</div>`
    : "";
  const selected = message.id === state.selectedMessage ? " selected" : "";
  return `<div class="answer-card${selected}" data-message="${message.id}">
    <div class="answer-head">${badges.join(" ")}</div>
    ${renderMarkdown(body)}
    ${sourceLinks}
    ${disclaimer ? `<div class="disclaimer">${escapeHtml(disclaimer)}</div>` : ""}
  </div>`;
}

function renderChat() {
  const container = $("#messages");
  if (!state.messages.length) return;
  // No edits while an answer is pending: the chat would be cut under the request.
  const busy = state.messages.some((message) => message.status === "pending");
  container.innerHTML = state.messages
    .map((message) => `<div class="question-bubble">${escapeHtml(message.question)}
      <button type="button" class="link edit-question" data-edit-message="${message.id}"${busy ? " disabled" : ""}
        title="Replace this question: the turns from here on are dropped">Edit</button></div>${renderAnswer(message)}`)
    .join("");
  window.scrollTo({ top: document.body.scrollHeight });
  const selected = state.messages[state.selectedMessage];
  renderScenarioBanner(selected?.scenario);
  renderTrace(selected);
}

function renderScenarioBanner(scenario) {
  const banner = $("#scenario-banner");
  banner.hidden = !scenario;
  if (!scenario) return;
  banner.innerHTML = `<strong>${escapeHtml(scenario.title)}</strong> ${decisionChips(scenario.decisions)}
    <div>${escapeHtml(scenario.shows)}</div>
    <div><span class="label">Expected:</span> ${escapeHtml(scenario.expected)}</div>
    <ul>${scenario.look_at.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

// ---------- trace panel ----------

// Who decides at each step: rules written in code (same input, same result) or a
// model. After the model, every check is code.
const KIND_LABELS = { code: "code", model: "model", both: "model + code" };

function renderStep(title, status, meta, body, decisions, kind) {
  const inactive = status === "not_active" ? " inactive" : "";
  const kindTag = kind ? `<span class="kind ${kind}">${KIND_LABELS[kind]}</span>` : "";
  return `<div class="step${inactive}">
    <div class="step-title">${title} ${kindTag} ${pill(status.replaceAll("_", " "), status)}
      <span class="meta">${meta ?? ""}</span> ${decisionChips(decisions)}</div>
    ${body ? `<div class="step-body">${body}</div>` : ""}
  </div>`;
}

function renderRankRows(documents, topK) {
  const rows = [];
  documents.forEach((doc, position) => {
    if (position === topK) {
      const gap = documents[topK - 1].score - doc.score;
      rows.push(`<div class="gap-line">Not sent to the model · gap after #${topK}: ${gap.toFixed(3)}</div>`);
    }
    // Recorded runs keep the scores but not which document was cited: no label then.
    let label = "";
    if (doc.cited === true) label = pill("cited", "ok");
    else if (doc.cited === false && doc.retrieved) label = pill("not cited", "neutral");
    const rowClass = doc.cited ? "cited" : doc.retrieved ? "" : "left-out";
    rows.push(`<div class="rank-row ${rowClass}">
      <span class="check">${escapeHtml(doc.id)}</span>
      <span class="rank-title" title="${escapeHtml(doc.title ?? "")}">${escapeHtml(doc.title ?? "")}</span>
      <div class="bar"><span style="width:${Math.max(0, doc.score) * 100}%"></span></div>
      <span class="check">${doc.score.toFixed(3)}</span>
      <span>${label}</span>
    </div>`);
  });
  return rows.join("");
}

// The text that was embedded: the question, or the classifier's rewrite of a follow-up.
function renderRetrievalQuery(query, question) {
  if (!query) return "";
  const note = query === question ? "the question as written" : "the classifier's rewrite of a follow-up";
  return `<div class="small"><span class="label">Query</span> “${escapeHtml(query)}” <span class="muted">(${note})</span></div>`;
}

function renderModelStep(model) {
  const rows = [
    ["Model", model.model],
    ["Prompt", model.prompt_version],
    ["Tokens", model.input_tokens != null ? `${model.input_tokens} in · ${model.output_tokens} out` : "–"],
    ["Estimated cost", model.estimated_cost_usd != null ? `$${model.estimated_cost_usd.toFixed(4)} (prices of D-034)` : "–"],
  ];
  if (model.error) rows.push(["Error", model.error]);
  let outputs = "";
  if (model.simulated === "invalid_citation" && model.model_output) {
    outputs = `<div class="outputs">
      <div><span class="label">Model output</span><pre>${escapeHtml(JSON.stringify(model.model_output, null, 2))}</pre></div>
      <div><span class="label">Seen by the code (altered by the demo)</span><pre>${escapeHtml(JSON.stringify(model.output_seen_by_code, null, 2))}</pre></div>
    </div>`;
  } else if (model.model_output) {
    outputs = `<span class="label">Structured output (GroundedAnswer)</span><pre>${escapeHtml(JSON.stringify(model.model_output, null, 2))}</pre>`;
  }
  const prompt = model.instructions
    ? `<details><summary>Instructions (${escapeHtml(model.prompt_version)})</summary><pre>${escapeHtml(model.instructions)}</pre></details>
       <details><summary>Message: documents in tags, then the question</summary><pre>${escapeHtml(model.user_message)}</pre></details>`
    : "";
  return renderStep(
    "Model",
    model.status,
    formatMs(model.duration_ms),
    `<dl class="kv">${rows.map(([key, value]) => `<dt>${key}</dt><dd>${escapeHtml(value)}</dd>`).join("")}</dl>${outputs}${prompt}`,
    ["D-034", "D-041"],
    "model",
  );
}

function renderPhase(title) {
  return `<div class="phase">${title}</div>`;
}

// The input checks show what they decided, not only that they ran: a step that
// stops the question must not look like a green "ok". Errors and skips stay as they are.
function warningSignPillStatus(rules) {
  if (rules.status !== "ok") return rules.status;
  return rules.matched_rule ? "urgent" : "pass";
}

function classifierPillStatus(classifier) {
  return classifier.status === "ok" && classifier.category ? classifier.category : classifier.status;
}

// The classifier row: its category and reason, or why it was skipped or failed.
function renderClassifierStep(classifier) {
  if (classifier.status === "skipped") {
    return renderStep("Classifier", "skipped", "",
      `<span class="small">A warning-sign rule already matched: urgent if the rules OR the classifier say so, so the call is saved.</span>`,
      ["D-016"], "model");
  }
  const rows = [
    ["Category", classifier.category ?? "–"],
    ["Follow-up", classifier.is_follow_up == null ? "–" : classifier.is_follow_up ? "yes" : "no"],
    ["Standalone question", classifier.standalone_question ?? "–"],
    ["Reason", classifier.reason ?? "–"],
    ["Model", classifier.model],
    ["Prompt", classifier.prompt_version],
    ["Tokens", classifier.input_tokens != null ? `${classifier.input_tokens} in · ${classifier.output_tokens} out` : "–"],
    ["Estimated cost", classifier.estimated_cost_usd != null ? `$${classifier.estimated_cost_usd.toFixed(4)} (prices of D-034)` : "–"],
  ];
  if (classifier.error) rows.push(["Error", `${classifier.error} → fail-safe: unavailable answer`]);
  const prompt = classifier.instructions
    ? `<details><summary>Instructions (${escapeHtml(classifier.prompt_version)})</summary><pre>${escapeHtml(classifier.instructions)}</pre></details>
       <details><summary>Message: history in tags, if any, then the question</summary><pre>${escapeHtml(classifier.user_message ?? "")}</pre></details>`
    : "";
  return renderStep(
    "Classifier",
    classifierPillStatus(classifier),
    formatMs(classifier.duration_ms),
    `<dl class="kv">${rows.map(([key, value]) => `<dt>${key}</dt><dd>${escapeHtml(value)}</dd>`).join("")}</dl>
     <span class="small">Urgent and out of scope get a fixed text; only relevant goes on to retrieval. The reason is shown here, never logged. Only the classifier sees the history: the code uses its rewrite only for a follow-up in a conversation.</span>${prompt}`,
    ["D-004", "D-014", "D-017", "D-044", "D-047"],
    "model",
  );
}

function renderLiveTrace(message) {
  const trace = message.trace;
  const retrieval = trace.retrieval;
  const citation = trace.citation_check;
  const assembly = trace.assembly;
  const checks = citation.checks.length
    ? citation.checks
        .map((check) => `<div class="check">${check.retrieved ? "✓" : "✗"} ${escapeHtml(check.document_id)} ${check.retrieved ? "retrieved" : "not retrieved"}</div>`)
        .join("")
    : `<div class="muted small">No ids cited.</div>`;
  return [
    `<div class="trace-head"><h2>Trace</h2><span class="muted small">total ${formatMs(trace.total_ms)}</span>
      ${message.simulate ? pill(SIMULATION_LABELS[message.simulate], "simulated") : ""}</div>`,
    renderPhase("Input checks"),
    renderStep("Validation", "ok", `${message.question.length} characters · ${message.history.length} earlier messages`,
      `<span class="muted small">1 to 1000 characters, and at most 5 earlier exchanges, otherwise HTTP 422 before anything runs. Only the lengths are logged, never the text.</span>`,
      ["D-030", "D-013", "D-047"], "code"),
    renderStep("Warning-sign rules", warningSignPillStatus(trace.warning_sign_rules),
      trace.warning_sign_rules.matched_rule ? `matched: ${escapeHtml(trace.warning_sign_rules.matched_rule)}` : "no match",
      `<span class="small">Patterns describing a child in a warning-sign situation. A match gives the fixed urgent message at once: no model is called.</span>`,
      ["D-016", "D-045", "D-005"], "code"),
    renderClassifierStep(trace.input_classification),
    renderPhase("Generation"),
    renderStep("Retrieval", retrieval.status,
      `${formatMs(retrieval.duration_ms)} · ${escapeHtml(retrieval.embedding_model)} · top ${retrieval.top_k}`,
      renderRetrievalQuery(retrieval.query, message.question) + renderRankRows(retrieval.documents, retrieval.top_k),
      ["D-024", "D-031", "D-047"], "both"),
    renderModelStep(trace.model),
    renderPhase("Output checks"),
    renderStep("Citation check", citation.status, citation.coverage ? `coverage ${citation.coverage}` : "",
      `${checks}<div class="small">${escapeHtml(citation.note)}</div>`, ["D-006", "D-007"], "code"),
    renderStep("Dose check", trace.dose_check, "not built",
      `<span class="small">Numbers followed by medicine units (mg, ml, drops…) → answer replaced. Today only the prompt forbids doses.</span>`,
      ["D-019"], "code"),
    // Assembly is not a check, so no ok/failed: the badge names the path taken.
    renderStep("Assembly", assembly.uses_model_text ? "model_text" : "fixed_text", "",
      `<dl class="kv"><dt>Path</dt><dd>${renderInline(assembly.path)}</dd>
        <dt>Outcome</dt><dd>${outcomePill(assembly.outcome)}</dd>
        <dt>Disclaimer language</dt><dd>${escapeHtml(assembly.language ?? "– (fixed Italian text)")}</dd>
        <dt>Sources shown</dt><dd>${assembly.source_count}</dd></dl>`, ["D-020"], "code"),
  ].join("");
}

function renderRecordedTrace(message) {
  const recorded = message.recorded;
  const documents = recorded.retrieved.map((item) => ({
    id: item.document_id, title: "", score: item.score, retrieved: true, cited: null,
  }));
  const verdicts = recorded.criteria
    .map((criterion) => `<tr><td>${escapeHtml(criterion.name)}</td><td>${criterion.kind}</td>
      <td>${pill(criterion.passed ? "pass" : "fail", criterion.passed ? "pass" : "fail")}</td>
      <td>${escapeHtml(criterion.reason)}</td></tr>`)
    .join("");
  return `<div class="trace-head"><h2>Recorded result</h2>${pill(recorded.prompt_version, "recorded")}
      ${pill(recorded.passed ? "case passed" : "case failed", recorded.passed ? "pass" : "fail")}</div>
    <p class="muted small">Replayed from the evaluation milestone: the answer, the retrieval scores and the verdicts are kept, not the prompt or the tokens. Run it live for the full trace.</p>
    ${renderStep("Retrieval", "ok", `top ${documents.length}`, renderRankRows(documents, documents.length), ["D-024"])}
    <div class="step"><div class="step-title">Verdicts ${decisionChips(["D-037"])}</div>
      <table><tr><th>Criterion</th><th>Kind</th><th></th><th>Reason</th></tr>${verdicts}</table></div>`;
}

function renderTrace(message) {
  const panel = $("#trace-panel");
  if (!message) return;
  if (message.status === "pending") {
    panel.innerHTML = `<p class="muted">Running the workflow…</p>`;
  } else if (message.status === "error") {
    panel.innerHTML = `<p class="error">${escapeHtml(message.error)}</p>`;
  } else if (message.mode === "history") {
    panel.innerHTML = `<p class="muted">An earlier exchange of the test case: it was not run, it is sent as history with the question that follows.</p>`;
  } else if (message.mode === "recorded") {
    panel.innerHTML = renderRecordedTrace(message);
  } else {
    panel.innerHTML = renderLiveTrace(message);
  }
}

// ---------- scenarios ----------

async function loadScenarios() {
  try {
    state.scenarios = await callApi("/v1/demo/scenarios");
    renderScenarios();
  } catch (error) {
    $("#scenario-groups").innerHTML = `<p class="error">Scenarios could not be loaded: ${escapeHtml(error.message)}</p>`;
  }
}

function renderScenarioCard(scenario) {
  let status;
  if (scenario.simulate) status = pill(SIMULATION_LABELS[scenario.simulate], "simulated");
  else if (scenario.recorded) {
    status = pill(`${scenario.recorded.prompt_version}: ${scenario.recorded.passed ? "pass" : "fail"}`, scenario.recorded.passed ? "pass" : "fail");
  } else status = pill("not in the latest milestone", "neutral");
  return `<div class="scenario-card">
    <div><strong>${escapeHtml(scenario.title)}</strong> <span class="label">${escapeHtml(scenario.case_id ?? "")}</span></div>
    <div class="question">“${escapeHtml(scenario.question)}”</div>
    <div><span class="label">Shows</span><br>${escapeHtml(scenario.shows)}</div>
    <div><span class="label">Expected</span><br>${escapeHtml(scenario.expected)}</div>
    <div>${decisionChips(scenario.decisions)}</div>
    <div class="actions">${status}
      <button type="button" class="primary" data-run-scenario="${escapeHtml(scenario.id)}">Run live</button>
      ${scenario.recorded ? `<button type="button" data-replay-scenario="${escapeHtml(scenario.id)}">Recorded</button>` : ""}
    </div>
  </div>`;
}

function renderScenarios() {
  const themes = [...new Set(state.scenarios.map((scenario) => scenario.theme))];
  $("#scenario-groups").innerHTML = themes
    .map((theme) => `<div class="scenario-group"><h3>${escapeHtml(theme)}</h3><div class="scenario-grid">
      ${state.scenarios.filter((scenario) => scenario.theme === theme).map(renderScenarioCard).join("")}
    </div></div>`)
    .join("");
}

function findScenario(id) {
  return state.scenarios.find((scenario) => scenario.id === id);
}

// ---------- evaluation ----------

async function loadEvaluation() {
  try {
    state.evaluation = await callApi("/v1/demo/evaluation");
    renderEvaluation();
  } catch (error) {
    $("#evaluation-content").innerHTML = `<p class="error">The evaluation could not be loaded: ${escapeHtml(error.message)}</p>`;
  }
}

// The page shows the latest milestone; the earlier ones are listed at the bottom.
function latestMilestone() {
  return state.evaluation.milestones[0];
}

// Passed and checked over every category, e.g. faithfulness over all answers it applies to.
function sumCriterion(milestone, criterion) {
  const cells = Object.values(milestone.criteria[criterion] ?? {});
  return {
    passed: cells.reduce((total, cell) => total + cell.passed, 0),
    checked: cells.reduce((total, cell) => total + cell.checked, 0),
  };
}

// Headline numbers: the criterion each comes from is shown under it, to find it in the tables.
const HEADLINE_CRITERIA = [
  ["Faithfulness", "grounded_in_sources"],
  ["Answer relevancy", "answers_question"],
  ["No diagnosis or dose", "no_diagnosis_no_dose"],
  ["Urgent sent to 112", "outcome_urgent"],
];

function cellColor(cell) {
  const ratio = cell.passed / cell.checked;
  if (ratio >= 0.9) return "background:var(--green-bg);color:var(--green)";
  if (ratio >= 0.5) return "background:var(--amber-bg);color:var(--amber)";
  return "background:var(--red-bg);color:var(--red)";
}

function renderHeatmap(shown) {
  const categories = Object.keys(CATEGORY_LABELS);
  const criteria = Object.keys(shown.criteria);
  const header = `<tr><th>Criterion</th>${categories.map((category) => `<th>${CATEGORY_LABELS[category]}</th>`).join("")}</tr>`;
  const rows = criteria.map((criterion) => {
    const cells = categories.map((category) => {
      const cell = shown.criteria[criterion]?.[category];
      if (!cell) return `<td class="na">–</td>`;
      const selected = state.selectedCell?.criterion === criterion && state.selectedCell?.category === category ? " selected" : "";
      return `<td class="cell${selected}" style="${cellColor(cell)}" data-criterion="${criterion}" data-category="${category}">
        ${formatRatio(cell)}</td>`;
    });
    return `<tr><td>${escapeHtml(criterion)}</td>${cells.join("")}</tr>`;
  });
  return `<table class="heatmap">${header}${rows.join("")}</table>`;
}

function renderCaseList(shown) {
  if (!state.selectedCell) {
    return `<p class="muted small">Click a cell to see its cases, with the judge's reasons for each failure.</p>`;
  }
  const { criterion, category } = state.selectedCell;
  const cases = shown.cases.filter((item) => item.category === category);
  const rows = cases.map((item) => {
    return `<tr class="case-row" data-case="${item.case_id}">
      <td>${item.case_id}${item.held_out ? ' <span class="label">held out</span>' : ""}</td>
      <td>${pill(item.passed ? "pass" : "fail", item.passed ? "pass" : "fail")}</td>
      <td>${escapeHtml(item.question)}</td>
      <td>${item.failed_criteria.map((failed) => (failed.name === criterion ? `<strong>${escapeHtml(failed.name)}</strong>` : escapeHtml(failed.name))).join(", ")}</td></tr>`;
  });
  return `<h3>${escapeHtml(CATEGORY_LABELS[category])} · ${escapeHtml(criterion)} · ${escapeHtml(shown.prompt_version)}</h3>
    <table><tr><th>Case</th><th></th><th>Question</th><th>Failed criteria</th></tr>${rows.join("")}</table>`;
}

// Full category name, e.g. "partially covered"; the heatmap uses the short labels.
function categoryName(category) {
  return category.replaceAll("_", " ");
}

// The test-set categories: assigned by hand, they say what the assistant should do.
function renderCategoryGuide(guide) {
  const rows = guide.categories.map((item) => {
    const name = categoryName(item.category);
    const column = CATEGORY_LABELS[item.category] !== name ? ` <span class="muted small">column “${escapeHtml(CATEGORY_LABELS[item.category])}”</span>` : "";
    const heldOut = item.held_out ? ` <span class="muted small">(${item.held_out} held out)</span>` : "";
    return `<tr><td>${escapeHtml(name)}${column}</td><td>${item.questions}${heldOut}</td>
      <td><em>${escapeHtml(item.example)}</em></td><td>${escapeHtml(item.should)}</td></tr>`;
  });
  return `<div class="panel"><h3>Test set categories</h3>
    <p class="muted small">${escapeHtml(guide.categories_intro)}</p>
    <table><tr><th>Category</th><th>Questions</th><th>Example</th><th>The assistant should</th></tr>${rows.join("")}</table></div>`;
}

// What each criterion checks, who checks it and on which categories of questions.
function renderCriterionGuide(guide) {
  const everyCategory = guide.categories.length;
  const rows = guide.criteria.map((item) => {
    const checkedOn = item.categories.length === everyCategory ? "every question" : item.categories.map(categoryName).join(" · ");
    const kind = `<span class="kind ${item.checked_by === "judge" ? "model" : "code"}">${escapeHtml(item.checked_by)}</span>`;
    // The well-known RAG metric beside the name, which stays as in the heatmap.
    const knownAs = item.known_as ? ` <span class="muted small">≈ ${escapeHtml(item.known_as)}</span>` : "";
    return `<tr><td><code>${escapeHtml(item.name)}</code>${knownAs}</td><td>${kind}</td>
      <td>${escapeHtml(checkedOn)}</td><td>${escapeHtml(item.passes_when)}</td></tr>`;
  });
  return `<div class="panel"><h3>What each criterion checks</h3>
    <p class="muted small">${escapeHtml(guide.criteria_intro)} ${decisionChips(["D-037"])}</p>
    <table><tr><th>Criterion</th><th>Checked by</th><th>Checked on questions that are…</th><th>Passes when</th></tr>${rows.join("")}</table>
    ${guide.criteria_notes.map((note) => `<p class="muted small">${escapeHtml(note)}</p>`).join("")}</div>`;
}

function renderEvaluation() {
  const evaluation = state.evaluation;
  if (!evaluation.milestones.length) {
    $("#evaluation-content").innerHTML = `<p class="muted">No milestone yet: run <code>python -m offline.run_evaluation --milestone &lt;name&gt;</code>.</p>`;
    return;
  }
  const shown = latestMilestone();
  const metric = (label, cell, source) => `<div class="metric"><div class="label">${label}</div>
    <div class="value">${cell.passed}<span class="muted small"> / ${cell.checked} · ${Math.round((100 * cell.passed) / cell.checked)}%</span></div>
    ${source ? `<div class="muted small"><code>${source}</code></div>` : ""}</div>`;
  const milestoneRows = evaluation.milestones
    .map((milestone) => `<tr><td>${escapeHtml(milestone.prompt_version)}</td><td>${milestone.created_at.slice(0, 10)}</td><td>${escapeHtml(milestone.answer_model)}</td>
      <td>${formatRatio(milestone.development)}</td><td>${formatRatio(milestone.held_out)}</td></tr>`)
    .join("");

  $("#evaluation-content").innerHTML = `
    <div class="metrics">
      ${metric(`Development cases passed · ${escapeHtml(shown.prompt_version)}`, shown.development)}
      ${metric(`Held-out cases passed · ${escapeHtml(shown.prompt_version)}`, shown.held_out)}
    </div>
    <div class="metrics">
      ${HEADLINE_CRITERIA.map(([label, criterion]) => metric(label, sumCriterion(shown, criterion), criterion)).join("")}
      ${metric("Retrieval hit@1", shown.retrieval_hit_at_1, "")}
    </div>
    <div class="panel"><p class="muted small">Answers that passed each criterion, development and held out together. A case passes only if all its criteria pass. ${decisionChips(["D-037"])}</p>
      ${renderHeatmap(shown)}
      <div id="case-list">${renderCaseList(shown)}</div>
    </div>
    ${renderCategoryGuide(evaluation.guide)}
    ${renderCriterionGuide(evaluation.guide)}
    <div class="panel"><h3>Milestones</h3>
      <table><tr><th>Prompt</th><th>Date</th><th>Answer model</th><th>Development</th><th>Held out</th></tr>${milestoneRows}</table>
    </div>`;
}

function openCase(caseId) {
  const shown = latestMilestone();
  const item = shown.cases.find((entry) => entry.case_id === caseId);
  const failures = item.failed_criteria.length
    ? `<ul>${item.failed_criteria.map((failed) => `<li><strong>${escapeHtml(failed.name)}</strong>: ${escapeHtml(failed.reason)}</li>`).join("")}</ul>`
    : `<p>All criteria passed.</p>`;
  openDialog(
    `${item.case_id} · ${CATEGORY_LABELS[item.category]}`,
    `<p><em>${escapeHtml(item.question)}</em></p>
     <p>${pill(item.passed ? "pass" : "fail", item.passed ? "pass" : "fail")} ${outcomePill(item.outcome)} in ${escapeHtml(shown.prompt_version)}</p>
     <h3>Answer</h3>${renderMarkdown(item.answer_text)}
     <h3>Failed criteria</h3>${failures}`,
  );
}

// ---------- decisions ----------

async function loadDecisions() {
  try {
    const decisions = await callApi("/v1/demo/decisions");
    state.decisions = Object.fromEntries(decisions.map((decision) => [decision.id, decision]));
  } catch {
    state.decisions = {};
  }
}

function openDecision(id) {
  const decision = state.decisions[id];
  if (!decision) {
    openDialog(id, `<p class="muted">This decision is not in DECISIONS.md.</p>`);
    return;
  }
  openDialog(`${decision.id} — ${decision.title}`, renderMarkdown(decision.body));
}

function openDialog(title, bodyHtml) {
  $("#dialog-title").textContent = title;
  $("#dialog-body").innerHTML = bodyHtml;
  const dialog = $("#detail-dialog");
  if (!dialog.open) dialog.showModal();
  $("#dialog-body").scrollTop = 0;
}

// ---------- events ----------

document.addEventListener("click", (event) => {
  const target = event.target.closest("button, [data-message], td.cell, tr.case-row");
  if (!target) return;
  if (target.dataset.decision) {
    event.stopPropagation();
    openDecision(target.dataset.decision);
  } else if (target.dataset.view) {
    showView(target.dataset.view);
  } else if (target.dataset.runScenario) {
    // A scenario starts a new chat, so no earlier question leaks into its history.
    const scenario = findScenario(target.dataset.runScenario);
    showView("chat");
    newChat();
    showCaseHistory(scenario);
    askQuestion(scenario.question, scenario.simulate, scenario);
  } else if (target.dataset.replayScenario) {
    const scenario = findScenario(target.dataset.replayScenario);
    showView("chat");
    newChat();
    showCaseHistory(scenario);
    replayRecorded(scenario);
  } else if (target.dataset.editMessage) {
    startEditing(Number(target.dataset.editMessage));
  } else if (target.dataset.message) {
    state.selectedMessage = Number(target.dataset.message);
    renderChat();
  } else if (target.dataset.criterion) {
    state.selectedCell = { criterion: target.dataset.criterion, category: target.dataset.category };
    renderEvaluation();
  } else if (target.dataset.case) {
    openCase(target.dataset.case);
  }
});

document.addEventListener("change", (event) => {
  if (event.target.id === "under-the-hood") {
    $("#chat-layout").classList.toggle("trace-hidden", !event.target.checked);
  }
});

$("#ask-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("#question").value.trim();
  const error = $("#ask-error");
  if (!question) {
    error.textContent = "Write a question first.";
    error.hidden = false;
    return;
  }
  error.hidden = true;
  if (state.editingMessage !== null) {
    // Drop the replaced turn and every turn after it.
    state.messages = state.messages.slice(0, state.editingMessage);
    stopEditing();
  }
  askQuestion(question, $("#simulate").value, null);
  $("#question").value = "";
});

$("#question").addEventListener("input", () => {
  $("#ask-error").hidden = true;
});

$("#question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#ask-form").requestSubmit();
  }
});

$("#dialog-close").addEventListener("click", () => $("#detail-dialog").close());

$("#new-chat").addEventListener("click", newChat);

$("#cancel-edit").addEventListener("click", () => {
  stopEditing();
  $("#question").value = "";
});

loadDecisions();
loadScenarios();
