import unittest, importlib.util, tempfile, json, plistlib, os, socket, subprocess, sys
from pathlib import Path
from unittest.mock import patch
s = importlib.util.spec_from_file_location('w', 'scripts/noca-terminal-cwd.py')
w = importlib.util.module_from_spec(s)
s.loader.exec_module(w)

class Cases(unittest.TestCase):

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        w.PLIST = Path(d.name) / 'test.plist'
        w.SAVE = Path(d.name) / 'Home Test' / 'save'
        self.orig = Path('templates/local.noca.controllers.plist.in').read_bytes()
        w.PLIST.write_bytes(self.orig)
        self.fs = 'virtiofs rw,relatime'
        self.start = '/opt/noca/services/0.0.2'
        self.cwd = self.start
        self.tasks = []
        self.badshell = False
        self.host = 'noca-work'
        self.calls = []
        w.run = self.fake
        p = patch.object(w.sys, 'platform', 'darwin')
        p.start()
        self.addCleanup(p.stop)

    def fake(self, *args):
        if args[0] == w.NOCA:
            if args[1] == 'sandbox':
                return 'nemotron-3 ready regular ' + self.host
            if args[2] == 'start':
                self.assertIn('--approve-tools', args)
                self.tid = args[5]
                return 'Started'
            if args[2] == 'result':
                return json.dumps(dict(task_id=self.tid, status='succeeded', final={'conclusion': '/workspace'}, steps=[dict(observations=[dict(tool='terminal', result=dict(output='oops' if self.badshell else '/workspace', working_directory=self.cwd, success=True, return_code=0))])]))
            return json.dumps(dict(tasks=self.tasks))
        if args[0] == '/usr/bin/plutil':
            plistlib.loads(w.PLIST.read_bytes())
            return 'ok'
        assert args[0] == w.LIMA
        result = []
        with (
            patch.object(os, 'chdir'),
            patch.object(os, 'access', return_value=True),
            patch.object(os.path, 'isdir', return_value=True),
            patch.object(Path, 'is_dir', return_value=True),
            patch.object(socket, 'gethostname', return_value='lima-noca-work'),
            patch.object(sys, 'argv', ['-c', *args[args.index('-c') + 2:]]),
            patch.object(subprocess, 'run', self.remote),
        ):
            exec(args[args.index('-c') + 1], dict(print=result.append))
        return result[0]

    def remote(self, cmd, **kw):
        if cmd[0] == 'findmnt':
            out = self.fs
        elif cmd[0] == 'ip':
            out = '[{"addr_info":[{"local":"192.168.64.3"}]}]'
        else:
            assert '--cacert' in cmd and '--variable' in cmd
            url = cmd[-1]
            self.calls.append(url)
            assert url.startswith('https://192.168.64.3:8002/command/')
            if '?path=' in url:
                import urllib.parse
                assert 'POST' in cmd
                self.cwd = urllib.parse.unquote(url.split('=')[1])
            out = json.dumps(dict(working_directory=self.cwd, return_code=0, success=True, output='wrong' if self.badshell else self.cwd))
            if cmd[0] == '/usr/bin/curl':
                out = (out + '\n200').encode()
        return subprocess.CompletedProcess(cmd, 0, out, '')

    def test_auto(self):
        w.main('install', True)
        self.assertEqual((w.SAVE / 'helper.py').read_bytes(), Path('scripts/noca-terminal-cwd.py').read_bytes())
        self.assertTrue(all(('/command/working-directory' in u for u in self.calls)))
        self.assertNotIn('--verify-auto', w.PLIST.read_text())

    def test_main(self):
        w.main('install')
        self.assertEqual(self.cwd, '/workspace')
        self.assertEqual((w.SAVE / 'original.plist').read_bytes(), self.orig)
        w.main('install')
        self.assertEqual(w.PLIST.read_bytes().count(w.MARK.encode()), 1)
        self.cwd = '/tmp'
        w.main('reset')
        self.assertEqual(self.cwd, '/workspace')
        w.main('undo')
        self.assertEqual(self.cwd, self.start)
        self.assertEqual(w.PLIST.read_bytes(), self.orig)

    def test_idle(self):
        for state in ('running', 'planning', 'paused', 'awaiting_input'):
            self.tasks = [{'status': state}]
            self.assertRaises(RuntimeError, w.main, 'install')
        self.assertEqual(self.calls, [])

    def test_mount(self):
        self.fs = 'virtiofs ro'
        self.assertRaises(SystemExit, w.main, 'install')
        self.assertEqual(self.calls, [])

    def test_link(self):
        self.host = 'noca-dev'
        self.assertRaises(RuntimeError, w.main, 'install')
        self.assertEqual(self.calls, [])

    def test_before(self):
        w.main('status')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.cwd, self.start)

    def test_shell(self):
        self.badshell = True
        self.assertRaises(RuntimeError, w.main, 'install', True)
        self.assertEqual(self.orig, w.PLIST.read_bytes())

    def test_preserve(self):
        w.main('install')
        w.PLIST.write_bytes(self.orig + b' ')
        self.assertRaises(RuntimeError, w.main, 'undo')
        self.assertEqual(w.PLIST.read_bytes(), self.orig + b' ')

    def test_wrong_job(self):
        w.PLIST.write_bytes(self.orig.replace(b'noca-work', b'noca-dev'))
        self.assertRaises(RuntimeError, w.main, 'install')
        self.assertEqual(self.calls, [])
unittest.main()
