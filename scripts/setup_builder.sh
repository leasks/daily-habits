#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=/opt/aurora-builder
state=/var/lib/aurora-builder
etc=/etc/aurora-builder
stage_builder_files() {
  local directory=$1 package=$2
  install -d -m755 "$directory/app"
  /usr/bin/python3 -I scripts/builder_package.py "$package" "$directory/codex"
  install -m644 app/builder_{admin,policy,runner,proxy,service,demo}.py "$directory/app/"
  install -m644 builder/aurora-* "$directory/"
}
case ${1:---dry-run} in
  --stage)
    (( EUID != 0 )) || exit 1
    [[ ${3:?new staging directory} == /* && ! -e $3 && ! -L $3 ]] || exit 1
    mkdir -m700 "$3"
    stage_builder_files "$3" "${2:?downloaded package}"
    exit ;;
  --dry-run)
    echo 'Optional builder only. Creates aurora-builder, installs native CLI and inactive units.'
    /usr/bin/python3 -I scripts/builder_package.py url
    echo 'Requires python3 >=3.11, git, bubblewrap, systemd, curl and a separate credential.'
    exit ;;
  --download)
    (( EUID != 0 )) || exit 1
    url=$(/usr/bin/python3 -I scripts/builder_package.py url)
    curl --fail --silent --show-error "$url" --output "${2:?new package path}"
    exit ;;
  --install) (( EUID == 0 )) || exit 1 ;;
  *) exit 2 ;;
esac
umask 077
id aurora >/dev/null
for path in /usr/bin/{git,bwrap,python3,systemctl}; do test -x "$path"; done
/usr/bin/python3 -I -c 'import sys;sys.exit(sys.version_info<(3,11))'
for path in "$state/results" "$base/app" "$base/sources" "$etc/projects.json"; do
  [[ ! -L $path ]] || exit 1
done
for path in "$base" "$state" "$etc"; do
  [[ ! -L $path && ( ! -e $path || -f $etc/.managed ) ]] || { echo "Review existing $path"; exit 1; }
done
if id aurora-builder 2>/dev/null; then
  [[ -f $etc/.managed && $(id -Gn aurora-builder) == aurora-builder && $(id -u aurora-builder) != 0 ]] || exit 1
fi
for unit in builder/aurora-*; do
  dest="/etc/systemd/system/${unit##*/}"
  [[ ! -L $dest && ( ! -e $dest || -f $etc/.managed ) ]] || exit 1
done
if systemctl is-active --quiet aurora-commission.timer aurora-commission.service aurora-engineering.socket; then
  echo 'Stop optional timer and socket before installing'; exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
install -m600 "${2:?reviewed package path}" "$tmp/cli.tgz"
stage_builder_files "$tmp" "$tmp/cli.tgz"
install -d -m755 "$etc" "$base" "$base/app" "$base/sources"
touch "$etc/.managed"
if ! id aurora-builder &>/dev/null; then
  useradd --system --user-group --home-dir "$state" --no-create-home --shell /usr/sbin/nologin aurora-builder
fi
install -d -o aurora-builder -g aurora-builder -m700 "$state" "$state/results"
install -m755 "$tmp/codex" "$base/codex"
install -m644 "$tmp"/app/*.py "$base/app/"
if [[ ! -e $etc/projects.json ]]; then
  echo '[]' > "$etc/projects.json"
  chmod 644 "$etc/projects.json"
fi
install -m644 "$tmp"/aurora-* /etc/systemd/system/
systemctl daemon-reload
echo 'Installed inactive. No credential or execution policy changed.'
