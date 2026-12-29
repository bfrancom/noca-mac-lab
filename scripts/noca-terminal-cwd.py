#!/usr/bin/env python3
"""Mac host helper for the NOCA 0.0.2 deployment. Python 3.11+.
--install  Set the live directory and extend the existing login job for next login.
--status   Read the mounted directory and the controller's current directory.
--reset    Set the live directory again, e.g. after a manual service restart.
--undo     Remove the login hook and restore the previously recorded directory.
No project edits are requested. Optional --verify-auto enables automatic tool approval for a single task.
No application files, NOCA credentials, package files or project files are written.
"""
import argparse, hashlib, json, os, time, uuid, plistlib, shlex, subprocess, sys, tempfile
from pathlib import Path

HOME=Path.home()
PLIST=HOME/'Library/LaunchAgents/local.noca.controllers.plist'
SAVE=HOME/'.local/share/noca-workspace'
NOCA=str(HOME/'.local/bin/noca')
LIMA='/opt/homebrew/bin/limactl'
BOX='nemotron-3'
VM='noca-work'
WORK='/workspace'
ANCHOR='            echo "Controllers ready at $(date)"'
MARK='# noca-workspace v3'
# This portion runs entirely within the VM. No token, arbitrary command output
# or credential file crosses back to the Mac.
GUEST=r"""
import ipaddress,json,os,socket,subprocess,sys,urllib.parse
from pathlib import Path

def check(ok,msg):
    if not ok: raise SystemExit(msg)

def execute(*args):
    proc=subprocess.run(args,capture_output=True,text=True,timeout=15)
    check(proc.returncode==0,'Guest check failed: '+args[0])
    return proc.stdout.strip()

check(socket.gethostname()=='lima-noca-work','Unexpected VM hostname')
mount=execute('findmnt','-n','-M','/workspace','-o','FSTYPE,OPTIONS').split()
check(len(mount)==2 and mount[0]=='virtiofs' and 'rw' in mount[1].split(',')
      and os.access('/workspace',os.W_OK|os.X_OK),'Missing writable /workspace virtiofs mount')
ip=[a['local'] for nic in json.loads(execute('ip','-j','-4','addr','show','dev','lima0'))
    for a in nic['addr_info'] if ipaddress.ip_address(a['local']) in ipaddress.ip_network('192.168.64.0/24')]
check(len(ip)==1,'No unique Lima address')
base='https://'+ip[0]+':8002/'
root=Path('/opt/noca/services/0.0.2')
check(root.is_dir(),'Expected NOCA controllers 0.0.2')
os.chdir(root)
# Only read and set the tracked directory. No shell execution via raw HTTP.
def api(route,method='GET'):
    curl=['/usr/bin/curl','-q','-sS','--noproxy','*','--max-time','12',
          '--cacert','service-tls/ca.pem','--variable','token@service-auth-token',
          '--expand-header','Authorization: Bearer {{token:trim}}',
          '--request',method,'--write-out','\n%{http_code}',base+route]
    if not os.access('service-auth-token',os.R_OK): curl=['sudo','-n',*curl]
    r=subprocess.run(curl,stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
    check(r.returncode==0,'Directory API transport error (curl '+str(r.returncode)+')')
    content,_,code=r.stdout.rpartition(b'\n')
    status=int(code)
    check(200<=status<300,'Directory API HTTP '+str(status))
    if method=='GET':
        value=json.loads(content)
        check(isinstance(value,dict),'Unexpected directory response')
        return value

def current():
    s=api('command/working-directory').get('working_directory')
    check(isinstance(s,str) and s.startswith('/') and s.isprintable(),'Unexpected working-directory response')
    return s
before=current()
target=sys.argv[1] if len(sys.argv)>1 else ''
if target:
    check(os.path.isdir(target),'Requested directory no longer exists')
    if before!=target:
        api('command/working-directory?'+urllib.parse.urlencode({'path':target}),'POST')
    check(current()==target,'Controller did not retain requested directory')
print(json.dumps({'before':before,'current':current() if target else before}))
"""

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def run(*args):
    r=subprocess.run(args,capture_output=True,text=True,timeout=90)
    if r.returncode:
        if args[0]==LIMA:
            raise RuntimeError('Guest verification failed. '+ascii((r.stderr.strip().splitlines() or ['Check Lima.'])[-1])[:280])
        raise RuntimeError('Failed: '+str(args[0])+' '+str(args[1]))
    return r.stdout

