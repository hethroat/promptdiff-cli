import unittest

from promptdiff import diff_texts


class RewordedConstraintTest(unittest.TestCase):
    def test_reworded_constraint_is_reported(self):
        report = diff_texts('''Always send event id.
''', '''Send event id when present.
''')
        self.assertEqual(len(report.removed_constraints), 1)
        self.assertEqual(report.removed_constraints[0].old_text, 'Always send event id.')


if __name__ == '__main__':
    unittest.main()
