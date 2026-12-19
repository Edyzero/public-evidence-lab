"use strict";
const $ = id => document.getElementById(id);
let current = null;
let version = 0;
const token = document.querySelector('meta[name="lab-token"]').content;
async function post(path, body) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json", "X-Lab-Token": token}, body: JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "INVALID_REQUEST");
  return data;
}
function reset() {
  version++;
  current = null;
  for (const link of $("downloads").querySelectorAll("a")) URL.revokeObjectURL(link.href);
  for (const id of ["answer", "claims", "evidence", "metadata", "trace"]) $(id).replaceChildren();
  $("status").textContent = "Ready to search.";
  $("ask").disabled = false;
  $("review-check").checked = false;
  ["review-check", "approve", "export"].forEach(id => $(id).disabled = true);
  $("downloads").replaceChildren(); $("export-status").textContent = "";
}
function display(data) {
  current = data;
  $("status").textContent = data.status + " · Review: " + data.review_state;
  $("answer").textContent = data.answer ? data.answer.text : "Retrieved passages for inspection. No generated answer or semantic support claim.";
  $("metadata").textContent = `${data.retrieval} | ${data.encoder} | ${data.generation}\nCorpus: ${data.revision}`;
  $("claims").replaceChildren();
  if (data.answer?.kind === "local-model") {
    const coverage = document.createElement("p");
    coverage.className = "hint";
    coverage.textContent = data.status === "OK"
      ? "The model checked its own draft. Verify each claim against the linked evidence."
      : "Inspect the retrieved sources before drawing conclusions.";
    $("claims").append(coverage);
  }
  for (const [index, claim] of (data.answer?.claims || []).entries()) {
    const item = document.createElement("div");
    item.className = "claim";
    const label = document.createElement("strong");
    label.textContent = "Claim " + (index + 1);
    const statement = document.createElement("p");
    statement.textContent = claim.text;
    item.append(label, statement);
    for (const id of claim.citation_ids) {
      const position = data.evidence.findIndex(e => e.chunk_id === id);
      if (position < 0) continue;
      const link = document.createElement("a");
      link.href = "#source-" + (position + 1);
      link.textContent = "Read source " + (position + 1);
      item.append(link);
    }
    item.append(claim.support === "EXACT_QUOTE" ? "Quoted wording" : "Model assessment");
    $("claims").append(item);
  }
  if (data.assessment?.facts?.length) {
    const details = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = "Model coverage check";
    details.append(title);
    for (const [index, fact] of data.assessment.facts.entries()) {
      const row = document.createElement("p");
      const review = data.assessment.draft_review?.facts?.find(f => f.fact_id === "F" + (index + 1));
      row.textContent = fact.fact + " · " + (fact.missing_information || (review ? (review.answered ? "Assessed as answered" : "Incomplete") : "Unreviewed"));
      details.append(row);
    }
    $("claims").append(details);
  }
  if (data.requested_generation && data.requested_generation !== data.generation) {
    $("metadata").textContent += "\nNumerical request handled with validated source-record arithmetic.";
  }
  $("trace").textContent = JSON.stringify(data.trace, null, 2);
  $("evidence").replaceChildren();
  for (const [i, evidence] of data.evidence.entries()) {
    const card = document.createElement("article");
    card.id = "source-" + (i + 1);
    const heading = document.createElement("h3"); heading.textContent = "Source " + (i + 1) + " · " + `${evidence.document_id} / ${evidence.section}`;
    const meta = document.createElement("p"); meta.className = "hint";
    meta.textContent = `Chunk ${evidence.chunk_id} · characters ${evidence.start}–${evidence.end} · score ${evidence.score.toFixed(5)} (not confidence)`;
    const snippet = document.createElement("pre"); snippet.textContent = evidence.text;
    const link = document.createElement("a"); link.textContent = "Inspect normalized source";
    link.href = "/api/documents/" + encodeURIComponent(evidence.document_id); link.target = "_blank"; link.rel = "noopener";
    card.append(heading, meta, snippet, link);
    if (evidence.source_url && /^https:\/\/(github\.com|raw\.githubusercontent\.com|docs\.python\.org|data\.worldbank\.org|api\.worldbank\.org)\//.test(evidence.source_url)) {
      const original = document.createElement("a"); original.textContent = "Original public source";
      original.href = evidence.source_url; original.target = "_blank"; original.rel = "noreferrer noopener"; card.append(original);
    }
    const citations = (data.answer?.citations || []).filter(c => c.chunk_id === evidence.chunk_id);
    if (citations.length) card.classList.add("cited");
    for (const cite of citations) {
      if (cite.quote === evidence.text) {
        meta.textContent = "CITED · " + meta.textContent;
        continue;
      }
      const cited = document.createElement("p"); cited.className = "citation";
      cited.textContent = `CITED [${cite.start}:${cite.end}]: ${cite.quote}`; card.append(cited);
    }
    $("evidence").append(card);
  }
  $("review-check").disabled = data.review_state !== "PENDING";
}
$("query-form").addEventListener("submit", async event => {
  event.preventDefault(); reset(); $("ask").disabled = true; $("status").textContent = "Retrieving…";
  const pending = version;
  try { const data = await post($("generation").value === "evidence" ? "/api/search" : "/api/ask", {query: $("query").value, retrieval: $("retrieval").value, generation: $("generation").value === "evidence" ? "fixture" : $("generation").value}); if (pending === version) display(data); }
  catch (error) { if (pending === version) $("status").textContent = error.message; }
  finally { if (pending === version) $("ask").disabled = false; }
});
$("review-check").addEventListener("change", () => $("approve").disabled = !$("review-check").checked);
$("approve").addEventListener("click", async () => {
  const pending = version;
  $("approve").disabled = $("review-check").disabled = true;
  try { const data = await post("/api/review/" + current.request_id, {digest: current.review_digest, approve: true}); if (pending !== version) return; display(data); $("export").disabled = false; }
  catch (error) { if (pending === version) $("export-status").textContent = error.message + " — run a fresh query and review again."; }
});
$("export").addEventListener("click", async () => {
  const pending = version;
  $("export").disabled = true;
  try {
    const result = await post("/api/export/" + current.request_id, {});
    if (pending !== version) return;
    $("export-status").textContent = "Saved in the local export directory · " + result.report_id;
    for (const [key, extension, type] of [["json", "json", "application/json"], ["markdown", "md", "text/markdown"]]) {
      const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([result[key]], {type}));
      link.download = "reviewed-report." + extension; link.textContent = "Download " + extension.toUpperCase(); $("downloads").append(link);
    }
  } catch (error) { if (pending === version) $("export-status").textContent = error.message; }
});

