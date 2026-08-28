import unittest

from promptdiff import diff_texts, is_constraint, normalize


class NormalizeTests(unittest.TestCase):
    def test_collapses_whitespace_and_case(self):
        self.assertEqual(normalize('  Keep   Event ID '), 'keep event id')

    def test_blank_line_stays_blank(self):
        self.assertEqual(normalize('   '), '')


class ConstraintDetectionTests(unittest.TestCase):
    def test_detects_must(self):
        self.assertTrue(is_constraint('The payload must include event_id.'))

    def test_detects_do_not(self):
        self.assertTrue(is_constraint('Do not retry after a 400.'))

    def test_ignores_plain_description(self):
        self.assertFalse(is_constraint('The payload includes event_id.'))


class DiffTests(unittest.TestCase):
    def test_whitespace_only_edit_is_ignored(self):
        report = diff_texts('Send  event id.', 'Send event id.')
        self.assertFalse(report.has_changes)

    def test_removed_constraint_is_reported(self):
        report = diff_texts('''Must include event id.
Return JSON.
''', '''Return JSON.
''')
        self.assertEqual(len(report.changes), 1)
        self.assertEqual(len(report.removed_constraints), 1)
        self.assertEqual(report.removed_constraints[0].old_text, 'Must include event id.')

    def test_added_constraint_is_reported(self):
        report = diff_texts('''Return JSON.
''', '''Return JSON.
Must include event id.
''')
        self.assertEqual(len(report.added_constraints), 1)

    def test_changed_constraint_to_plain_text_is_removed(self):
        report = diff_texts('''Always send a signature.
''', '''Send a signature when present.
''')
        self.assertEqual(len(report.removed_constraints), 1)
        self.assertFalse(report.removed_constraints[0].new_constraint)

    def test_json_shape_contains_constraint_lists(self):
        report = diff_texts('''Never retry.
''', '''Retry once.
''')
        payload = report.as_dict()
        self.assertIn('removed_constraints', payload)
        self.assertEqual(payload['removed_constraints'][0]['kind'], 'changed')


if __name__ == '__main__':
    unittest.main()
