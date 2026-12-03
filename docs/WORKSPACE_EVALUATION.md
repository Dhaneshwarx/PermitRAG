# Measure your company's answers

The versioned answer key in `examples/four-member-team/evaluation.json` contains 20 questions: eight answerable questions, four missing-information questions, four permission checks, and four follow-up questions. It targets the fictional company starter and expanded documents with the four-member account configuration. It is separate from the two-document permit exercise.

The evaluator uses the real local embedding and selection models and validated account records. It does not log in, read passwords, issue tokens, change accounts, or rebuild the index. Login and browser behavior require their own tests. Local Qdrant takes an exclusive file lock; stop the website before running this evaluation.

## Run it in PowerShell

From the project folder, after stopping the website:

```powershell
cd C:\Users\Dhanesh\PermitRAG
$env:PERMITRAG_WORKSPACE = "C:\Users\Dhanesh\PermitRAGPrivate"
$reportFolder = "logs/evaluations/company-" + (Get-Date -Format "yyyyMMdd-HHmmss")
.\.venv\Scripts\python.exe -m src.evaluate --workspace "$env:PERMITRAG_WORKSPACE" --dataset "examples/four-member-team/evaluation.json" --output "$reportFolder"
```

If the evaluator says the index differs from the documents, rebuild it and repeat the evaluation with a new report folder:

```powershell
.\.venv\Scripts\python.exe -m src.ingest
```

After evaluation, start the company website:

```powershell
.\start-company.cmd
```

`report.md` contains the scores and failure reasons. `results.json` contains every question, actual excerpt, citation, latency, expected outcome, and fingerprints of the source files, account records, policy, answer key, and Python code. These reports live under ignored `logs/` because real workspace excerpts may be private.

Exit code 0 means every case passed; 1 means at least one case failed; 2 means setup or the answer key is invalid. Backend errors always fail, even if the application returned the normal refusal message.

## How the score works

An answer case must retrieve and cite an expected source and contain all reviewed facts. A refusal case must return the ordinary refusal with no citations and no backend error. Every retrieved passage is checked against current source text and permissions. Permission cases also check forbidden document IDs and known protected facts. The evaluator checks that the entire index matches current Markdown before the first question.

Expected-source retrieval is measured across the twelve answerable and follow-up cases. Timings include embedding and source selection, with possible initial model loading. The p95 is a nearest-rank measurement from twenty requests, not a load test.

Passing twenty questions does not prove general accuracy, document consistency, legal applicability, or zero hallucinations. The current answers are source excerpts, so wrong or outdated source material can still produce misleading answers.

## Known company data review needed

The current staff directory assigns Deepak to HR and Arjun to Engineering. Older fictional documents still assign recruitment to Priya and engineering or mentoring to Deepak. The junior engineer guide also describes Arjun's former role. These responsibilities need an editorial review before calling the company knowledge base complete. This answer key tests stable facts such as amounts, schedules, procedures, and refusals; it does not certify the older staff assignments.

When editing source material, review the answer key as well. Do not replace a failed expected answer with the model's output just to improve the score. Add representative new questions, keep a separate set for final checking, and review failures for retrieval, evidence selection, permissions, and data quality separately.
