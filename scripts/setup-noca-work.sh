#!/bin/bash
# Dedicated Debian target. Review docs/setup.md and SECURITY.md first.
# Mac host, Bash 3.2+. Only noca-work is ever provisioned. No sandbox relinking.
set +x
set -euo pipefail
umask 077
trap 'echo "Setup failed on line $LINENO (exit $?)." >&2' ERR
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
[ "$#" -le 1 ] || { echo "Expected at most one mode" >&2; exit 2; }
vm=noca-work
controller_tag=v0.0.2
packages='ca-certificates curl git jq lsof procps iproute2 python3 python3-venv tar gzip unzip xauth xvfb openbox x11-utils x11-xserver-utils xdotool xclip dbus-x11 dbus-user-session at-spi2-core gir1.2-atspi-2.0 python3-gi chromium fonts-liberation'
if [ "${1:-}" = --print-packages ]; then printf '%s\n' "$packages"; exit 0; fi
project="$HOME/Projects/noca-dev"
register=0
create=0
case "${1:-}" in
  --register) register=1 ;;
  --create-and-register) register=1; create=1 ;;
  '') ;;
  *) echo 'Usage: bash setup-noca-work.sh [--register|--create-and-register]' >&2; exit 2 ;;
esac
die() { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || die 'Run on the Apple Silicon Mac.'
[ "$(id -u)" != 0 ] || die 'Run as your Mac login user, without sudo.'
for program in limactl jq; do command -v "$program" >/dev/null || die "Missing $program"; done
if [ "$register" = 1 ]; then
  command -v noca >/dev/null || die 'NOCA CLI was not found.'
  cli_version=$(noca version 2>&1)
  case "$cli_version" in
    "noca ${controller_tag#v}"|"noca ${controller_tag#v} "*) ;;
    *) die "Expected NOCA ${controller_tag#v}. Found $cli_version" ;;
  esac
  help=$(noca vm add --help 2>&1)
  for flag in --password-stdin --service-tag --kind --user --host --name --port; do
    [[ "$help" == *"$flag"* ]] || die "NOCA does not advertise $flag."
  done
fi
tmp=$(mktemp -d "${TMPDIR:-/tmp}/noca-setup.XXXXXXXX")
probe=''
lock_on_error=0
guest() { limactl shell --workdir=/ "$vm" -- "$@"; }
cleanup() {
  if [ "$lock_on_error" = 1 ]; then
    echo 'Registration interrupted. Restoring guest password lock.' >&2
    guest sudo -n passwd -l "$account" </dev/null >/dev/null || echo 'WARNING: Check the guest password lock manually.' >&2
  fi
  [ -z "$probe" ] || rm -f "$probe"
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
if [ "$create" = 1 ]; then
  if [ -L "$project" ] || [ -L "$HOME/Projects" ]; then die 'Select a real project directory.'; fi
  mkdir -p "$project"
  mounts=$(jq -cn --arg dir "$project" '[{location:$dir, mountPoint:"/workspace", writable:true}]')
  limactl create --yes --name="$vm" --vm-type=vz --arch=aarch64 --cpus=2 --memory=2 --disk=20 \
    --containerd=none --network=vzNAT --mount-type=virtiofs \
    --set ".plain = false | .mounts = $mounts" \
    --set '.portForwards = [{"guestIP":"0.0.0.0","guestIPMustBeZero":false,"proto":"any","ignore":true}]' template:debian-13
fi
echo '1/5 Checking noca-work and the single shared project directory'
[ -d "$project" ] && [ ! -L "$project" ] && [ ! -L "$HOME/Projects" ] || die "Expected a local directory at $project."
state=$(limactl list --json "$vm" | jq -er 'select(.name=="noca-work") | .status') || die 'Create noca-work first.'
case "$state" in
  Running) ;;
  Stopped) limactl start "$vm" ;;
  *) die "Unexpected VM state: $state" ;;
esac
account=$(guest id -un)
[ "$account" = "$(id -un)" ] && [[ "$account" =~ ^[a-zA-Z_][a-zA-Z0-9_.-]*$ ]] || die 'Guest username mismatch.'
probe=$(mktemp "$project/.noca-probe.XXXXXXXX")
printf 'mac\n' >"$probe"
guest bash -s -- "${probe##*/}" <<'CHECK'
set -eu
. /etc/os-release
[ "$ID:$VERSION_ID:$(uname -m)" = debian:13:aarch64 ] || { echo 'Expected Debian 13 ARM64.'; exit 1; }
[ "$(findmnt -rn -t virtiofs,9p,fuse.sshfs -o TARGET)" = /workspace ] || { echo 'Unexpected shared mounts.'; exit 1; }
[ "$(findmnt -rn -M /workspace -o FSTYPE)" = virtiofs ] || exit 1
[ "$(cat "/workspace/$1")" = mac ] || exit 1
printf 'guest\n' >"/workspace/$1"
sudo -n true
CHECK
[ "$(cat "$probe")" = guest ] || die 'Two-way sharing check failed.'
rm -f "$probe"
probe=''
echo '2/5 Installing Debian dependencies and starting the user display'
guest bash -s -- $packages <<'GUEST'
set -euo pipefail
umask 022
packages="$*"
if ! (dpkg-query -W -f='${db:Status-Status}\n' $packages 2>/dev/null | awk '$1!="installed"{bad=1} END{exit bad}'); then
  sudo -n apt-get -q -o Acquire::Retries=3 update </dev/null
  sudo -n env DEBIAN_FRONTEND=noninteractive apt-get -y -q --no-install-recommends install $packages </dev/null
