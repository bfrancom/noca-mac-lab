import os,subprocess,tempfile,pathlib,sys
from pathlib import Path
src=Path('scripts/setup-noca-work.sh').read_text()
packages = subprocess.check_output(['bash','scripts/setup-noca-work.sh','--print-packages'],text=True).split()
assert {'at-spi2-core','gir1.2-atspi-2.0','python3-gi'} <= set(packages)
print('PASS accessibility packages')
guest_cmds=['CHECK','GUEST','ACCESS']
for name in guest_cmds:
    sub=src.split("<<'"+name+"'\n",1)[1].split('\n'+name+'\n')[0]+'\n'
    subprocess.run(['bash','-n'],input=sub,text=True,check=True)
subprocess.run(['bash','-n'],input=src,text=True,check=True)
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    for f in ['guest','guest/etc/cloud','guest/etc/ssh','guest/var/lib/cloud/instance/sem','.local/bin','Projects/noca-dev']:
        (root/f).mkdir(parents=True,exist_ok=True)
    def fake(cmd,code):
        p=root/'.local/bin'/cmd
        p.write_text('#!/bin/bash\nset -eu\n'+code+'\n')
        p.chmod(0o755)
    fake('uname','if [ "$1" = -s ]; then echo Darwin; elif [ -n "${GUEST:-}" ]; then echo aarch64; else echo arm64; fi')
    fake('id','if [ "$1" = -un ]; then echo labuser; else echo 501; fi')
    fake('ifconfig','echo "inet 192.168.64.1 netmask 0x"')
    fake('limactl','''if [[ "$1" == list ]]; then echo '{"name":"noca-work","status":"Running"}'; exit; fi
[[ "$1 $2 $3 $4" = 'shell --workdir=/ noca-work --' ]] || exit 78
shift 4
export GUEST=1 HOME="$BASE/guest"
if [[ "$1" == cat && "$2" == /etc/ssh/ssh_host_ed25519_key.pub ]]; then echo fakepub; exit; fi
exec "$@"''')
    fake('findmnt','if [[ "$*" == *FSTYPE* ]]; then echo virtiofs; elif [[ "$MODE" == extra ]]; then echo /Users; else echo /workspace; fi')
    fake('sudo','[[ "$1" = -n ]]; shift; exec "$@"')
    for exe in ['xdpyinfo','loginctl','ssh-keygen','apt-get']: fake(exe,'exit 0')
    fake('systemctl','''
echo "$*" >>"$BASE/commands"
case "$*" in
  "--user is-active --quiet noca-display.service") exit 1;;
  "--user start dbus.socket") grep -q -- "--user daemon-reload" "$BASE/commands"; touch "$BASE/socket";;
  "--user enable --now noca-display.service")
    test -f "$BASE/bus-ok"
    grep -qx 'Requires=dbus.socket' "$HOME/.config/systemd/user/noca-display.service"
    grep -qx 'Environment=DBUS_SESSION_BUS_ADDRESS=unix:path=%t/bus' "$HOME/.config/systemd/user/noca-display.service";;
esac''')
    fake('busctl','''
test -f "$BASE/socket"
[[ "$1" == "--user" && "$DBUS_SESSION_BUS_ADDRESS" == "unix:path=/run/user/501/bus" ]]
[[ "$MODE" != "nobus" ]]
touch "$BASE/bus-ok"''')
    fake('dpkg-query','if [[ "$MODE" = "recovery" ]]; then echo installed; else exit 1; fi')
    fake('python3', '''if [[ "$2" == *Atspi* ]]; then [[ "$MODE" != noatspi ]]; else exec "$PYTHON" "$@"; fi''')
    fake('xprop','echo "window id 0x12"')
    fake('passwd','if [ "$1" = -S ]; then if [[ "$MODE" = active ]]; then echo labuser P; else echo labuser L; fi; else echo "locked" >>"$BASE/history"; fi')
    fake('getent','echo labuser:!*:0')
    fake('sshd','''if [[ "$1" == -t ]]; then exit 0; fi
if [[ "$*" == *"user=labuser,addr=192.168.64.1,"* ]]; then echo passwordauthentication yes; else echo passwordauthentication no; fi''')
    fake('ip','if [[ "$*" == *addr* ]]; then echo "2: lima0 inet 192.168.64.3/24"; else echo "default via 192.168.64.1"; fi')
    fake('chpasswd','read line; [[ "$line" =~ ^labuser:[0-9a-f]{64}$ ]]; echo "$line" >"$BASE/key"')
    fake('noca','''echo "$*" >>"$BASE/history"
if [[ "$1" == version ]]; then
  if [[ "$MODE" == dev ]]; then echo "noca 0.0.3 (commit: test)"; else echo "noca 0.0.2 (commit: 0807956, built: 2026-12-23T04:22:46Z)"; fi
  exit 0
fi
case "$2" in
  add) if [[ "$3" == --help ]]; then echo --password-stdin --service-tag --kind --user --name --host --port; else [[ "$*" == *"--service-tag v0.0.2 --password-stdin"* ]] || exit 26; read secret; [[ "labuser:$secret" = "$(cat "$BASE/key")" ]] || exit 25; [[ "$MODE" != fail ]] || exit 1; echo CREATED; fi;;
  list) if [[ "$MODE" == registered ]]; then echo '{"vms":[{"name":"noca-work","host":"192.168.64.3"}]}'; else echo '{"vms":[{"name":"noca-dev","host":"192.168.64.2"}]}'; fi;;
  services) echo RUNNING;;
  trust) test -s "${!#}";;
esac''')
    (root/'guest/etc/cloud/cloud.cfg').write_text('cloud_init_modules:\n - users-groups\n - ssh\n')
    (root/"guest/etc/ssh/ssh_host_ed25519_key.pub").write_text("fake-key")
    (root/'guest/etc/ssh/sshd_config').write_text('PasswordAuthentication no\n')
    (root/'guest/var/lib/cloud/instance/sem/config_users_groups').write_text('sample')
    (root/'guest/etc/os-release').write_text('ID=debian\nVERSION_ID=13\n')
    script=src.replace('export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"', 'export PATH="$HOME/.local/bin:$PATH"').replace('/sbin/ifconfig','ifconfig').replace('/usr/sbin/sshd','sshd').replace('export PATH=/usr/sbin:/usr/bin:/sbin:/bin','true').replace('/workspace/$1',d+'/Projects/noca-dev/$1').replace('/etc/',d+'/guest/etc/').replace('/var/lib/cloud/',d+'/guest/var/lib/cloud/')
    if any((root/'.local/bin'/name).is_file() is False for name in ('sudo','limactl','noca','passwd','chpasswd','systemctl')):
        raise RuntimeError("Missing fixture")
    for mode,code,expected in [('dev',1,'Expected NOCA 0.0.2'),('extra',1,'Unexpected shared mounts'),('prepare',0,'Prepared noca-work'),('noatspi',1,'AT-SPI desktop probe failed'),('nobus',1,'user bus did not respond'),('recovery',0,'Prepared noca-work'),('active',1,'Refusing'),('fail',1,'Restoring guest password lock'),('success',0,'Registered noca-work'),('registered',0,'Existing registration found')]:
        for f in ['socket','commands','bus-ok']:
            (root/f).unlink(missing_ok=True)
        env=dict(os.environ,PYTHON=sys.executable,MODE=mode,BASE=d,HOME=d,TMPDIR=d)
        res=subprocess.run(['bash','-c',script,'setup']+([] if mode in ('prepare','recovery') else ['--register']),env=env,text=True,capture_output=True,timeout=10)
        msg=res.stdout+res.stderr
        if res.returncode!=code or expected not in msg: print(mode,res.returncode,msg);sys.exit(1)
        assert not list((root/'Projects/noca-dev').iterdir())
        if (root/'key').exists():
            assert (root/'key').read_text().strip().split(':')[1] not in msg+(root/'history').read_text()
        if mode=='nobus':
            assert 'enable --now' not in (root/'commands').read_text()
            assert 'vm trust' not in (root/'history').read_text()
        if mode=='recovery':
            assert '--user stop noca-display.service' in (root/'commands').read_text()
            assert 'User D-Bus is responding' in msg
        print('PASS',mode)
    assert (root/'history').read_text().count('locked')==1
    assert (root/'guest/etc/cloud/cloud.cfg').read_text()=='cloud_init_modules:\n - [users-groups, once]\n - ssh\n'
    assert (root/'guest/etc/ssh/sshd_config').read_text().count('Match User labuser Address 192.168.64.1 LocalAddress 192.168.64.3')==1
