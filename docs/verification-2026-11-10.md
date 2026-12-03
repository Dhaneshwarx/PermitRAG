# PermitRAG verification — 10 November 2026

## Document workflow result

**64/64 isolated HTTP lifecycle checks and 12/12 live workspace checks passed.**

The HTTP checks used a disposable copy of the current company documents and account records, generated passwords, an actual local HTTP server, Qdrant, and Ollama. They did not reuse the owner's passwords. The copy initially included the owner's newly saved verification document, giving 25 documents and 87 chunks.

The checks covered:

- Password login and current session identity for all four accounts, plus rejected anonymous, wrong-password, and foreign-origin requests.
- Administrator document inventory, creation, editing, rebuilding, and deletion.
- Rejection of a document whose header ID differs from its requested ID.
- Blocking questions while a saved, edited, or deleted document awaits indexing.
- Retrieval and citation of a newly indexed document; replacement of its old answer after editing; refusal after deletion and rebuilding.
- Intern denial for document listing, saving, deletion, rebuilding, and the restricted document's content.
- Account creation, access changes, password reset, disabling, and session revocation in the disposable workspace only.
- Absence of generated passwords and session tokens from the test audit log.

The separate 20-question evaluation was explicitly skipped in this lifecycle run. Earlier in this guided session, the owner supplied three consecutive 20/20 evaluation results on the corrected company corpus. Those are three executions of the same 20 cases, not 60 independent questions.

## Verification in the running company workspace

The exact temporary document `verification-20261110` had already been saved by the owner. Local maintenance commands first verified and backed up its contents, then rebuilt the index. The answer returned `COBALT-27`, citing `verification-20261110 / Verification code`.

The temporary document was removed and the index rebuilt again. The same question then returned the neutral not-found response without sources. The final state was verified as:

- 24 company Markdown documents, byte-for-byte identical to the prepared reviewed pack.
- 86 stored chunks and a current source fingerprint.
- No pending-index marker and no verification document.
- The company website still responds at `http://127.0.0.1:8000/`.

Real company accounts and passwords were not modified. Live maintenance used the trusted local administration functions, not a simulated password login. No browser session, password, or signing key was extracted. These checks verify backend behavior and workspace restoration; they do not establish that every browser control or responsive layout works.

## Evidence and reproducibility

Local evidence is under the ignored `logs/document-check-20261110/` directory:

- `isolated-live/e2e.json`: 64/64 HTTP lifecycle checks, with `quality_included: false`.
- `live-workspace/report.json`: 12/12 company workspace checks, including answers before and after deletion.
- `live-workspace/before.json`: source fingerprints before maintenance.
- `live-workspace/verification-20261110.md`: backup of the exact temporary test document.
- `isolated/e2e.json`: retained initial attempt that could not connect to Ollama in the restricted execution environment. The successful run used permitted access to the local service.

The repeatable HTTP runner is `tests/test_e2e_live.py`. Its new `--skip-quality` option runs the lifecycle without repeating the separate question set; omitting the option retains the full quality evaluation. Use a new output directory for each run. Keep raw reports private when testing real company documents.

## Remaining work

These results do not mark the entire project complete. In the owner's browser checks, messages such as `both hidden` and `visible` sometimes produced irrelevant document excerpts. This answer-relevance issue remains open. Independent held-out evaluation, the remaining browser/keyboard/responsive checks, clean installation and recovery, and publication with passing CI for the reviewed commit also remain. The 9 November audit is a historical snapshot and has not been silently rescored.
