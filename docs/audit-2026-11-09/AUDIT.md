# PermitRAG audit — 9 November 2026

## Verdict and scoring

The current local project meets **34 of 40 acceptance gates: 85%** under the explicit [scorecard](scorecard.json). At the start of this audit, 22 of those gates were satisfied (55%). The comparison includes the bugs discovered by this audit, not just the old checklist. These are equal-weight, binary release gates; they are not code coverage, a probability of correctness, or an objective measurement of every possible requirement. An unverified gate is open.

For the broader public-service target, there are 20 additional deployment gates. That roadmap is **34/60 = 56.67%**. All 20 deployment gates remain open. The current program must remain a local application; the percentage does not authorize public exposure.

The project is an intermediate, security-focused local RAG application with substantial automated tests. It is suitable for an accurately described portfolio project after the remaining local release checks. It is not a finished regulatory reasoning product or a deployed enterprise service.

Assumed local target: the existing four-member company workspace, reviewed Markdown, local Ollama, serialized use on one Windows computer, administrator-managed accounts, and no public registration. The bracketed FastAPI/Next.js/PDF examples in the request were treated as examples, not installed components or newly approved requirements. A promise of zero hallucinations is not an achievable acceptance criterion; testable source, refusal, and permission guarantees replace it.

## Actual architecture

| Area | Observed implementation |
| --- | --- |
| Backend | Plain Python 3.12; standard-library HTTPServer; CLI and handwritten MCP interface |
| Frontend | HTML, CSS and browser JavaScript; no React or Next.js |
| Authentication | PBKDF2 password hashes, HMAC-signed tokens, SQLite revocation state |
| Authorization | Current user JSON record, department, role, clearance, optional explicit CEO company access |
| Administration | Separate administrator allowlist; browser user and Markdown document operations |
| Retrieval | Qdrant local storage; bge-m3 embeddings, 1024 dimensions; filtered dense search or exact section lookup |
| Model | qwen3.5:4b selects source IDs; Python returns intact passages and citations |
| Documents | Reviewed Markdown only. No PDF, OCR, DOCX, multi-column extraction, or legal-version parser |
| Conversation | Last three user questions in tab memory; account binding; no persistent chat history |
| Hosting | 127.0.0.1:8000; no public deployment, Docker stack or production ASGI server |

Company workspace: 4 active accounts, 24 documents, 84 chunks. Practice workspace: the same four IDs with separate credentials, 2 fictional permit documents, 3 chunks. Company roles are Dhanesh/CEO, Deepak/HR Manager, Arjun/Engineer, Kavin/Intern. A CEO's document access comes from the explicit workspace policy, not from the name or a claim in the question. Administration is a separate privilege.

## Verification evidence

Raw results remain in the ignored `logs/audit-20261109/` directory because evaluations and backups can contain private data.

| Check | Observed result |
| --- | --- |
| Initial regression suite | 128 unittest cases passed; loader, 60-pair access matrix, token, sign-in and MCP suites passed |
| Token testing | 61 answer-key cases, 69,732 one-character changes, 55 planted authentication defects caught |
| MCP testing | 153 conversations, 19 scenarios, 6,000 damaged/random lines, real subprocess checks; 130 planted defects caught |
| Final regression verification | Final discovery run: **148 unittest cases passed**. The standalone suites and 7 JavaScript behavior checks also passed |
| New Windows rebuild regression | Four repeated disk-backed rebuilds removed old permissions and released handles |
| Latest live HTTP lifecycle | All 45 HTTP/lifecycle/audit assertions passed; setup/account and ingestion checks also passed |
| Latest company quality run | **19/20**, including 12/12 expected-source retrieval and 8/8 required refusals; A04 failed with an Ollama ResponseError |
| Other live quality runs | Initial 19/20 with invalid JSON; subsequent 20/20; later 19/20 with service error. These failures were retained |
| Latest live latency | Median 1.484 s; nearest-rank p95 10.609 s across 20 questions, including failures |
| Dependency consistency | `pip check` passed |
| Vulnerability lookup | OSV initially reported certifi and pip; after upgrading, 23 installed distributions had zero matching OSV entries at scan time |
| Active company service | HTTP 200 with PermitRAGPrivate label; anonymous session endpoint returned 401 |
| Workspace diagnostics | Current accounts, source structure, index fingerprint, and model installation checks passed |

The live lifecycle used a disposable copy of company documents and generated passwords, not the owner's saved passwords. It exercised actual password verification, HTTP requests, models, Qdrant, account changes, reset, disable, logout, document save, reindex and deletion. It did not complete a current real-browser visual/accessibility walkthrough. The final lifecycle process returned failure because the bundled quality gate was 19/20; its independent HTTP assertions passed.

One additional attempt failed with MemoryError before the lifecycle started. Windows then reported about 1 GB free physical memory and less than 1 GB free commit capacity. A later attempt with more available memory completed the HTTP lifecycle. This is an operational capacity finding, not evidence that the service error has been permanently eliminated.

## Findings and actions