def idle():
    if (HOME/'.colima/default/docker.sock').is_socket():
        os.environ.setdefault('DOCKER_HOST','unix://'+str(HOME/'.colima/default/docker.sock'))
    listing=run(NOCA,'sandbox','list')
    require([BOX,'ready','regular',VM] in [row.split()[:4] for row in listing.splitlines()],
            'Expected nemotron-3 linked to noca-work.')
    obj=json.loads(run(NOCA,'task','list',BOX,'-o','json'))
    if isinstance(obj,dict):
        require(obj.get('ok') is not False,'Task lookup failed.')
        obj=obj.get('data',obj)
    rows=obj.get('tasks') if isinstance(obj,dict) else obj
    require(isinstance(rows,list),'Cannot establish idle status.')
    require(all((r.get('status') or r.get('state')) in {'succeeded','completed','failed','stopped','canceled','cancelled','aborted'} for r in rows),
            'Unfinished task. Finish it before changing the shared working directory.')

def guest(dest):
    if dest: idle()
    d=json.loads(run(LIMA,'shell','--workdir=/',VM,'--','/usr/bin/python3','-I','-c',GUEST,*([dest] if dest else [])))
    if dest: require(d['current']==dest,'Unexpected working directory after update.')
    print('NOCA terminal  '+ascii(d['before'])+' -> '+ascii(d['current']) if dest else 'NOCA terminal  '+ascii(d['current']))
    if dest: print('Verified tracked directory and writable virtiofs mount.',flush=True)
    return d

def save(p,data,mode=0o600):
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        f.write(data)
        os.fchmod(f.fileno(),mode)
    os.replace(f.name,p)

def build(data,python):
    spec=plistlib.loads(data)
    args=spec['ProgramArguments']
    require(spec['Label']=='local.noca.controllers' and args[:2]==['/bin/bash','-c'] and len(args)==3,
            'Unexpected controller LaunchAgent. Left unchanged.')
    body=args[2]
    require(body.count(ANCHOR)==1 and 'vm services start noca-work; then' in body and MARK not in body and 'noca-dev' not in body,
            'Unexpected controller startup script. Left unchanged.')
    command=shlex.join([python,'-I',str(SAVE/'helper.py'),'--reset'])
    hook=('            '+MARK+'\n'
          '            for delay in 0 5 10 15 30; do\n'
          '                /bin/sleep "$delay"\n'
          '                '+command+' && break\n'
          '                if (( delay == 30 )); then exit 1; fi\n'
          '            done\n')
    args[2]=body.replace(ANCHOR,hook+ANCHOR)
    subprocess.run(['/bin/bash','-n','-c',args[2]],check=True)
    return plistlib.dumps(spec,sort_keys=False)

def verify_task():
    idle()
    task='cwd-'+uuid.uuid4().hex
    args=[BOX,'--task-id',task]
    print('Checking with a single auto-approved NOCA task:',task,flush=True)
    query=('Use the linked terminal. Run exactly one command: pwd -P. '
           'Do not change directories or specify a working directory. '
           'Do not use any other command or edit files. Report only the exact output.')
    run(NOCA,'task','start',*args,'--approve-tools','--query',query)
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        obj=json.loads(run(NOCA,'task','result',*args,'-o','json'))
        obj=obj.get('data',obj)
        require(obj.get('task_id')==task,'Unexpected task result ID.')
        status=obj.get('status') or obj.get('state')
        if status in {'succeeded','completed','failed','aborted','cancelled','canceled','stopped','paused','interrupted','awaiting_feedback','awaiting_input'}:
            break
        time.sleep(3)
    else:
        raise RuntimeError('Timed out waiting. Check the task before retrying: '+task)
    obs=[o for step in obj.get('steps',[]) for o in (step.get('observations') or []) if o.get('tool')=='terminal']
    require(len(obs)==1, 'Expected one terminal observation. Task '+task+' status '+str(status)+', observed '+str(len(obs))+'.')
    result=obs[0].get('result') or {}
    require(result.get('success') is True and result.get('return_code')==0,'Terminal check failed. See task '+task)
    require(result.get('working_directory')==WORK and str(result.get('output','')).rstrip('\r\n')==WORK,
            'Terminal observation did not confirm /workspace. Inspect task '+task)
    print('Terminal output and recorded working directory both match /workspace.',flush=True)
    require(status in {'succeeded','completed'},'Terminal check passed but task ended with '+str(status)+'.')
    idle()
    require(guest('')['current']==WORK,'Tracked directory changed during verification.')

