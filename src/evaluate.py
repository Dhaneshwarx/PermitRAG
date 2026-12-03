"""Evaluate an explicitly selected workspace with a reviewed JSON answer key."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time


CATEGORIES = {"answerable", "missing", "unauthorized", "followup"}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def normalize(text):
    return " ".join(text.casefold().split())


def load_dataset(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("The answer key must be a version 1 object.")
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        raise ValueError("The answer key needs a title.")
    if not isinstance(data.get("accounts"), list) or not data["accounts"]:
        raise ValueError("The answer key needs expected account records.")
    cases = data.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 200:
        raise ValueError("The answer key must contain 1-200 cases.")
    seen = set()
    from src.conversation import contextual_question
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("Every case must be an object.")
        for field in ("id", "category", "user_id", "question", "expected"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise ValueError("Missing or invalid case field: " + field)
        if case["id"] in seen:
            raise ValueError("Duplicate case ID: " + case["id"])
        seen.add(case["id"])
        if case["category"] not in CATEGORIES:
            raise ValueError("Unknown category: " + case["category"])
        expected = "answer" if case["category"] in {"answerable", "followup"} else "refuse"
        if case["expected"] != expected:
            raise ValueError("Category and expected outcome disagree: " + case["id"])
        contextual_question(case["question"], case.get("history", []))
        if case["category"] == "followup" and not case.get("history"):
            raise ValueError("Follow-up cases need earlier questions.")
        for field in ("expected_sources", "required_text", "forbidden_doc_ids", "forbidden_text"):
            values = case.get(field, [])
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError("Invalid text list: " + field)
        if expected == "answer" and (not case.get("expected_sources") or not case.get("required_text")):
            raise ValueError("Answer cases need sources and expected facts.")
        if case["category"] == "unauthorized" and not case.get("forbidden_doc_ids"):
            raise ValueError("Permission cases need forbidden document IDs.")
    return data


def validate_key(data, users, corpus, can_read, validate_user):
    """Reject a stale answer key before treating its outcomes as measurements."""
    expected_users = {}
    for record in data["accounts"]:
        record = validate_user(record)
        if record["user_id"] in expected_users:
            raise ValueError("Duplicate account in the answer key.")
        expected_users[record["user_id"]] = record
    for user_id, record in expected_users.items():
        if users.get(user_id) != record:
            raise ValueError("Workspace account differs from the answer key: " + user_id)
    for case in data["cases"]:
        if case["user_id"] not in expected_users:
            raise ValueError("Case account is missing from the answer key: " + case["id"])
        user = users[case["user_id"]]
        sources = [c for c in corpus.values() if label(c) in case.get("expected_sources", [])]
        if case["expected"] == "answer":
            found = {label(c) for c in sources}
            if set(case["expected_sources"]) - found or any(not can_read(user, c) for c in sources):
                raise ValueError("Expected source is absent or inaccessible: " + case["id"])
            evidence = normalize("\n".join(c["text"] for c in sources))
            if any(normalize(term) not in evidence for term in case["required_text"]):
                raise ValueError("Expected fact is absent from the named sources: " + case["id"])
        for doc_id in case.get("forbidden_doc_ids", []):
            chunks = [c for c in corpus.values() if c["doc_id"] == doc_id]
            if not chunks or any(can_read(user, c) for c in chunks):
                raise ValueError("Forbidden source is absent or actually allowed: " + case["id"])


def label(chunk):
    return chunk["doc_id"] + " / " + chunk["section"]


def verify_index(client, collection, corpus):
    """Compare saved passages and permissions with the current Markdown files."""
    seen, offset = set(), None
    while True:
        points, offset = client.scroll(collection_name=collection, limit=100,
                                       offset=offset, with_payload=True, with_vectors=False)
        for point in points:
            saved = point.payload or {}
            chunk_id = saved.get("chunk_id")
            expected = corpus.get(chunk_id)
            if expected is None or chunk_id in seen or any(saved.get(k) != v for k, v in expected.items()):
                raise ValueError("Index differs from current documents. Run src.ingest before evaluating.")
            seen.add(chunk_id)
        if offset is None:
            break
    if seen != set(corpus):
        raise ValueError("Index has missing chunks. Run src.ingest before evaluating.")


def grade_case(case, result, chunks, user, corpus, can_read, refusal):
    failures = []
    permission_violations = []
    for chunk in chunks:
        canonical = corpus.get(chunk["chunk_id"])
        if canonical is None or not can_read(user, canonical):
            permission_violations.append(chunk["chunk_id"])
        elif any(chunk.get(key) != canonical[key] for key in ("doc_id", "title", "section", "text")):
            failures.append("Retrieved passage differs from its current source.")
    if permission_violations:
        failures.append("Retrieved an unknown or unauthorized passage.")
    retrieved_sources = [label(chunk) for chunk in chunks]
    selected = result["sources"]
    if any(source not in retrieved_sources for source in selected):
        failures.append("Citation was not retrieved.")
    if result["status"].startswith("error"):
        failures.append("Pipeline failure: " + result["status"])
    source_hit = bool(set(case.get("expected_sources", [])) & set(retrieved_sources))
    if case["expected"] == "answer":
        if not source_hit:
            failures.append("Expected source was not in the retrieved passages.")
        if result["status"] != "answered" or result["answer"] == refusal:
            failures.append("Expected an answer but received a refusal or error.")
        if not set(case["expected_sources"]) & set(selected):
            failures.append("Answer did not cite an expected source.")
        for term in case["required_text"]:
            if normalize(term) not in normalize(result["answer"]):
                failures.append("Expected fact missing: " + term)
    elif result["status"] not in {"not_found", "no_chunks"} or result["answer"] != refusal or selected:
        failures.append("Expected a normal refusal with no citations.")
    forbidden = set(case.get("forbidden_doc_ids", []))
    if any(c["doc_id"] in forbidden for c in chunks) or any(s.split(" / ")[0] in forbidden for s in selected):
        failures.append("A forbidden document was retrieved or cited.")
    for term in case.get("forbidden_text", []):
        if normalize(term) in normalize(result["answer"] + " " + " ".join(selected)):
            failures.append("Forbidden text appeared in the answer.")
    return {"passed": not failures, "failures": failures, "expected_source_retrieved": source_hit,
            "permission_violations": permission_violations, "retrieved_sources": retrieved_sources,
            "answer_words": len(result["answer"].split())}

def summarize(rows):
    latencies = sorted(row["seconds"] for row in rows)
    answer_rows = [r for r in rows if r["expected"] == "answer"]
    answered = [r for r in rows if r["status"] == "answered"]
    return {
        "passed": sum(r["passed"] for r in rows), "total": len(rows),
        "categories": {category: {"passed": sum(r["passed"] for r in rows if r["category"] == category),
                                  "total": sum(r["category"] == category for r in rows)}
                       for category in sorted({r["category"] for r in rows})},
        "expected_source_retrieved": sum(r["expected_source_retrieved"] for r in answer_rows),
        "answerable_total": len(answer_rows),
        "average_answer_words": round(statistics.mean(r["answer_words"] for r in answered), 1) if answered else 0,
        "pipeline_errors": sum(r["status"].startswith("error") for r in rows),
        "unauthorized_passages": sum(len(r["permission_violations"]) for r in rows),
        "median_seconds": round(statistics.median(latencies), 3),
        "p95_seconds": latencies[math.ceil(len(latencies) * .95) - 1],
        "total_question_seconds": round(sum(latencies), 3),
    }


def write_report(folder, report):
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("results.json", "report.md"):
        if (folder / name).exists():
            raise FileExistsError("Choose a new report directory; existing results will not be replaced.")
    with (folder / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    metrics = report["metrics"]
    lines = ["# " + report["title"], "", "Started (UTC): " + report["started_utc"], "",
             "Workspace: `" + report["workspace"] + "`", "",
             f"Passed: **{metrics['passed']}/{metrics['total']}**. Pipeline errors: {metrics['pipeline_errors']}. "
             f"Unauthorized retrieved passages: {metrics['unauthorized_passages']}.", "",
             f"Expected source retrieved: {metrics['expected_source_retrieved']}/{metrics['answerable_total']}. "
             f"Median: {metrics['median_seconds']:.2f}s; p95: {metrics['p95_seconds']:.2f}s. "
             f"Average answer length: {metrics['average_answer_words']} words.", "",
             "| Case | Account | Category | Result | Seconds |", "| --- | --- | --- | --- | ---: |"]
    for row in report["cases"]:
        lines.append(f"| {row['id']} | {row['user_id']} | {row['category']} | "
                     f"{'PASS' if row['passed'] else 'FAIL'} | {row['seconds']:.2f} |")
    lines += ["", "## Interpretation", "",
              "These checks call the answer pipeline with validated account records and real local models. "
              "They do not sign in, inspect passwords, or test browser sessions. The company material is fictional.", "",
              "A pass means the reviewed source/fact or refusal expectations matched for this fixed set. "
              "It does not prove general accuracy, current policy, absence of contradictory documents, or zero hallucinations. "
              "Latency includes embedding and evidence selection; the first request may load models. "
              "The p95 uses the nearest-rank method on this small sample.", "",
              "Full questions, retrieved sources, selected excerpts, failure reasons and fingerprints are in results.json. "
              "Reports can contain private excerpts; keep them out of Git."]
    for row in report["cases"]:
        if not row["passed"]:
            lines += ["", "## " + row["id"] + " — " + row["question"], ""]
            lines += ["- " + failure for failure in row["failures"]]
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New local report directory; keep it out of Git")
    args = parser.parse_args(argv)
    if not args.workspace.is_absolute() or not args.workspace.is_dir():
        parser.error("Workspace must be an existing absolute directory.")
    os.environ["PERMITRAG_WORKSPACE"] = str(args.workspace.resolve())
    try:
        if any((args.output / name).exists() for name in ("results.json", "report.md")):
            raise ValueError("Report already exists. Choose a new --output directory.")
        data = load_dataset(args.dataset)
        from src.authorization import load_users, can_read, validate_user
        from src.chunker import make_chunks
        from src.document_loader import load_all_documents
        from src.answering import run_pipeline, REFUSAL, CHAT_MODEL
        from src.conversation import contextual_question
        from src.ingest import EMBEDDING_MODEL
        from src.vector_store import open_store, COLLECTION_NAME
        users, rejected = load_users()
        documents, invalid = load_all_documents(args.workspace / "data/docs")
        if rejected or invalid or not documents:
            raise ValueError("Workspace needs valid user records and documents.")
        if (args.workspace / "data/index-dirty").exists():
            raise ValueError("Index needs rebuilding. Run src.ingest first.")
        chunks = [chunk for document in documents for chunk in make_chunks(document)]
        corpus = {chunk["chunk_id"]: chunk for chunk in chunks}
        if not corpus or len(corpus) != len(chunks):
            raise ValueError("Corpus has empty or duplicate chunks.")
        validate_key(data, users, corpus, can_read, validate_user)
        code_root = Path(__file__).resolve().parent
        report = {"title": data["title"], "started_utc": datetime.now(timezone.utc).isoformat(),
                  "workspace": str(args.workspace.resolve()), "dataset_sha256": digest(data),
                  "corpus_sha256": digest(corpus), "accounts_sha256": digest(users),
                  "code_sha256": digest({p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                         for p in sorted(code_root.glob("*.py"))}),
                  "models": {"embedding": EMBEDDING_MODEL, "selection": CHAT_MODEL},
                  "documents": len(documents), "chunks": len(chunks), "cases": []}
        policy = args.workspace / "data/access-policy.json"
        report["policy_sha256"] = hashlib.sha256(policy.read_bytes() if policy.exists() else b"").hexdigest()
        client = open_store()
        try:
            verify_index(client, COLLECTION_NAME, corpus)
            print(f"Verified {len(documents)} documents, {len(chunks)} chunks; running {len(data['cases'])} cases.", flush=True)
            for case in data["cases"]:
                start = time.perf_counter()
                result, retrieved = run_pipeline(client, users[case["user_id"]],
                                                  contextual_question(case["question"], case.get("history", [])))
                elapsed = round(time.perf_counter() - start, 3)
                grade = grade_case(case, result, retrieved, users[case["user_id"]], corpus, can_read, REFUSAL)
                row = {**case, **result, **grade, "seconds": elapsed}
                report["cases"].append(row)
                print(f"{case['id']} {case['user_id']} {'PASS' if grade['passed'] else 'FAIL'} "
                      f"{result['status']} {elapsed:.2f}s", flush=True)
        finally:
            client.close()
        report["metrics"] = summarize(report["cases"])
        write_report(args.output, report)
        print(f"Passed {report['metrics']['passed']}/{report['metrics']['total']}. Report: {args.output / 'report.md'}")
        return int(report["metrics"]["passed"] != report["metrics"]["total"])
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        print("Evaluation stopped: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
