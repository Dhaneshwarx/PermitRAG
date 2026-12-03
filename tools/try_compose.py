"""Try the answer-writing step on one question, without changing the app.

Usage: python -m tools.try_compose Kavin "When is the intern weekly report due?"
"""
import json
import sys

from src.answering import build_messages, generate_answer, compose_answer, verify_composed
from src.authorization import load_users
from src.retrieval import retrieve
from src.vector_store import open_store

user_id, question = sys.argv[1], sys.argv[2]
users, _ = load_users()
user = users[user_id]
chunks = retrieve(open_store(), user, question, limit=4)
selected = json.loads(generate_answer(build_messages(question, chunks, user)))["source_ids"]
print("Selected sources:", selected)
if not selected:
    sys.exit("Nothing selected, so the app would refuse.")
raw = compose_answer(question, chunks, selected, user)
print("Model wrote:", raw)
answer, sources = verify_composed(raw, chunks, selected)
print("Checked answer:", answer)
print("Sources:", sources)