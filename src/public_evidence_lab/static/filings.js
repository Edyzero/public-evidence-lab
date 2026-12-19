"use strict";
const byId = id => document.getElementById(id);
const token = document.querySelector('meta[name="lab-token"]').content;
const editor = document.body.dataset.role === "editor";
let loaded = null;
let searchId = 0;
let historyId = 0;
async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method, headers: {"X-Lab-Token": token, "Content-Type": "application/json"},
    body: body ? JSON.stringify(body) : undefined
  });
  if (!response.ok) throw new Error(response.status === 409
    ? "Note changed or invalid. Keep a copy of your edits and reload its history."
    : "Request failed. Check your permissions and input.");
  return response.json();
}
function article(title, text) {
  const block = document.createElement("article");
  const heading = document.createElement("h3");
  const contents = document.createElement("pre");
  heading.textContent = title; contents.textContent = text;
  block.append(heading, contents);
  return block;
}
byId("search").onsubmit = async event => {
  event.preventDefault();
  const id = ++searchId;
  byId("results").replaceChildren();
  byId("status").textContent = "Searching…";
  try {
    const {evidence} = await api("/api/search", "POST", {
      query: byId("query").value, retrieval: byId("retrieval").value
    });
    if (id !== searchId) return;
    byId("status").textContent = evidence.length + " ranked passages";
    for (const passage of evidence) {
      const note = passage.document_id.startsWith("note-");
      const title = note ? "Analyst note · " + passage.document_id : passage.section;
      const card = article(title, passage.text);
      if (!note && passage.source_url?.startsWith("https://www.sec.gov/Archives/edgar/")) {
        const link = document.createElement("a");
        link.textContent = "Read Form 10-K on SEC EDGAR";
        link.href = passage.source_url; link.target = "_blank"; link.rel = "noopener noreferrer";
        card.append(link);
      }
      byId("results").append(card);
    }
  } catch (error) { if (id === searchId) byId("status").textContent = error.message; }
};
function resetNote() {
  historyId++;
  loaded = null;
  byId("write").hidden = true;
  byId("history").replaceChildren();
  byId("message").textContent = "";
}
byId("key").oninput = resetNote;
byId("load").onsubmit = async event => {
  event.preventDefault();
  resetNote();
  const id = historyId;
  const name = byId("key").value;
  try {
    const {versions} = await api("/api/notes/" + name);
    if (id !== historyId) return;
    for (const item of versions) {
      byId("history").append(article(
        "v" + item.version + " · " + item.saved_at_utc + " UTC · " + item.document.title,
        item.document.text
      ));
    }
    byId("message").textContent = versions.length + " saved versions";
    loaded = {name, version: versions[0]?.version || 0};
    byId("title").value = versions[0]?.document.title || "";
    byId("body").value = versions[0]?.document.text || "";
    byId("write").hidden = !editor;
  } catch (error) { if (id === historyId) byId("message").textContent = error.message; }
};
byId("write").onsubmit = async event => {
  event.preventDefault();
  const current = loaded;
  if (!current) return;
  try {
    await api("/api/notes/" + current.name, "PUT", {
      base_version: current.version, title: byId("title").value, text: byId("body").value
    });
    if (current !== loaded) return;
    byId("load").requestSubmit();
    byId("search").requestSubmit();
  } catch (error) { if (current === loaded) byId("message").textContent = error.message; }
};
byId("search").requestSubmit();

