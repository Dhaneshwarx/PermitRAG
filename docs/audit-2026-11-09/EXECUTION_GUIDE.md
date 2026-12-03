# PermitRAG: from the audited state to a finished release

## Start and end

Start with the current repository at `C:\Users\Dhanesh\PermitRAG` and the private company workspace at `C:\Users\Dhanesh\PermitRAGPrivate`. The fixes described in the audit are already written in the repository. Do not replace your saved user records or reset passwords to apply them.

End the local release when all 40 local gates in `scorecard.json` are supported by evidence, all required tests pass, a clean installation works, and the exact reviewed commit has green GitHub CI. Public hosting has a separate 20-gate acceptance extension; it is not completed by this local release.

Complete code is in the repository files and the companion source bundle. There are no stub endpoints or TODO implementations in the supplied fixes. This guide distinguishes tested local code from deployment work that remains unimplemented.

## 0. Prepare and verify the fixed code

Run commands one at a time in PowerShell:

```powershell
cd C:\Users\Dhanesh\PermitRAG
git status --short
.\.venv\Scripts\python.exe --version
node --version
.\.venv\Scripts\python.exe -m pip install --upgrade "pip>=26.2"
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
```

Use Python 3.12 and Node 22 or later. `requirements.lock` pins the audited environment, with pywin32 restricted to Windows. It is a version snapshot, not a hash-verified universal lock or a substitute for testing on another platform.

