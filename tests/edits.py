import unittest, importlib.util, tempfile, contextlib, io, os
from pathlib import Path
from unittest.mock import Mock, patch
s = importlib.util.spec_from_file_location('panel', 'scripts/noca-panel.py')
p = importlib.util.module_from_spec(s)
s.loader.exec_module(p)

class Tests(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p.DEV = Path(d.name).resolve() / 'dev'
        p.EDITS = p.DEV.parent / 'edits'
        self.f = p.DEV / 'demo-site/index.html'
        self.f.parent.mkdir(parents=True)
        self.old = '<h1>Old</h1><script src="a.js"></script>'
        self.new = self.old.replace('Old', 'New headline')
        self.f.write_text(self.old)
        self.tid = 'edit-xyz'
        self.target = '/workspace/demo-site/index.html'

        def mock(*args):
            self.assertEqual(args, ('limactl', 'shell', '--workdir=/', 'noca-work', '--', 'sha256sum', '--', self.target))
            return p.digest(self.f.read_bytes()) + '  ' + self.target
        p.invoke = mock
        p.linked = lambda: None
        self.q = p.prepare_edit(self.tid, 'demo-site', 'index.html', 'edit headline')
        self.store = p.edit_store(self.tid)

    def calls(self, cmd='write_file', path=None, content=None):
        a = {'command': cmd, 'path': path or self.target}
        if cmd == 'write_file':
            a['content'] = self.new if content is None else content
        return [{'tool': 'terminal', 'args': a}]

    def decide(self, calls, answer='y', stale=False):
        req = {'id': 'req', 'kind': 'input', 'payload': {'approvals': calls}, 'status': 'pending'}
        wait = {'query': self.q, 'status': 'awaiting_input', 'requests': [req]}
        p.task = Mock()
        p.result = Mock(side_effect=[{} if stale else wait, {**wait, 'requests': []}])
        with patch('builtins.input', return_value=answer):
            p.decide(self.tid, wait, req)
        return p.task.call_args_list

    def read(self):
        log = self.decide(self.calls('read_file'))
        self.assertEqual(log[0].args[-1], 'approve')
        self.assertEqual(log[1].args, ('start', self.tid))

    def test_round_trip(self):
        self.read()
        log = self.decide(self.calls())
        self.assertEqual(log[0].args[-1], 'approve')
        self.assertEqual((self.store / 'original').read_text(), self.old)
        self.assertEqual(self.f.read_text(), self.old)
        self.f.write_text(self.new)
        self.assertTrue(p.edit_audit({'task_id': self.tid, 'status': 'succeeded'})[0])

    def test_no_read(self):
        self.assertRaises(RuntimeError, p.proposed_action, self.store, self.calls())

    def test_false_claim(self):
        self.read()
        self.decide(self.calls())
        self.assertEqual(p.examine({'task_id': self.tid, 'status': 'succeeded'})[0], 'PARTIAL')

    def test_path(self):
        self.read()
        for path in ['/opt/noca/services/0.0.2/demo-site/index.html', './demo-site/index.html', '/workspace/other/index.html']:
            self.assertEqual(self.decide(self.calls(path=path), 'd')[0].args[-1], 'deny')
        self.assertFalse((self.store / 'approved').exists())

    def test_project(self):
        (self.f.parent / 'sym').symlink_to(self.f)
        for name in ['sym', '../index.html', 'missing', '/etc/hosts']:
            self.assertRaises(RuntimeError, p.prepare_edit, 'edit-two', 'demo-site', name, 'change')

    def test_bad_calls(self):
        self.read()
        for calls in [self.calls() * 2, self.calls('run'), self.calls(content='<h1>Replacement</h1>'), self.calls(content=self.new.replace('a.js', 'q.js')), self.calls(content=''), self.calls(content=self.old)]:
            self.assertRaises(RuntimeError, p.proposed_action, self.store, calls)

    def test_missing_guest(self):
        p.invoke = lambda *a: 'wrong'
        self.assertRaises(RuntimeError, p.prepare_edit, 'edit-two', 'demo-site', 'index.html', 'change')

    def test_edited_elsewhere(self):
        self.read()
        self.f.write_text(self.old + ' ')
        self.assertRaises(RuntimeError, p.proposed_action, self.store, self.calls())

    def test_stale(self):
        self.read()
        self.assertRaises(RuntimeError, self.decide, self.calls(), 'y', True)
        p.task.assert_not_called()

    def test_decline(self):
        self.read()
        self.assertEqual(self.decide(self.calls(), 'd')[0].args[-1], 'deny')
        self.assertFalse((self.store / 'approved').exists())

    def test_skip(self):
        self.read()
        self.assertRaises(EOFError, self.decide, self.calls(), '')
        p.task.assert_not_called()
with contextlib.redirect_stdout(io.StringIO()):
    unittest.main(verbosity=2)