| ID | Priority | Finding | Disposition |
| --- | --- | --- | --- |
| F01 | High | Administrator rebuild marked the index dirty only after embedding; an earlier failure could leave stale data usable | Fixed: mark before source loading/embedding; regression covers a previously clean index |
| F02 | High | Administrator rebuild did not verify the saved count | Fixed: verify old points removed and new count matches before clearing the dirty state |
| F03 | High | Manual Markdown edits or permission changes were not detected by retrieval | Fixed: index manifest binds the index to source bytes; missing/changed manifests refuse retrieval; both private indexes migrated |
| F04 | High | Windows local Qdrant collection deletion could leave SQLite open and break later rebuilds | Reproduced in live HTTP test. Fixed using public delete-points API while retaining the collection, with settings/count validation |
| F05 | Medium | Model/runtime failures returned HTTP 200 as ordinary missing information | Fixed: pipeline failures now return a generic service-unavailable HTTP 503; normal missing/restricted cases keep the neutral refusal |
| F06 | Medium | Same-user tokens issued in the same second were identical, coupling logout to a new login | Fixed: new tokens include a random jti. Older otherwise-valid tokens remain compatible until expiry/revocation |
| F07 | Medium | A transient invalid model JSON response failed an answer | Added one bounded schema/selection retry, with attempt/error-type audit fields. Repeated invalid responses still fail closed |
| F08 | High for deployment | Current machine still shows intermittent model service failures | **Open:** latest A04 ResponseError. Repeated stable quality runs and capacity checks are required; a single passing rerun is insufficient |
| F09 | Medium | Staff assignments contradict the current four-member directory; executive notes still contain pasted placeholder text | **Open in active data.** A complete proposed 24-document fictional replacement pack was prepared and structurally validated, but not installed over private documents |
| F10 | Medium | No supported backup/restore or diagnostic command | Added tested source/account backup and fresh-directory restore, plus read-only doctor command. Backups omit signing keys, sessions, audit logs and index; restoration requires ingestion and a new sign-in |
| F11 | Medium | Frontend conversation tests were absent from the normal runner/CI | Added Node 22 setup and execution through the standard runner |
| F12 | Medium | Installed certifi/pip had advisory matches; transitive versions were not captured | Updated certifi to 2026.10.18 and pip to 26.2; added a 22-distribution lock snapshot and repeatable OSV scanner |
| F13 | Medium | Existing documents and README described old capabilities and outdated next steps | Added this dated report, explicit scorecard, current README and execution guide; older verification remains historical |
| F14 | Release | New startup/evaluation/audit fixes are not in the public main branch | **Open:** public main remains c41ca22; no commit or push was performed during this audit |

No tests establish absence of all defects. The audit covered the repository, dependencies, active workspace structure, the tested boundaries and current local runtime. It did not inspect unrelated personal PDFs, disclose credentials, perform a public penetration test, or verify unknown external clients.

Recorded runtime: Python 3.12.3, Node 22.14.0, Ollama 0.40.13 on Windows 11. Model digests are saved in the private runtime report. The Python-package OSV lookup does not audit the Python interpreter, Node runtime, Ollama executable, operating system, model files or container images. Review and update those separately before deployment; the successful local tests are not a claim that those runtime versions have no advisories.

## Public deployment blockers

The stdlib server is serial and explicitly intended for loopback use. Python's own documentation does not recommend `http.server` for production. Simply changing its bind address or putting a public tunnel in front of it is not a deployment solution. [Python documentation](https://docs.python.org/3.12/library/http.server.html)

The existing 3–20 character password policy was retained as the owner's local preference. It is a public-service blocker: production identity needs stronger controls, recovery, MFA where appropriate, and adequate maximum password length. OWASP treats passwords shorter than 15 characters as weak without MFA and recommends supporting at least 64 characters. [OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

Other blockers include local Qdrant's exclusive process lock; file-based account mutations; global in-memory rate limits; lack of HTTPS/Secure cookies for deployment; no deployed readiness endpoint; no request queue/load test; hard-coded local model addresses; raw question text in audit logs; no general PII redaction; no centralized retention/tamper controls; no encrypted automated recovery; and no deployment rollback or external acceptance evidence. A Qdrant server also needs explicit authentication, networking and TLS protection rather than an exposed default installation. [Qdrant security documentation](https://qdrant.tech/documentation/security/)

The advisory versions and aliases were checked against OSV. The certifi finding was [GHSA-6q48-6c7w-9gw2](https://osv.dev/vulnerability/GHSA-6q48-6c7w-9gw2); the latest pip remediation floor among the returned findings was 26.2, including [GHSA-qwm4-qh6w-59xr](https://osv.dev/vulnerability/GHSA-qwm4-qh6w-59xr). Zero current matches is a point-in-time database result, not a security certification.

## Six remaining local gates

1. L23 — stabilize model execution and pass repeated complete live evaluations.
2. L24 — add an independent held-out set with ambiguity, conflicting evidence, paraphrases and adversarial requests.
3. L29 — complete the current real-browser, keyboard and responsive walkthrough.
4. L38 — review and install coherent four-member source documents, then reindex and reevaluate.
5. L39 — prove fresh installation and recovery on an independent clean environment.
6. L40 — publish the reviewed source and obtain green CI for that exact commit.

Follow [EXECUTION_GUIDE.md](EXECUTION_GUIDE.md) in order. Run `python tools/completion_score.py` to reproduce this score. Mark a gate done only after recording its evidence. The supplied source is a tested local release candidate, not certified production-ready public-hosting code.