def main(mode,auto=False):
    require(sys.platform=='darwin','Run on your Mac.')
    if mode=='status':
        guest('');return
    if mode=='reset':
        guest(WORK);return
    require(PLIST.is_file() and not PLIST.is_symlink() and PLIST.stat().st_uid==os.getuid(),'Check the controller LaunchAgent.')
    old=PLIST.read_bytes()
    backup=SAVE/'original.plist'
    meta=SAVE/'state.json'
    if meta.is_file():
        info=json.loads(meta.read_text())
        require(hashlib.sha256(old).hexdigest()==info['hash'],'LaunchAgent changed since installation. Preserving it.')
        if mode=='undo':
            before=backup.read_bytes()
            require(hashlib.sha256(before).hexdigest()==info['original'],'Unexpected backup.')
            guest(info['cwd'])
            require(PLIST.read_bytes()==old,'LaunchAgent changed. Stopping.')
            save(PLIST,before,info['mode'])
            SAVE.rename(SAVE.with_name('noca-workspace.previous-'+os.urandom(4).hex()))
            print('Original login job restored for next login.')
        else:
            guest(WORK)
            if auto: verify_task()
            print('Login hook already installed.')
        return
    require(mode=='install','No saved installation to undo.')
    require(not SAVE.exists(),'Existing helper folder without a record. Preserving it.')
    python=sys.executable
    for opt in ('/opt/homebrew/bin/python3',f'/opt/homebrew/opt/python@{sys.version_info.major}.{sys.version_info.minor}/bin/python3.{sys.version_info.minor}'):
        if os.path.isfile(opt) and os.path.samefile(opt,python):
            python=opt;break
    updated=build(old,python)
    source=Path(__file__).read_bytes()
    compile(source,'helper.py','exec')
    result=guest(WORK)
    if auto: verify_task()
    if result['before']==WORK:
        print('Already at /workspace. Undo restores this pre-install state.')
    SAVE.mkdir(mode=0o700,parents=True)
    save(backup,old)
    save(SAVE/'helper.py',source)
    info={'cwd':result['before'],'mode':PLIST.stat().st_mode & 0o777,'hash':hashlib.sha256(updated).hexdigest(),'original':hashlib.sha256(old).hexdigest()}
    save(meta,json.dumps(info).encode())
    require(PLIST.read_bytes()==old,'LaunchAgent changed. Stopping.')
    save(PLIST,updated,info['mode'])
    try:
        run('/usr/bin/plutil','-lint',str(PLIST))
    except Exception:
        if PLIST.read_bytes()==updated:
            save(PLIST,old,info['mode'])
            SAVE.rename(SAVE.with_name('noca-workspace.failed-'+os.urandom(4).hex()))
        raise
    print('Login hook installed for next login. Backup:',backup)
    print('Undo with python3 -I ~/.local/share/noca-workspace/helper.py --undo')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    action=parser.add_mutually_exclusive_group(required=True)
    for mode in ('status','reset','install','undo'):
        action.add_argument('--'+mode,action='store_const',const=mode,dest='mode')
    parser.add_argument('--verify-auto',action='store_true',help='With --install only. Start one auto-approved NOCA task to check pwd -P before updating the login job.')
    args=parser.parse_args()
    if args.verify_auto and args.mode!='install': parser.error('Use --verify-auto only with --install')
    try: main(args.mode,args.verify_auto)
    except (OSError,RuntimeError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:
        sys.exit('Stopped. '+str(e)[:450])
