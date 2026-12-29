from pathlib import Path
import importlib.util, json, tempfile, os, subprocess, sys
from unittest.mock import patch
from types import SimpleNamespace as Obj
spec = importlib.util.spec_from_file_location('ws', 'scripts/noca-workspace.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as d:
    root = Path(d).resolve()
    m.CFG = root / 'lima.yaml'
    m.PLIST = root / 'example.plist'
    m.PLIST.touch()
    m.NOCA = '/bin/sh'
    m.OLD = root / 'Projects/noca-dev'
    m.NEW = root / 'dev'
    for p in (m.OLD, m.NEW):
        p.mkdir(parents=True)
        (p / 'keep').write_text('keep')
    m.CFG.write_text(f'images:\n- location: ubuntu\nmounts:\n- location: {m.OLD}\n  mountPoint: /workspace\n  writable: true\ncpus: 2\n')
    status = 'Running'
    address = '192.168.64.3'
    task = 'completed'
    registered = True
    bad = False

    def fake(*args, **kwargs):
        global status
        out = ''
        code = 0
        a, b, *c = args
        if b == 'sandbox':
            out = 'nemotron-3 ready regular noca-work false'
        elif b == 'task':
            out = json.dumps({'tasks': [{'status': task, 'task_id': 'run1'}]})
        elif b == 'vm':
            if 'list' in args:
                out = json.dumps({'vms': [{'name': 'noca-work', 'host': address}]})
            if 'status' in args:
                out = '\n'.join((f'{i} 8000 123 true true true true -' for i in ('computer', 'browser', 'terminal')))
        elif b == 'shell':
            x = c[3:]
            if x[0] == 'hostname':
                out = 'lima-noca-work'
            elif x[0] == 'findmnt':
                out = '/workspace' if x[-1] == 'TARGET' else 'virtiofs rw,relatime'
            elif x[0] == 'ip':
                out = 'inet 192.168.64.3/24'
            elif x[0] == 'sh':
                x[-2] = x[-2].replace('/workspace', str(m.inspect_config()))
                subprocess.run(x, check=True)
            else:
                assert x[0] == 'env', x
        elif b == 'list':
            out = json.dumps({'status': status})
        elif b == 'stop':
            status = 'Stopped'
        elif b == 'edit':
            assert status == 'Stopped'
            m.CFG.write_text(m.CFG.read_text().replace(str(m.inspect_config()), json.loads(c[-1].split(' = ')[1])))
            if bad:
                raise RuntimeError('test failed edit')
        elif b == 'print':
            code = 0 if registered else 1
        elif b in ('bootstrap', 'kickstart'):
            assert (b == 'kickstart') == registered
            status = 'Running'
        else:
            raise AssertionError(args)
        return Obj(stdout=out, returncode=code)
    m.run = fake
    with patch.object(sys, 'platform', 'darwin'), patch.object(m.shutil, 'which', return_value='/fake'):
        for restore in (False, False, True):
            registered = not restore
            m.main(restore)
            assert m.inspect_config() == (m.OLD if restore else m.NEW)
        for task, bad in [('awaiting_input', False), ('completed', True)]:
            try:
                m.main(False)
            except RuntimeError as e:
                print('Expected stop:', e)
            else:
                raise AssertionError
            assert m.inspect_config() == m.OLD and status == 'Running'
        address = '192.168.64.31'
        bad = False
        try:
            m.main(False)
        except RuntimeError as e:
            assert 'address' in str(e)
        else:
            raise AssertionError
        assert m.inspect_config() == m.OLD and status == 'Running'
        for p in (m.NEW, m.OLD):
            assert list(p.iterdir()) == [p / 'keep'] and (p / 'keep').read_text() == 'keep'
    print('All passed')