function updateRetrievalControl() { reset(); if ($("generation").value === "population") $("retrieval").value = "bm25"; $("retrieval").disabled = $("generation").value === "population"; $("retrieval").options[0].value = "bm25"; $("retrieval").options[0].textContent = $("generation").value === "population" ? "Exact population records" : "bm25"; }
$("generation").addEventListener("change", updateRetrievalControl);
$("query").addEventListener("input", reset);
$("retrieval").addEventListener("change", reset);
updateRetrievalControl();

if ($("generation").querySelector('option[value="population"]')) {
  for (const [label, query, mode] of [
    ["Compare population", "Compare China and India in 2024", "population"],
    ["Search methodology", "How is population density calculated?", "evidence"],
    ["Explain the methodology", "How do population total and population density differ?", "local-model"],
    ["Try an unsupported year", "India population 2099", "population"]
  ]) {
    const button = document.createElement("button");
    button.type = "button"; button.textContent = label;
    button.disabled = $("generation").querySelector(`option[value="${mode}"]`).disabled;
    button.addEventListener("click", () => {
      $("query").value = query; $("generation").value = mode;
      if (mode === "local-model") $("retrieval").value = "hybrid";
      updateRetrievalControl(); $("query").focus();
    });
    $("guided-examples").append(button);
  }
}
