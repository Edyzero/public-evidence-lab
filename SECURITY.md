# Security and privacy boundaries

[Documentation](docs/index.md) · [Architecture](docs/architecture.md)

The population demo is a single-user local application. The [filing explorer](README.md#try-the-filing-explorer) runs on a separate loopback port with two HTTP Basic roles. It requires distinct passwords in the environment. Both roles see all notes, including historical versions. Only the editor can publish a note, and the server rejects stale edits. This is a shared local workspace. Do not publish its port, use confidential material or reuse these passwords elsewhere.
It makes no compliance, isolation, production-readiness or adversarial-robustness claim.

Untrusted inputs include questions, public documents, retrieved snippets, model responses,
tool arguments and browser requests. Prompt injection is handled by keeping documents as data,
using strict schemas and an exact two-tool allowlist, restricting reads to retrieved IDs,
bounding work, validating citations and requiring an independent human export action.
The fixture extractor ignores fenced examples. Local-model prompts say to ignore document
instructions, but that prompt alone is not a security boundary: deterministic tool enforcement
and the export gate are. A local model can still produce misleading, structurally valid text.

The server defaults to loopback (the container launcher can bind all container interfaces),
validates Host, requires a per-process anti-CSRF token for writes,
sets a restrictive same-origin content policy, and renders untrusted text using `textContent`.
No remote scripts, analytics, fonts or cloud model SDK are used. The local runtime is trusted
to remain local; an administrator could configure it to forward traffic, which this app cannot
verify. Same-machine malware or a malicious local administrator can bypass these controls.

Requests and evidence remain in memory and SQLite as described in the architecture. Traces
omit raw queries/documents and exception messages; Uvicorn access logging and inherited hosted
tracing are disabled. Process checkpoints retain unsanitized state until exit/eviction.
Reviewed reports intentionally contain their answer and evidence. Use public/synthetic inputs
only; do not enter secrets or private organizational content.

Acquisition is setup-only, opt-in, allowlisted, size-limited and hash-pinned. It never crawls links.
Runtime fixture code needs no network. Semantic loaders force offline local files and disable
remote code/pickle weights. NumPy archives load with `allow_pickle=False`. Administrative config,
model directories and state roots must be trusted local paths; the app is not a filesystem sandbox.

Dependency installation executes third-party packaging code. The lockfile pins resolution and
hashes but is not proof of safety. Optional semantic packages add a large dependency surface.
License metadata collection is not a vulnerability scan. Review updates, run offline tests,
and audit dependencies independently before any real release.

To report a vulnerability, open an issue asking for a private contact. Leave out exploit
details and personal data.
