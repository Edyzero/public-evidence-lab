# Local operations

[Documentation index](index.md) · [Quickstart](../README.md) · [Architecture](architecture.md)

Use Python 3.12 and `uv sync --locked`. The resolver-generated `uv.lock` contains compatible
versions and distribution hashes. Dependency installation is an explicit network setup step.
After installation, invoke the environment executables directly or use `uv run --offline --no-sync`.
Do not add private documents or credentials. The process is an educational single-user local app.

## Fixture demo and configuration

```sh
evidence-lab demo
evidence-lab --state state-experiment demo --port 8766
evidence-lab ask "What is beacon batch limit?" --retrieval hybrid
evidence-lab ask "What is opal retry limit?" --review
```

The server defaults to `127.0.0.1`. The population launcher accepts `--listen-host 0.0.0.0`
for container networking; keep its published port bound to host loopback. Host validation
remains restricted to localhost, loopback, and the test client. Runtime settings are explicit
CLI arguments; there is no ambient cloud API key lookup. Supported retrieval modes are bm25,
dense and hybrid; supported generation modes are fixture, population and local-model. The HTTP request
also accepts `timeout_seconds` (positive, at most 120; default 20).

The browser displays evidence, exact quotes/offsets, source links, revision, encoder, generation
mode and sanitized trace. Its review checkbox and approval button authorize precisely the
displayed digest. Export then creates fresh JSON and Markdown files under
`state/exports/<random-report-id>/`. No output filename comes from the model or question.
Exports never overwrite another report. Changed evidence or answer requires a new query/review.

CLI `--review` prints the complete response and asks the user to type the full digest before
approval and export. Ordinary `ask` only prints a response; it does not approve anything.
Reports from automated tests are test artifacts, not real human approvals.

## API example

The UI embeds a process-scoped CSRF token. All POSTs need it. This original example is checked
against the local test API by the suite; it is not a captured production interaction:

```python
import re
import httpx

with httpx.Client(base_url="http://127.0.0.1:8766", trust_env=False) as client:
    html = client.get("/").text
    token = re.search(r'name="lab-token" content="([^"]+)"', html).group(1)
    result = client.post(
        "/api/ask",
        headers={"X-Lab-Token": token},
        json={"query": "What is beacon batch limit?", "retrieval": "bm25", "generation": "fixture"},
    ).json()
    print(result["status"], result["answer"])
```

Do not automate a positive review in a real user workflow. The separate API routes are
`POST /api/review/{request_id}` with `{digest, approve}` and `POST /api/export/{request_id}`.
The graph has no access to those operations as tools.

## Public corpus setup

```sh
evidence-lab --state state-python acquire --allow-download
evidence-lab --state state-python rebuild --profile python-tutorial
evidence-lab --state state-python demo
```

Only the approved exact Tutorial chapter and notices are fetched. Preserve the supplied
licenses if sharing samples or derived reports. The guaranteed fixture extractor does not
understand arbitrary Python prose; the public profile primarily supports evidence inspection
until a separately verified local generator is configured. Public QA quality is NOT_TESTED.

To use the already supplied public sample without downloading, copy the four original
artifact files from `third_party/python-3.12.8` into
`state-python/downloads/python-3.12.8`, then run its rebuild command. Hash validation is identical.

## Local model opt-in — unavailable until verified

No model is selected, downloaded, or licensed on the user's behalf. Before setup, review the
**exact checkpoint** and source license, including quantization/conversion lineage and any
underlying model conditions. Record all required ledger fields from verified sources. Do not
copy an example license identifier or pretend the runtime's license covers weights.

1. Select and review a generation checkpoint and configure an already installed Ollama runtime
   on numeric loopback (`http://127.0.0.1:11434`). Downloads, if permitted by its verified rights,
   are a separate explicit user setup action outside this app. There is no pull endpoint here.
2. Copy `config/model-ledger.example.json` to an ignored local file and complete it. Set
   `purpose` to `generation`, `status` to `VERIFIED` only after review, `revision` to the exact
   installed tag and `sha256` to the model manifest digest reported by `/api/tags`.
3. Copy `config/local-model.example.json` to the same ignored local directory and set its tag,
   numeric loopback URL and relative ledger filename. Start with `evidence-lab demo --model-config
   state/local-model.json`, then explicitly select Local model in the UI.

The transport checks installed tag/digest before every request. It does not follow redirects
or proxies. Missing model/runtime, unverified ledger, wrong digest or missing optional dependency
produces MODEL_NOT_AVAILABLE; no fixture answer is substituted. A local runtime could itself
be configured to proxy requests elsewhere: inspect that runtime separately and use an egress
firewall when strict isolation matters. The app supports no cloud endpoint.

For the separate integration test, set `EVIDENCE_LAB_MODEL_CONFIG` to that explicit config path
and run `pytest -m local_model -q`. Without it the real test is skipped with NOT_TESTED.

For learned embeddings, separately review the exact embedding weights; install optional
software with `uv sync --locked --extra semantic`. Supply a complete local safetensors model
tree (no pickle/bin/pt or custom remote code). Its ledger `purpose` is `embedding`; `sha256`
is SHA-256 of canonical JSON of sorted `(relative POSIX path, file SHA-256)` pairs. The loader
checks that tree, forces `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`, and passes
`local_files_only=True`, `trust_remote_code=False`, CPU and safetensors settings.

