# PermitRAG

A local, permission-aware document question-answering application built with Python, Ollama and Qdrant. Identity comes from password-authenticated signed tokens. Current account records determine which document passages may reach the model.

**Current audit: 9 November 2026.** Read the [audit](docs/audit-2026-11-09/AUDIT.md), [execution guide](docs/audit-2026-11-09/EXECUTION_GUIDE.md), and [acceptance scorecard](docs/audit-2026-11-09/scorecard.json). The local release meets 34/40 gates (85%). Public deployment is not complete. The latest live quality run was 19/20 due to an Ollama service error; independent HTTP lifecycle checks passed. Older reports are historical evidence.

## Implemented

- Password login, 15-minute browser sessions, logout, and persistent token/account revocation.
- Role, department and clearance filtering before retrieval, followed by an independent authorization check.
- Explicit company-wide CEO document access and a separate administrator allowlist.
- Account creation, access changes, password reset, disable, and document administration.
- Reviewed Markdown, bounded whole-section chunks, exact section lookup and dense vector retrieval.
- Model selection of source IDs, then short model-written answers with per-sentence citations. Code rejects any sentence whose names, numbers or citations are not in its cited source, and falls back to intact source excerpts.
- Three-question follow-up context with account binding and stale-response protection.
- Source fingerprints, verified index rebuilds, diagnostics, evaluation and backup/restore tools.
- Browser, CLI and MCP entry points; security, protocol, UI-behavior and live HTTP tests.

## Actual stack and limits

Python 3.12, plain HTML/CSS/JavaScript, Qdrant local storage, Ollama bge-m3 embeddings (1024 dimensions) and qwen3.5:4b source selection. Account records use JSON; revocation uses SQLite. There is no FastAPI, React, Next.js or PostgreSQL application layer.

This is a loopback-only, serialized application, not a production hosting server. It accepts Markdown, not PDFs/OCR. It does not implement legal applicability reasoning, general PII redaction, public registration or persistent chat history. Source excerpts can still be irrelevant, outdated or contradictory; no zero-hallucination guarantee is made.

## Quick start (new computer)

Needs Windows, Python 3.12, Git and Ollama. Open the Ollama app first.

```powershell
git clone https://github.com/Dhaneshwarx/PermitRAG.git
cd PermitRAG
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
ollama pull bge-m3
ollama pull qwen3.5:4b
python -m src.ingest
python -m src.setup_password Premkumar
python -m src.web_server
```

Open http://127.0.0.1:8000 and sign in as `Premkumar`. This uses the sample documents in `data/`. Private company workspaces and passwords are never stored in Git. Full guide: [docs/RUNNING.md](docs/RUNNING.md).

## Start an existing company workspace

```powershell
cd C:\Users\Dhanesh\PermitRAG
.\start-company.cmd
```

Open [PermitRAG](http://127.0.0.1:8000/) and confirm the header says PermitRAGPrivate. Use your existing company password; no default password is shipped. `start-practice.cmd` selects a separate fictional permit workspace whose passwords may differ.

If the audit's background server is already running, use it or stop that recorded server before starting another:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\stop_background_server.ps1
```

For another existing workspace, use `python run_web_server.py --workspace` with its absolute folder path. See [the running manual](docs/RUNNING.md) for installation and password setup. Install Python 3.12, Node 22+ for interface tests, Ollama with both models, and Python packages from `requirements.lock`. Keep private workspaces outside the repository.

## Four-member company

| User | Department | Role | Clearance |
| --- | --- | --- | ---: |
| Dhanesh | Executive | CEO | 3 |
| Deepak | HR | HR Manager | 2 |
| Arjun | Engineering | Engineer | 2 |
| Kavin | Engineering | Intern | 0 |

Company-wide CEO reading requires the exact workspace policy `{"ceo_company_access": true}`. It does not grant administrator operations. Administrator membership is separate in `data/admins.json`. Claims in questions never change access.

The repository's default six-person dataset remains a synthetic regression fixture. Do not copy it over the four-member private workspace. The [proposed 24-document pack](examples/four-member-team/reviewed-docs/README.txt) resolves older sample staff assignments after review.

## Index and diagnostics

Stop other processes using the workspace index before rebuilding:

```powershell
$env:PERMITRAG_WORKSPACE = "C:\Users\Dhanesh\PermitRAGPrivate"
.\.venv\Scripts\python.exe -m src.ingest
.\.venv\Scripts\python.exe -m src.doctor --workspace "$env:PERMITRAG_WORKSPACE"
```

The saved source fingerprint must match current Markdown and no pending-change marker may exist. Failed rebuilds leave questions blocked. Rebuilding removes every old point while retaining the collection, avoiding a reproduced Windows SQLite-handle failure. Manual document changes require rebuilding too.

## Tests

```powershell
Remove-Item Env:PERMITRAG_WORKSPACE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tests.run_all
```

The [evaluation manual](docs/WORKSPACE_EVALUATION.md) explains the 20-question company key. `tests.test_e2e_live` tests real HTTP/password/model/account/document behavior in a disposable copy with generated passwords. Exact commands, failing results and acceptance gates are in the audit guide. CI runs offline checks on Windows and Linux; the new local code still needs publication and green CI for its own commit.

## Security and recovery boundaries

Passwords use PBKDF2-HMAC-SHA256 with 600,000 iterations and random salts. The owner's local 3-20 character policy is retained; public deployment requires stronger controls. New signed tokens include a random session identifier to separate same-second logins. Permissions always come from user records.

Normal missing and restricted questions share the same refusal. Runtime/model failures return generic HTTP 503 errors. Keys, logs and vector data are ignored by Git. Audit logs can contain question text; there is no general PII redactor or tamper-proof retention system.

Backups include documents, account records and password hashes, but omit signing keys, sessions, audit history and the index. Restore into a new directory, rebuild, then sign in again. Backups are private and unencrypted. Qdrant local mode permits only one process at a time; public hosting needs a different deployment design.

See [the portfolio guide](docs/PORTFOLIO.md) for accurate resume wording. Report evaluation date, dataset size, failures and latency with any score. Do not present synthetic material as real company records or a deployed regulatory system.
