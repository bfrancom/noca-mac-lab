from pathlib import Path
import unittest, tempfile, importlib.util
app = 'scripts/noca-panel.py'
spec = importlib.util.spec_from_file_location('panel', app)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
names = 'alpha beta gamma delta epsilon site site-infrastructure media notes examples reports tests speaker reader reader-html5 reader-infrastructure reader-mac-native reader_ios reader_macos test listings virtual samples data viewer'.split()

def sample():
    listing = '\n'.join(name + '/' for name in names)
    long_output = '\x1b]52;bad\x07\u202e' + '\npage content' * 40 + '\nExactMarker'
    return {
        'task_id': 'panel-example', 'status': 'succeeded',
        'query': 'List the projects in /workspace. Identify the primary programming language of each project and briefly describe its purpose.',
        'plan': {'steps': [{'id': 's1'}], 'requirements': ['inventory']},
        'steps': [{
            'step_id': 's1', 'status': 'completed',
            'output': {
                'conclusion': ('site (HTML demo), speaker (Python speech processing), '
                               'reader (Python file viewer), alpha (Python charts), '
                               'site-infrastructure (Terraform), media (Docker image converter).'),
                'evidence': ['obs1'],
            },
            'observations': [
                {'id': 'obs1', 'tool': 'terminal', 'result': {'output': listing, 'return_code': 0, 'success': True}},
                {'id': 'obs2', 'tool': 'terminal', 'result': {'output': long_output, 'return_code': 0}},
            ],
        }],
        'final': {
            'conclusion': 'The projects in /workspace were listed.',
            'requirements': [{
                'requirement_id': 'r1', 'status': 'satisfied', 'reason': 'Done',
                'evidence': [{'step_id': 's1', 'observation_id': 'obs1'}],
            }],
        },
    }

class Checks(unittest.TestCase):

    def setUp(self):
        self.x = sample()

    def test_historical(self):
        label, details, report = p.examine(self.x)
        self.assertEqual(label, 'PARTIAL')
        self.assertIn('6/25', details[0])
        self.assertIn('reader_ios', details[1])
        self.assertEqual(len(details[1].split(', ')), 19)

    def test_exact_names(self):
        self.x['steps'][0]['output']['conclusion'] = 'site-infrastructure: Terraform, reader-mac-native (Swift), speaker | Python'
        self.assertIn('3/25', p.examine(self.x)[1][0])

    def test_report(self):
        self.x['steps'][0]['output']['conclusion'] = '\n'.join((n + ' | Python | Demo' for n in names))
        self.assertEqual(p.examine(self.x)[0], 'EVIDENCE MATCHED')
        self.x['final']['requirements'][0]['evidence'][0]['step_id'] = 'different'
        self.assertEqual(p.examine(self.x)[0], 'REVIEW')

    def test_error(self):
        self.x['query'] = 'run tests'
        self.x['steps'][0]['observations'][0]['result']['return_code'] = 1
        self.assertEqual(p.examine(self.x)[0], 'REVIEW')
        self.x['status'] = 'failed'
        self.assertEqual(p.examine(self.x)[0], 'NOCA FAILED')

    def test_unit_test_false_success(self):
        self.x['query'] = 'run tests'
        self.x['steps'][0]['observations'][0]['result']['output'] = 'Ran 12 tests\nFAILED (failures=1)\n'
        self.assertEqual(p.examine(self.x)[0], 'REVIEW')

    def test_blocked(self):
        self.x['query'] = 'run tests'
        self.x['plan']['steps'].append({'id': 's2'})
        self.assertEqual(p.examine(self.x)[0], 'PARTIAL')

    def test_empty(self):
        self.assertEqual(p.examine({'status': 'succeeded'})[0], 'REVIEW')

    def test_bad_control(self):
        s = p.output_text(self.x)
        for i in ['\x1b', '\x07', '\u202e']:
            self.assertNotIn(i, s)

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p.DEV = Path(d).resolve()
            for n in ('alpha lib', 'beta', 'z$test(1)', 'project "quotes"', '.git'):
                (p.DEV / n).mkdir()
            (p.DEV / 'symlink').symlink_to('/')
            self.assertEqual(len(p.project_names()), 4)
            self.x['query'] = p.build_query('List projects', '')
            self.assertIn('0/4', p.examine(self.x)[1][0])
            self.assertIn('/workspace/alpha lib', p.build_query('hello', 'alpha lib'))
            with self.assertRaises(RuntimeError):
                p.build_query('hello', 'symlink')

    def test_upgrade(self):
        with tempfile.TemporaryDirectory() as d:
            p.HOME = Path(d)
            dst = p.HOME / '.local/bin/noca-panel.py'
            dst.parent.mkdir(parents=True)
            src = Path(app).read_bytes() + b'# previous version'
            dst.write_bytes(src)
            p.upgrade()
            self.assertEqual(dst.read_bytes(), Path(app).read_bytes())
            self.assertEqual(next(dst.parent.glob('*.before-*')).read_bytes(), src)
            p.upgrade()
            self.assertEqual(len(list(dst.parent.glob('*.before-*'))), 1)

    def test_history(self):
        from unittest.mock import patch
        with (
            patch.object(p, 'pick', return_value=1),
            patch.object(p, 'result', return_value=self.x) as read,
            patch.object(p, 'view') as view,
            patch.object(p, 'task') as task,
        ):
            p.history([self.x])
            read.assert_called_once_with('panel-example')
            view.assert_called_once_with(self.x)
            task.assert_not_called()

    def test_modes(self):
        from unittest.mock import patch
        for mode in ('a', 'r'):
            with (
                patch.object(p, 'linked'),
                patch.object(p, 'task_rows', return_value=[]),
                patch.object(p, 'project_names', return_value=['sample']),
                patch.object(p, 'pick', return_value=1),
                patch.object(p, 'task') as start,
                patch.object(p, 'watch'),
                patch.object(p.time, 'sleep'),
                patch('builtins.input', side_effect=[mode, 'inspect']),
                patch.object(p.sys, 'argv', [app]),
                patch('builtins.print'),
            ):
                p.main()
                self.assertEqual('--approve-tools' in start.call_args.args, mode == 'a')
                self.assertIn('/workspace/sample', start.call_args.args[-1])
unittest.main()
