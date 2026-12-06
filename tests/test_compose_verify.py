import json
import unittest
from src.answering import verify_composed

CHUNKS = [
    {"doc_id": "intern-working-guide", "section": "Weekly report",
     "text": "The weekly report is due Friday by 5 PM."},
    {"doc_id": "intern-working-guide", "section": "Daily routine",
     "text": "If blocked for more than one hour, he contacts Deepak."},
]


def reply(*sentences):
    return json.dumps({"sentences": [{"text": t, "source_ids": ids} for t, ids in sentences]})


class VerifyComposedTests(unittest.TestCase):
    def test_correct_answer_is_accepted(self):
        answer, sources = verify_composed(reply(("Your weekly report is due Friday by 5 PM.", [1])), CHUNKS, [1])
        self.assertEqual(answer, "Your weekly report is due Friday by 5 PM. [1]")
        self.assertEqual(sources, ["intern-working-guide / Weekly report"])

    def test_wrong_number_is_rejected(self):
        with self.assertRaises(ValueError):
            verify_composed(reply(("Your weekly report is due Friday by 6 PM.", [1])), CHUNKS, [1])

    def test_wrong_name_is_rejected(self):
        with self.assertRaises(ValueError):
            verify_composed(reply(("If you are blocked, contact Arjun.", [2])), CHUNKS, [2])

    def test_unselected_source_is_rejected(self):
        with self.assertRaises(ValueError):
            verify_composed(reply(("Contact Deepak.", [2])), CHUNKS, [1])

    def test_repeated_fact_from_second_source_is_dropped(self):
        chunks = CHUNKS + [{"doc_id": "intern-onboarding", "section": "Weekly updates",
                            "text": "Interns submit a weekly progress update every Friday by 5 PM."}]
        answer, sources = verify_composed(reply(("The weekly report is due Friday by 5 PM.", [1]),
                                                ("Interns submit a weekly progress update every Friday by 5 PM.", [3])),
                                          chunks, [1, 3])
        self.assertEqual(answer, "The weekly report is due Friday by 5 PM. [1]")
        self.assertEqual(sources, ["intern-working-guide / Weekly report"])

    def test_repeated_fact_with_a_condition_is_kept(self):
        chunks = CHUNKS + [{"doc_id": "intern-onboarding", "section": "Late reports",
                            "text": "Reports after Friday 5 PM are not accepted."}]
        answer, _ = verify_composed(reply(("The weekly report is due Friday by 5 PM.", [1]),
                                          ("Reports after Friday 5 PM are not accepted.", [3])),
                                    chunks, [1, 3])
        self.assertIn("not accepted", answer)


if __name__ == "__main__":
    unittest.main()