import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from promptdiff import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding='utf-8')
        return path

    def run_cli(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(argv)
        return code, out.getvalue()

    def test_text_output_flags_removed_constraint(self):
        old = self.write('old.md', '''Must include event id.
Return JSON.
''')
        new = self.write('new.md', '''Return JSON.
''')
        code, output = self.run_cli([str(old), str(new)])
        self.assertEqual(code, 0)
        self.assertIn('Removed constraints:', output)
        self.assertIn('Must include event id.', output)

    def test_json_output_is_parseable(self):
        old = self.write('old.md', '''Return JSON.
''')
        new = self.write('new.md', '''Return JSON.
Must include event id.
''')
        code, output = self.run_cli([str(old), str(new), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertEqual(len(payload['added_constraints']), 1)

    def test_fail_on_removed_exits_one(self):
        old = self.write('old.md', '''Never retry.
''')
        new = self.write('new.md', '''Retry once.
''')
        code, _ = self.run_cli([str(old), str(new), '--fail-on-removed'])
        self.assertEqual(code, 1)

    def test_missing_file_exits_two(self):
        missing = self.dir / 'missing.md'
        new = self.write('new.md', '''Return JSON.
''')
        code, _ = self.run_cli([str(missing), str(new)])
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
