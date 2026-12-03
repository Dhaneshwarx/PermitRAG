import unittest
from unittest.mock import patch
from src import answering


class SelectionRetryTests(unittest.TestCase):
    def run_case(self, outputs):
        chunk = {'doc_id': 'policy', 'chunk_id': 'policy#1', 'title': 'Policy', 'section': 'Facts', 'text': 'Reviewed fact.'}
        user = {'role': 'Engineer', 'department': 'Engineering'}
        with patch.object(answering, 'retrieve', return_value=[chunk]), patch.object(answering, 'generate_answer', side_effect=outputs) as generate:
            result, _ = answering.run_pipeline(None, user, 'What is stated?')
        return result, generate.call_count

    def test_invalid_json_gets_one_bounded_retry(self):
        result, calls = self.run_case(['', '{"source_ids":[1]}'])
        self.assertEqual(result['status'], 'answered')
        self.assertEqual(calls, 2)
        self.assertEqual(result['selection_failures'], ['JSONDecodeError'])

    def test_repeat_failure_remains_a_service_error(self):
        result, calls = self.run_case(['', 'not json'])
        self.assertTrue(result['status'].startswith('error'))
        self.assertEqual(result['answer'], answering.REFUSAL)
        self.assertEqual(result['sources'], [])
        self.assertEqual(calls, 2)

    def test_valid_refusal_does_not_retry(self):
        result, calls = self.run_case(['{"source_ids":[]}'])
        self.assertEqual(result['status'], 'not_found')
        self.assertEqual(calls, 1)


if __name__ == '__main__':
    unittest.main()