fi
uid=$(id -u)
sudo -n loginctl enable-linger "$(id -un)"
export XDG_RUNTIME_DIR="/run/user/$uid"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
sudo -n systemctl start "user@$uid.service"
export DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority"
mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/noca-display.service"
if [ -e "$unit" ] && ! grep -qx '# Managed by setup-noca-work' "$unit"; then
  echo 'An unmanaged display unit exists. Leaving it unchanged.' >&2
  exit 1
fi
# Recover a unit from the first installer without interrupting a healthy desktop.
if [ -e "$unit" ] && ! systemctl --user is-active --quiet noca-display.service; then
  if systemctl --user is-failed --quiet noca-display.service; then
    systemctl --user reset-failed noca-display.service
  fi
  systemctl --user stop noca-display.service
fi
cat >"$unit" <<'UNIT'
# Managed by setup-noca-work
[Unit]
Description=NOCA virtual display
Requires=dbus.socket
After=dbus.socket
StartLimitIntervalSec=60
StartLimitBurst=3

[Service]
Type=simple
Environment=DBUS_SESSION_BUS_ADDRESS=unix:path=%t/bus
Environment=DISPLAY=:0
Environment=XAUTHORITY=%h/.Xauthority
ExecStartPre=/usr/bin/touch %h/.Xauthority
ExecStartPre=/usr/bin/chmod 600 %h/.Xauthority
ExecStartPre=/usr/bin/dbus-update-activation-environment --systemd DISPLAY XAUTHORITY
ExecStart=/usr/bin/xvfb-run -n 0 -f %h/.Xauthority -s "-screen 0 1280x800x24 -nolisten tcp" /usr/bin/openbox
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
# The user manager may have started before dbus-user-session was installed.
systemctl --user start dbus.socket
if ! busctl --user --timeout=5s call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus GetId >/dev/null; then
  echo "The user bus did not respond at $DBUS_SESSION_BUS_ADDRESS. Stopping before registration." >&2
  systemctl --user status dbus.socket dbus.service --no-pager || true
  exit 1
fi
echo 'User D-Bus is responding.'
if ! systemctl --user enable --now noca-display.service; then
  journalctl --user -u noca-display.service -b -n 12 --no-pager >&2 || true
  exit 1
fi
for n in $(seq 1 30); do
  if xdpyinfo >/dev/null 2>&1 && xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep 'window id' >/dev/null; then
    timeout 10s python3 -c 'import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
Atspi.init()
desktop = Atspi.get_desktop(0)
if desktop is None or not desktop.get_name():
    raise SystemExit("No AT-SPI desktop")' || { echo 'AT-SPI desktop probe failed.' >&2; exit 1; }
    echo 'Display and AT-SPI desktop ready.'
    exit 0
  fi
  sleep 1
done
systemctl --user status noca-display.service --no-pager || true
exit 1
GUEST
if [ "$register" = 0 ]; then
  echo 'Prepared noca-work. SSH, cloud-init and the NOCA registry are unchanged.'
  exit 0
fi
echo '3/5 Checking the guest network and NOCA registry'
ip=$(guest ip -o -4 addr show dev lima0 | awk '{split($4,a,"/"); print a[1]}')
[[ "$ip" =~ ^192\.168\.64\.[0-9]{1,3}$ ]] && [ "$ip" != '192.168.64.1' ] || die 'Unexpected guest address.'
hostip=$(guest ip -4 route show default dev lima0 | awk '$2=="via"{print $3;exit}')
[ "$hostip" = 192.168.64.1 ] || die 'Unexpected gateway on lima0.'
/sbin/ifconfig bridge100 | grep 'inet 192\.168\.64\.1 ' >/dev/null || die 'Mac bridge address did not match.'
echo "Guest $ip, Mac $hostip"
noca vm list -o json >"$tmp/list.json"
jq -e 'if type=="array" then . else .vms end | type=="array"' "$tmp/list.json" >/dev/null || die 'Unrecognized NOCA registry format.'
if jq -e '.. | objects | select(.name?=="noca-work")' "$tmp/list.json" >/dev/null; then
  jq -e --arg ip "$ip" '.. | objects | select(.name?=="noca-work") | select(any(.. | strings; .==$ip))' "$tmp/list.json" >/dev/null || die 'Existing registration has a different or unrecognized host. Check NOCA before continuing.'
  echo 'Existing registration found. Checking it without changing passwords or trust.'
  noca vm services start "$vm"
  noca vm services status "$vm"
  exit 0