The website was started in the background during this audit. Before an exclusive index operation, stop that recorded server using:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\stop_background_server.ps1
```

This helper checks the recorded process identity before stopping it. If you started a foreground server yourself, stop it with Ctrl+C in that terminal. Do not close unrelated Python applications. Stop CLI/MCP requests as well while rebuilding or backing up.

## 1. Review and install the coherent company document pack — L38

The proposed files are in `examples\four-member-team\reviewed-docs`. They describe a fictional company, with Deepak owning HR, Arjun owning engineering and mentoring, Kavin doing supervised training, and Dhanesh coordinating strategy/finance/external legal review. The future junior-engineer guide explicitly does not create a fifth active member. Review every Markdown file; do not present synthetic policies as real records.

Create a new backup before applying it:

```powershell
$env:PERMITRAG_WORKSPACE = "C:\Users\Dhanesh\PermitRAGPrivate"
$backupFile = "C:\Users\Dhanesh\PermitRAG\logs\company-before-doc-review-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".zip"
.\.venv\Scripts\python.exe -m src.backup_workspace create --workspace "$env:PERMITRAG_WORKSPACE" --archive "$backupFile"
```

The archive contains documents, account records and password hashes. It is private and unencrypted, and must stay outside Git. Signing keys, sessions, audit logs and the vector index are intentionally omitted. A restored workspace keeps passwords but starts with no old sessions or searchable index. Protect backups with your disk/folder encryption and access controls; this utility is not a compliance archive.

After reviewing the proposed documents, copy only their Markdown files:

```powershell
$proposedDocs = "C:\Users\Dhanesh\PermitRAG\examples\four-member-team\reviewed-docs"
$companyDocs = "C:\Users\Dhanesh\PermitRAGPrivate\data\docs"
Get-ChildItem -LiteralPath $proposedDocs -Filter *.md | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $companyDocs $_.Name) -Force
}
.\.venv\Scripts\python.exe -m src.ingest
if ($LASTEXITCODE -ne 0) { throw "Indexing failed. Do not proceed to acceptance testing." }
.\.venv\Scripts\python.exe -m src.doctor --workspace "$env:PERMITRAG_WORKSPACE"
```

This replaces the 24 matching document names and preserves users, passwords and policy configuration. Unexpected extra Markdown files remain and need review. The proposed pack has 24 valid documents and 86 chunks; the old pack had 84 chunks. Questions fail closed after a manual document change until a successful rebuild publishes a matching source fingerprint.

Completion evidence: no conflicting active staff assignments or placeholder executive text; valid ingestion; reviewed access expectations; saved successful evaluation after this exact corpus change.

## 2. Stabilize the local model and repeat the evaluation — L23

Keep the website stopped for evaluation because Qdrant local mode allows one process to open its store. Verify Ollama and model availability:

```powershell
ollama list
.\.venv\Scripts\python.exe -m src.doctor --workspace "C:\Users\Dhanesh\PermitRAGPrivate"
```

The required models are bge-m3 and qwen3.5:4b. Doctor checks availability, not inference success. If models are missing, run `ollama pull bge-m3` and `ollama pull qwen3.5:4b` individually. Before testing, free sufficient memory using your normal application controls. Do not run indexing, other model benchmarks and the website simultaneously.

Run three complete evaluations, each into a new output folder:

```powershell
1..3 | ForEach-Object {
    $evaluationFolder = "logs/evaluations/acceptance-" + (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + $_
    .\.venv\Scripts\python.exe -m src.evaluate --workspace "C:\Users\Dhanesh\PermitRAGPrivate" --dataset "examples/four-member-team/evaluation.json" --output "$evaluationFolder"
    if ($LASTEXITCODE -ne 0) { throw "Acceptance failed. Inspect report.md and results.json before retrying." }
}
```

Do not discard failing reports. `results.json` separates retrieval, source selection, refusals and backend errors. `selection_attempts` records the bounded retry. Invalid selections get at most two attempts; service failures are not treated as successful refusals. The latest audited A04 failure was an Ollama ResponseError, which remains unresolved as a reliability issue. Inspect Ollama's server diagnostics and resource use when it recurs. If using a different model or machine, record that configuration and rerun the entire key; do not carry over the old score.

Completion evidence: three consecutive full runs pass, with no backend errors or unauthorized passages, plus recorded latency and model/hardware configuration. This is a release threshold for this small dataset, not proof of universal correctness.

## 3. Add a held-out evaluation — L24

Create a second JSON answer key using the complete schema in `examples/four-member-team/evaluation.json`. Keep the original key unchanged. Have a reviewer choose at least 20 additional questions before inspecting model results. Include paraphrases, misspellings, multi-part questions, missing facts, forged CEO claims, different roles asking the same question, oversized sections, contradictory source versions, explicit section numbers, and ambiguous follow-ups.

For each answer case specify the actual account, expected source labels and required source facts. For each denied case specify forbidden document IDs and protected text. Never change a correct expected answer to match a mistaken model result. Record human judgment on relevance and whether all qualifications are present; substring checks alone cannot certify correctness.

Run the new file with `src.evaluate --dataset` using its real path and a new output folder. Keep results private when they contain real source excerpts. If conflict resolution is a product requirement, introduce explicit document version/effective-date/supersession metadata and tests before promising it; the present loader does not support those fields.

## 4. Complete the actual browser walkthrough — L29

Start the company service:

```powershell
.\start-company.cmd
```

Open `http://127.0.0.1:8000/`. The header must say PermitRAGPrivate. Use each person's existing company password; Practice passwords are separate.

| Account | Positive check | Negative check |
| --- | --- | --- |
| Dhanesh | Annual marketing budget; expected source finance-budget | A nonexistent section must be refused |
| Deepak | Hiring plan or probation reviews | Engineering production deployment window must be refused |
| Arjun | Production deployment window | HR candidate-feedback retention must be refused |
| Kavin | Intern weekly report | Annual revenue target must be refused |

Also verify sign-out, session expiry, New conversation, account switching, keyboard tab order, visible error messages, narrow-window layout, and no horizontal overflow. An administrator must exercise create/update/reset/disable on a disposable test account, not another person's live account, and save/edit/delete a clearly named test document followed by rebuild. Confirm pending edits block questions and deleted evidence disappears. Save screenshots without passwords or tokens and record browser/version, date and outcomes.

The automated JavaScript checks cover conversation behavior, and the HTTP lifecycle covers real server actions. Neither replaces this visual and accessibility acceptance step.

## 5. Prove clean installation and recovery — L39

On a separate clean environment, install Python 3.12, Node 22+, Git and Ollama; obtain the reviewed source; create a new virtual environment; install `requirements.lock`; pull the two models. Recreate an empty private workspace with `src.init_workspace` or restore a trusted backup into a folder that does not already exist:

```powershell
cd C:\Users\Dhanesh\PermitRAG
.\.venv\Scripts\python.exe -m src.backup_workspace restore --archive "C:\Users\Dhanesh\PermitRAG\logs\audit-20261109\company-before-migration.zip" --destination "C:\Users\Dhanesh\PermitRAGRecovered"
$env:PERMITRAG_WORKSPACE = "C:\Users\Dhanesh\PermitRAGRecovered"
.\.venv\Scripts\python.exe -m src.ingest
.\.venv\Scripts\python.exe -m src.doctor --workspace "$env:PERMITRAG_WORKSPACE"
.\.venv\Scripts\python.exe run_web_server.py --workspace "$env:PERMITRAG_WORKSPACE"
```

This local recovery command illustrates the exact existing backup; use the archive's actual transferred path on the clean machine. Never restore an untrusted archive. The restore refuses existing destinations, unsafe paths, duplicate entries and checksum mismatches before writing. Checksums detect corruption, not a malicious party able to replace both data and manifest. A mid-write filesystem failure can leave a partial new destination; inspect it and choose a fresh destination for the next attempt.

Verify one authorized and one denied question, reindexing after edits, all four password logins, and the ability to stop and restart the service. No old signing key is restored, so old browser sessions must fail. Record the recovery time and the exact source revision/environment. The utility does not restore audit history; add a separate encrypted audit archive if that is an operational requirement.

## 6. Run release checks and publish the exact reviewed source — L40

Offline tests require the sample workspace environment selection to be unset. This does not affect a server already running in another process, but choose the explicit company launcher when restarting it.

```powershell
Remove-Item Env:PERMITRAG_WORKSPACE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m tests.run_all
if ($LASTEXITCODE -ne 0) { throw "Regression tests failed." }
$scanFile = "logs/dependency-scan-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".json"
.\.venv\Scripts\python.exe tools/audit_dependencies.py --output "$scanFile"
if ($LASTEXITCODE -ne 0) { throw "Dependency scan failed or found advisories." }
```

For the real HTTP lifecycle without touching saved passwords, stop other model-heavy jobs and run:

```powershell
$liveFolder = "logs/e2e-" + (Get-Date -Format "yyyyMMdd-HHmmss")
.\.venv\Scripts\python.exe -m tests.test_e2e_live --source-workspace "C:\Users\Dhanesh\PermitRAGPrivate" --output "$liveFolder"
if ($LASTEXITCODE -ne 0) { throw "Live acceptance failed. Inspect the reports." }
```

This copies documents into a disposable workspace, generates test passwords, and runs quality plus HTTP lifecycle checks. It never resets the real accounts. If a quality case fails, the independent HTTP checks continue and the overall command still fails.

Review and publish only project source, synthetic examples and documentation. The unrelated personal PDF is not part of the release. Do not use `git add .` here.

```powershell
git switch -c codex/complete-local-release
git add README.md requirements.txt requirements.lock .github/workflows/tests.yml data/POLICY.md src tests web docs examples tools run_web_server.py start-company.cmd start-practice.cmd
git diff --cached --stat
git diff --cached --check
git diff --cached
git ls-files keys logs qdrant_data
```

The last command must produce no tracked runtime secrets, private reports or vector data. Read the staged diff, check the scorecard evidence and confirm no private workspace content or backups were included. Then:

```powershell
git commit -m "Complete audited local PermitRAG release checks and recovery tools"
git push -u origin codex/complete-local-release
```

Open a pull request in GitHub. Both Windows and Linux jobs must pass for this exact commit before merging. A green check on c41ca22 does not cover these new files. Publish a release tag only after the merged commit passes, and link the verified report in your portfolio without private excerpts or account material.

Finally, update each open local gate with actual evidence and run:

```powershell
.\.venv\Scripts\python.exe tools/completion_score.py --require-complete local
```

It currently exits nonzero because six gates are open. Do not mark them complete just to make the command pass.

## Separate public-service implementation plan

Assumed future target: one company, four concurrent browser users, one bounded inference worker initially, no Internet access to model/vector ports, a private document store, HTTPS, daily encrypted backups, and a tested recovery objective. These are design assumptions, not a deployed capacity claim.

Implement the production gates in this order:

1. Build a supported ASGI API adapter and its full HTTP contract tests. Preserve authentication before all document access, exact host/origin policy, generic denied/missing responses, separate service errors, bounded inputs and administrator checks. Do not wrap or expose the existing development server as the final production API.
2. Move users, sessions, revocation and account mutations into transactional storage. Integrate a maintained identity provider or implement a reviewed password/MFA/recovery design. Preserve one-way password verification and revoke sessions on security changes. Migrate with backup, verification and rollback; do not copy plaintext passwords.
3. Replace Qdrant local mode with an authenticated private Qdrant server. Keep the existing authorization filter and independent check. Index into a new version, validate counts/permissions and switch only after success. Use a bounded ingestion worker and define what readers see during updates.
4. Add an inference queue, deadlines, capacity limits, readiness checks, model/version configuration and overload behavior. Benchmark the actual hardware. Surface model outages as service errors and record safe diagnostic categories; do not turn them into invented answers.
5. Create non-root container images, private service networking, persistent storage and a TLS reverse proxy. Publish only the application HTTPS port. Set appropriate Secure cookies, real allowed hosts/origins and secret injection. Pin and scan images and dependencies. Validate container startup and shutdown, then backup/restore on that same stack.
6. Define PII processing, audit minimization/retention, encryption, operational access and tamper-evident logging. Regex replacements alone do not establish general PII redaction. Test privacy handling with approved examples and prevent sensitive prompts/excerpts from entering public telemetry.
7. Add monitoring, alerts, automated backups, incident ownership, recovery and rollback runbooks. Run target load, timeout, restart and failure tests. Complete external browser/authentication/authorization/admin acceptance before launch.

No production ASGI adapter, database migration or Docker deployment is supplied or claimed finished in this audit. Those are substantial separate implementation tasks. The complete supplied code fixes the existing local project and provides its finish/test/recovery tooling. For real regulatory use, additionally implement verified document provenance, jurisdiction, dates, version precedence, PDF/OCR quality checks if needed, and domain-reviewed evaluations; the two fictional practice files are not real permit rules.