```sh
evidence-lab evaluate --split heldout --output reports/semantic-separate --semantic-directory models/selected --semantic-ledger state/embedding-ledger.json
```

This optional command is **NOT_RUN** here; its paths refer to administrator-selected files,
not a recommended or preverified checkpoint. Keep the ledger outside the hashed model tree.

## Rebuild, recovery and troubleshooting

`evidence-lab rebuild --profile fixture` restores the shipped original fixture corpus in the
selected state directory. Rebuilds replace changed/deleted documents consistently and are
idempotent for unchanged content. The old snapshot survives a failed transaction. Old approvals
are invalid after a revision change; rerun the query.

Vector caches are revision-bound and contain no pickle. If an archive is corrupt, stop the
server and remove only the generated `state/vectors` directory; the next dense query rebuilds it.
If the SQLite file is damaged, preserve it for diagnosis, select a new empty `--state` directory
and rebuild from the known fixtures or approved manifest. Never use an unknown pickle/index.

Checkpoints and the last 100 sessions live in memory. Restart or eviction discards pending
approvals; durable cross-process resume is not implemented. SQLite documents and reviewed
exports persist. There is no database service, account system, concurrent multi-user isolation
or production backup automation.

INVALID_TOOL means a denied action or bad arguments, not permission to expand the allowlist.
CIRCUIT_BREAKER means the bounded graph/tool ceiling stopped progress. TIMEOUT means the active
deadline was exceeded. RETRY_EXHAUSTED means one retry already failed. EMPTY_EVIDENCE and
ABSTAIN are intentional outcomes. CONFLICT requires inspection and remains in exports.

On Windows, asyncio needs its internal loopback socket pair even for the in-process HTTP tests.
A sandbox that prohibits that OS primitive may hang before any application request. Run that
test in an environment permitting local socket pairs; the fixture still blocks application
network calls. Do not disable the network-denial fixture to make tests pass.


## Public developer onboarding profile

The pinned Python 3.12.8 Tutorial profile now includes controlflow, datastructures,
errors, modules, and inputoutput. Each original RST artifact has its own URL, retrieval
time, byte count, and SHA-256 in the acquisition manifest. PSF-2.0 covers documentation;
code examples also offer 0BSD. All original license and copyright notices are retained.
The normalized indexed view converts headings and whitespace; original bytes remain intact.
Run `python tools/public_demo.py` from the repository for the isolated public index and
loopback evidence-inspection UI on port 8766. No model weights or public QA labels are included.


## Population and semantic setup

The current executable setup and model/encoder commands are in the [README](../README.md).
Population state is isolated under state/population-demo. The source checkout is required
for its bundled data and launcher; installing only the wheel is insufficient.

## Prerequisites and clean process checks

```powershell
uv sync --locked
uv run --offline --no-sync python tools/doctor.py
uv run --offline --no-sync python tools/doctor.py --model-config config/llama3.2-local.json --probe-model
uv run --offline --no-sync python tools/smoke_demo.py
```

The doctor verifies SQLite FTS5, source hashes and rights, writable state, dependency versions,
and optionally the exact installed model digest. It never downloads models. A model mismatch
requires installing the specified model or creating a separately reviewed configuration and
rights ledger; do not bypass digest validation. `uv sync --locked --extra semantic` installs
embedding dependencies; `tools/setup_embeddings.py --allow-download` performs explicit model setup.

## Container execution

```sh
docker build --target runtime -t public-evidence-lab:portfolio .
docker run --rm -p 127.0.0.1:8767:8766 public-evidence-lab:portfolio
```

Open <http://127.0.0.1:8767>. The image uses a digest-pinned Python base, a non-root user,
and locked application dependencies. The default image provides numeric mode, not model weights.
For local Llama + MiniLM use the native setup in the README. Container-to-host model networking
is deliberately not enabled by weakening the loopback-only model transport.
The image can run without external networking when testing from inside the container:

```sh
docker build --target verification -t public-evidence-lab:verification .
docker run --rm --network none public-evidence-lab:verification
docker run --rm --network none public-evidence-lab:verification /app/.venv/bin/python tools/smoke_demo.py --output /tmp/startup.json
```

`/health` reports process/corpus readiness, not proof of model connectivity. The doctor performs
an explicit model probe. The container health check uses the same endpoint.

## State, concurrency and failure behavior

Requests are serialized by a process-local lock. Responses expose queue, execution, and total
milliseconds; the operations benchmark measures this limitation rather than claiming scaling.
Pending and approved in-memory sessions cannot be resumed after restart. Old approval tokens
are rejected; already exported reports remain on disk. Use `--state-dir` for a chosen local
state directory. Container state is ephemeral unless a volume is mounted at `/app/state`.
This project does not promise durable workflow resumption or multi-user authentication.

If a port is occupied, select `--port 8767`. If a model is unavailable, numeric mode remains
available; model mode fails explicitly. If metadata hashes change, restore the retained snapshot
or explicitly reacquire and review a new version; historical reports refer to their original hash.

See [operations measurements](../reports/operations.json), [Linux checks](../reports/linux-validation.json),
and the [external user-test protocol](user-test-protocol.md).