fi
if jq -e --arg ip "$ip" '.. | strings | select(.==$ip)' "$tmp/list.json" >/dev/null; then
  die 'The guest IP is already registered to another VM.'
fi
guest cat /etc/ssh/ssh_host_ed25519_key.pub >"$tmp/guest.pub"
ssh-keygen -lf "$tmp/guest.pub"
noca vm trust --host "$ip" --port 22 --host-key-file "$tmp/guest.pub"
echo '4/5 Restricting SSH password use and preserving the completed cloud-init user setup'
guest sudo -n bash -s -- "$account" "$hostip" "$ip" <<'ACCESS'
set -euo pipefail
user=$1
sourceip=$2
guestip=$3
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ "$(passwd -S "$user" | awk '{print $2}')" = L ] || { echo 'Refusing to replace an active guest password.'; exit 1; }
# Preserve any locked pre-existing password unless this installer generated it on a failed attempt.
if ! getent shadow "$user" | awk -F: '$2 ~ /^[!*]+$/ {ok=1} END {exit !ok}'; then
  [ -f /etc/ssh/.noca-work-generated ] || { echo 'Pre-existing guest credential detected. Stopping.'; exit 1; }
fi
config=/etc/cloud/cloud.cfg
marker=/var/lib/cloud/sem/config_users_groups.once
if grep -Eq '^ +-[[:blank:]]+users-groups[[:blank:]]*$' "$config"; then
  test -s /var/lib/cloud/instance/sem/config_users_groups || { echo "Missing completed cloud-init user setup. Stopping."; exit 1; }
  cp -an "$config" "$config.before-noca"
  mkdir -p /var/lib/cloud/sem
  cp -n /var/lib/cloud/instance/sem/config_users_groups "$marker"
  sed -i -E 's/^([[:blank:]]*-[[:blank:]]+)users-groups[[:blank:]]*$/\1[users-groups, once]/' "$config"
fi
test -s "$marker"
python3 -c 'import yaml; m=yaml.safe_load(open("/etc/cloud/cloud.cfg"))["cloud_init_modules"]; assert ["users-groups","once"] in m and "users-groups" not in m'
sshd=/usr/sbin/sshd
file=/etc/ssh/sshd_config
"$sshd" -t
"$sshd" -T | grep '^passwordauthentication no$' >/dev/null || { echo 'Unexpected SSH defaults. Stopping.'; exit 1; }
[ ! -L "$file" ]
cp -an "$file" "$file.before-noca"
draft=$(mktemp /etc/ssh/sshd_config.noca.XXXXXXXX)
trap 'rm -f "$draft"' EXIT
cp -p "$file" "$draft"
if ! grep -qx '# BEGIN setup-noca-work' "$file"; then
  printf '\n# BEGIN setup-noca-work\nMatch User %s Address %s LocalAddress %s\n    PasswordAuthentication yes\n# END setup-noca-work\n' "$user" "$sourceip" "$guestip" >>"$draft"
fi
"$sshd" -t -f "$draft"
check_ssh() {
  "$sshd" -T -f "$draft" -C "user=$1,addr=$2,laddr=$guestip,lport=22" | grep -x "passwordauthentication $3" >/dev/null
}
check_ssh "$user" "$sourceip" yes
check_ssh "$user" 192.168.64.254 no
check_ssh root "$sourceip" no
if ! cmp -s "$draft" "$file"; then mv "$draft" "$file"; fi
systemctl reload ssh.service
ACCESS
echo "5/5 Deploying signed NOCA controllers $controller_tag on $vm"
secret=$(/usr/bin/openssl rand -hex 32)
[ "${#secret}" = 64 ] || die 'Could not generate the guest password.'
lock_on_error=1
printf '%s:%s\n' "$account" "$secret" | guest sudo -n chpasswd
guest sudo -n touch /etc/ssh/.noca-work-generated
if ! printf '%s\n' "$secret" | noca vm add --kind byovm --name "$vm" --host "$ip" --port 22 --user "$account" --service-tag "$controller_tag" --password-stdin; then
  unset secret
  die 'NOCA registration failed. The working fallback has not been changed.'
fi
unset secret
lock_on_error=0
guest sudo -n rm -f /etc/ssh/.noca-work-generated
noca vm services status "$vm"
echo 'Registered noca-work. No sandbox links or Mac login jobs changed.'
