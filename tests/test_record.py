import copy
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('record', ROOT / 'scripts/record.py')
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.entries = json.loads((ROOT / 'record/entries.json').read_text())

    def test_seed_contract(self):
        record.validate_entries(self.entries)
        entry = self.entries[0]
        self.assertEqual(entry['type'], 'example')
        self.assertEqual(entry['status'], 'candidate')
        self.assertEqual(entry['latency_class'], 'inferential')
        self.assertEqual(entry['date_added'], '2026-11-29')
        self.assertEqual(entry['sources'][0]['reference'], 'https://x.com/poteto/status/2126754224843473374')
        self.assertIn('Unknown', entry['sources'][0]['available_at'])
        self.assertIn('No invariant extraction', entry['validation'])

    def test_exact_fields(self):
        for key in record.FIELDS:
            entries = copy.deepcopy(self.entries)
            del entries[0][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                record.validate_entries(entries)
        self.entries[0]['unexpected'] = 'no'
        with self.assertRaises(ValueError):
            record.validate_entries(self.entries)

    def test_enums_ids_dates_and_sources(self):
        for key, bad in [('status', 'proven'), ('type', 'finding'), ('id', 'bad id'), ('date_added', '2026-13-01'), ('latency_class', 'magical'), ('lia_version', 'v0.1')]:
            entries = copy.deepcopy(self.entries)
            entries[0][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                record.validate_entries(entries)
        for url in ['javascript:alert(1)', 'data:text/html,x', '//evil.test', 'https://', 'https://a.test/\nfoo', 'https://user:pw@a.test/']:
            entries = copy.deepcopy(self.entries)
            entries[0]['sources'][0]['reference'] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                record.validate_entries(entries)
        with self.assertRaises(ValueError):
            record.validate_entries(self.entries * 2)
        self.entries[0]['sources'][0]['extra'] = ''
        with self.assertRaises(ValueError):
            record.validate_entries(self.entries)

    def test_practice_examples_carry_no_status(self):
        practice = copy.deepcopy(self.entries[0])
        practice.update(id='lia-practice-test-001', type='practice', status='')
        record.validate_entries(self.entries + [practice])
        for status in sorted(record.STATUSES) + ['proven', ' ']:
            bad = dict(practice, status=status)
            with self.subTest(status=status), self.assertRaises(ValueError):
                record.validate_entries(self.entries + [bad])
        for kind in ['example', 'counterfactual', 'submission', 'rediscovery']:
            bad = dict(practice, type=kind)
            with self.subTest(type=kind), self.assertRaises(ValueError):
                record.validate_entries(self.entries + [bad])
        self.assertNotIn('', record.STATUSES)
        self.assertEqual(record.STATUSES, {'candidate', 'corroborated', 'validated', 'rediscovered', 'rejected', 'unresolved'})

    def test_append_only(self):
        baseline = copy.deepcopy(self.entries)
        for key in record.FIELDS:
            edited = copy.deepcopy(baseline)
            if isinstance(edited[0][key], list):
                edited[0][key] = ['Changed evidence']
            else:
                edited[0][key] += ' changed'
            with self.subTest(key=key), self.assertRaises(ValueError):
                record.validate_entries(edited, baseline)
        with self.assertRaises(ValueError):
            record.validate_entries([], baseline)
        new = copy.deepcopy(baseline[0])
        new['id'] = 'lia-followup-002'
        new['note'] = 'Supersedes ' + baseline[0]['id']
        record.validate_entries(baseline + [new], baseline)
        with self.assertRaises(ValueError):
            record.validate_entries([new] + baseline, baseline)

    def test_real_history_and_idempotence(self):
        rows = record.collect_revisions(ROOT)
        self.assertGreaterEqual(len(rows), 4)
        self.assertEqual(rows[0]['date'], '2026-11-25')
        self.assertEqual(rows[0]['version'], '0.1')
        self.assertEqual(rows, record.collect_revisions(ROOT))
        for row in rows:
            self.assertEqual(record.git(ROOT, 'rev-parse', row['commit'] + '^{tree}'), row['tree'])
            for path in row['paths']:
                self.assertTrue(record.git(ROOT, 'ls-tree', row['commit'], '--', path))
        self.assertEqual(record.encode(rows), record.encode(record.collect_revisions(ROOT)))

    def test_future_amendment_is_appended_from_git(self):
        # Isolated fixture: never alter a real manuscript or repository.
        with tempfile.TemporaryDirectory() as directory:
            repo = pathlib.Path(directory)
            def run(*args):
                return subprocess.check_output(['git', '-C', directory, *args], text=True)
            run('init', '-q')
            run('config', 'user.name', 'Fixture')
            run('config', 'user.email', 'fixture@example.test')
            (repo / 'LIA.md').write_text('**Founding text · Version 0.1 · November 25, 2026**\n')
            run('add', '.')
            run('commit', '-qm', 'Initial')
            before = record.collect_revisions(repo)
            (repo / 'LIA.md').write_text('**Founding text · Version 0.2 · November 29, 2026**\nNew evidence\n')
            run('add', '.')
            run('commit', '-qm', 'Amendment')
            after = record.collect_revisions(repo)
            self.assertEqual(after[:-1], before)
            self.assertEqual(after[-1]['version'], '0.2')
            self.assertNotEqual(after[-1]['commit'], before[0]['commit'])

    def test_cli_rejects_committed_entry_rewrite(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = pathlib.Path(directory)
            (repo / 'scripts').mkdir()
            (repo / 'record').mkdir()
            (repo / 'scripts/record.py').write_bytes((ROOT / 'scripts/record.py').read_bytes())
            (repo / 'record/entries.json').write_text(record.encode(self.entries))
            def run(*args):
                return subprocess.check_output(['git', '-C', directory, *args], text=True)
            run('init', '-q')
            run('config', 'user.name', 'Fixture')
            run('config', 'user.email', 'fixture@example.test')
            run('add', '.')
            run('commit', '-qm', 'Baseline')
            changed = copy.deepcopy(self.entries)
            changed[0]['claim'] = 'Rewritten historical claim'
            (repo / 'record/entries.json').write_text(record.encode(changed))
            result = subprocess.run(['python3', 'scripts/record.py'], cwd=repo, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Append-only', result.stderr)
            (repo / 'record/entries.json').write_text('[]\n')
            result = subprocess.run(['python3', 'scripts/record.py'], cwd=repo, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Append-only', result.stderr)

    def test_issue_maps_every_field(self):
        template = (ROOT / '.github/ISSUE_TEMPLATE/submit-excavation.yml').read_text()
        for key in record.FIELDS:
            self.assertIn(key + ':', template if key not in {'date_added', 'type', 'title', 'note'} else template)


if __name__ == '__main__':
    unittest.main()
