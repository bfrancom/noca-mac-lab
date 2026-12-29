"""Switch only noca-work's /workspace mount. Run on the Mac with python3 -I."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

HOME = Path.home()
VM, BOX = 'noca-work', 'nemotron-3'
OLD, NEW = HOME/'Projects/noca-dev', HOME/'dev'
LIMA = Path(os.environ.get('LIMA_HOME') or HOME/'.lima')
CFG = LIMA/VM/'lima.yaml'
NOCA = str(HOME/'.local/bin/noca')
LABEL = 'io.lima-vm.autostart.'+VM
PLIST = HOME/'Library/LaunchAgents'/(LABEL+'.plist')
DOMAIN = 'gui/'+str(os.getuid())
JOB = DOMAIN+'/'+LABEL
DONE = {'completed','succeeded','failed','stopped','canceled','cancelled','aborted'}

def require(test, msg):
    if not test:
        raise RuntimeError(msg)

def run(*cmd, ok=True, timeout=90):
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, text=True, timeout=timeout)
    if ok and p.returncode:
        raise RuntimeError(' '.join(cmd[:3])+' failed. '+(p.stderr or p.stdout)[-450:].strip())
    return p

def guest(*cmd, **kw):
    return run('limactl','shell','--workdir=/',VM,'--',*cmd,**kw)

def state():
    return json.loads(run('limactl','list','--json',VM).stdout)['status']

def inspect_config():
    require(CFG.is_file() and not CFG.is_symlink(), 'Expected regular '+str(CFG))
    text=CFG.read_text()
    def values(key):
        pattern=r'^[ \t]*(?:-[ \t]+)?'+key+r':[ \t]*([^#\r\n]+)'
        return [v.strip().strip('"').strip("'") for v in re.findall(pattern,text,re.M)]
    # Lima image records also use "location". Only inspect the mount block.
    match=re.search(r'(?m)^mounts:[ \t]*(?:#[^\n]*)?\n([\s\S]*?)(?=^[a-zA-Z_]|\Z)',text)
    require(match, 'Cannot identify mounts in lima.yaml.')
    text=match.group(1)
    require(values('mountPoint')==['/workspace'] and values('writable')==['true']
            and len(values('location'))==1,'Expected one writable /workspace mount. No further changes.')
    return Path(values('location')[0]).expanduser()

def check_idle():
    rows=run(NOCA,'sandbox','list').stdout.splitlines()
    require(any(r.split()[:4]==[BOX,'ready','regular',VM] for r in rows),'Check the sandbox link.')
    data=json.loads(run(NOCA,'task','list',BOX,'-o','json').stdout)
    if isinstance(data,dict):
        require(data.get('ok') is not False,'Task lookup failed.')
        data=data.get('data',data)
    rows=data.get('tasks') if isinstance(data,dict) else data
    require(isinstance(rows,list),'Cannot verify idle state.')
    for task in rows:
        if (task.get('status') or task.get('state')) not in DONE:
            raise RuntimeError('Finish or review the unfinished task first: '+ascii(task.get('task_id')))

def verify(folder):
    require(guest('hostname').stdout.strip()=='lima-noca-work','Unexpected VM hostname.')
    require(guest('findmnt','-rn','-t','virtiofs,9p,fuse.sshfs','-o','TARGET').stdout.split()==['/workspace'],
            'Expected exactly one filesystem share.')
    opts=guest('findmnt','-rn','-M','/workspace','-o','FSTYPE,OPTIONS').stdout.split()
    require(len(opts)==2 and opts[0]=='virtiofs' and 'rw' in opts[1].split(','),'Expected writable virtiofs.')
    # Use a private, random directory. Never overwrite project files.
    with tempfile.TemporaryDirectory(prefix='.noca-check-',dir=folder) as d:
        p=Path(d)/'probe'
        token=uuid.uuid4().hex
        p.write_text(token)
        guest('sh','-ec','[ "$(cat "$1")" = "$2" ] && printf ok >> "$1"',
              'probe','/workspace/'+Path(d).name+'/probe',token)
        require(p.read_text()==token+'ok','Write verification failed.')
    print('Verified read and write:',folder,'<-> /workspace',flush=True)

def start():
    if run('launchctl','print',JOB,ok=False).returncode==0:
        run('launchctl','kickstart',JOB)
    else:
        run('launchctl','bootstrap',DOMAIN,str(PLIST))
    for _ in range(50):
        if guest('env','DISPLAY=:0','xdpyinfo',ok=False,timeout=15).returncode==0:
            return
        time.sleep(2)
    raise RuntimeError('Guest display did not become ready. Check noca-work startup.')

def check_registration():
    # Match an exact address in the named record, as in setup-noca-work.sh.
    addr = guest('ip', '-4', '-o', 'addr', 'show', 'dev', 'lima0').stdout
    ips = [ip for ip in re.findall(r'inet ([0-9.]+)/', addr)
           if ipaddress.ip_address(ip) in ipaddress.ip_network('192.168.64.0/24')]
    require(len(ips) == 1, 'Expected a single Lima address.')
    data = json.loads(run(NOCA, 'vm', 'list', '-o', 'json').stdout)
    rows = data.get('vms') if isinstance(data, dict) else data
    require(isinstance(rows, list), 'Cannot check VM registry.')

    def matches(value):
        if isinstance(value, dict):
            return any(map(matches, value.values()))
        if isinstance(value, list):
            return any(map(matches, value))
        return value == ips[0]

    require([row.get('name') for row in rows if matches(row)] == [VM],
            'VM address differs from the registration or is ambiguous.')


def controllers():
    check_registration()
    run(NOCA,'vm','services','start',VM,timeout=180)
    report=run(NOCA,'vm','services','status',VM).stdout
    print(report.strip())
    for service in ['computer','browser','terminal']:
        require(any(r.split()[:1]==[service] and r.split()[3:7]==['true']*4 for r in report.splitlines()),
                service+' is not ready. Inspect NOCA service status.')

def main(restore):
    require(sys.platform=='darwin' and os.getuid()!=0,'Run as your normal Mac account.')
    require(PLIST.is_file() and shutil.which('limactl') and os.access(NOCA,os.X_OK),'Missing Lima, login job or NOCA.')
    target,src=(OLD,NEW) if restore else (NEW,OLD)
    print('Checking sandbox, tasks and workspace ...',flush=True)
    check_idle()
    require(target.is_dir() and target.resolve()==target,'Expected real local directory '+str(target))
    previous=inspect_config()
    require(previous in (src,target),'Unexpected source '+str(previous))
    require(state()=='Running','noca-work must be running.')
    check_registration()
    require(previous.is_dir() and previous.resolve()==previous, "Check the existing share path.")
    verify(previous)
    if previous!=target:
        saved=CFG.with_name('lima.yaml.before-workspace-'+uuid.uuid4().hex[:10])
        with saved.open('xb') as f:
            os.fchmod(f.fileno(),0o600)
            f.write(CFG.read_bytes())
        print('Backup:',saved,flush=True)
        check_idle()
        print('Restarting noca-work with the new share ...',flush=True)
        run('limactl','stop',VM,timeout=150)
        require(state()=='Stopped' and CFG.read_bytes()==saved.read_bytes(),'Config or VM state changed. Inspect before restarting.')
        try:
            run('limactl','edit',VM,'--set','.mounts[0].location = '+json.dumps(str(target)))
            require(inspect_config()==target,'Lima did not apply the expected mount.')
        except Exception:
            if state()=='Stopped':
                CFG.write_bytes(saved.read_bytes())
                print('Restored previous config. Starting original VM.',flush=True)
                start()
                controllers()
            raise
        start()
        verify(target)
    controllers()
    print('Ready. Use /workspace/<project> in NOCA.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--share-dev', action='store_true', help='Make all of ~/dev writable from the guest')
    mode.add_argument('--restore', action='store_true', help='Switch back to ~/Projects/noca-dev')
    try:
        main(parser.parse_args().restore)
    except Exception as exc:
        sys.exit('Stopped. '+str(exc))
