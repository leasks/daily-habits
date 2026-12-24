#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=/opt/aurora-builder
state=/var/lib/aurora-builder
etc=/etc/aurora-builder
modules=(app/builder_{admin,policy,runner,proxy,service,demo,chat,client}.py app/version.py)
stage_builder_files() {
  local directory=$1 package=$2
  install -d -m755 "$directory/app"
  /usr/bin/python3 -I scripts/builder_package.py "$package" "$directory/codex"
  install -m644 "${modules[@]}" "$directory/app/"
  install -m644 builder/aurora-* "$directory/"
}
case ${1:---dry-run} in
  --check)
    for module in "${modules[@]}"; do
      cmp "$module" "$base/$module" || { echo 'Builder code differs or absent'; exit 1; }
    done
    for unit in builder/aurora-*; do
      cmp "$unit" "/etc/systemd/system/${unit##*/}" || { echo 'Builder units differ or absent'; exit 1; }
    done
    (cd "$base" && sha256sum --check codex.sha256)
    /usr/bin/python3 -B -m app.builder_admin version
    echo 'Builder runtime matches this checkout. Review local systemd overrides separately.'
    exit ;;
  --stage)
    (( EUID != 0 )) || exit 1
    [[ ${3:?new staging directory} == /* && ! -e $3 && ! -L $3 ]] || exit 1
    mkdir -m700 "$3"
    stage_builder_files "$3" "${2:?downloaded package}"
    exit ;;
  --dry-run)
    echo 'Optional builder only. Creates aurora-builder, installs native CLI and inactive units.'
    /usr/bin/python3 -I scripts/builder_package.py url
    echo 'Requires python3 >=3.11, git, bubblewrap, systemd >=257 for the private subscription client, curl. ChatGPT mode needs no API key.'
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
test -s /etc/ssl/certs/ca-certificates.crt || { echo "Missing system CA bundle. Check ca-certificates before installing."; exit 1; }
for path in /usr/bin/{git,bwrap,python3,systemctl}; do test -x "$path"; done
/usr/bin/python3 -I -c 'import sys;sys.exit(sys.version_info<(3,11))'
for path in "$base/client-root" "$state/codex-home" "$state/results" "$base/app" "$base/sources" "$etc/projects.json"; do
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
if systemctl is-active --quiet aurora-commission.timer aurora-commission.service aurora-engineering.socket aurora-codex.socket 'aurora-codex@*.service' 'aurora-engineering@*.service'; then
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
if [[ ! -e "$state/codex-home" ]]; then
  install -d -o aurora-builder -g aurora-builder -m700 "$state/codex-home"
fi
root="$base/client-root"
# The client refuses to run outside this root.
install -d -m755 "$root" "$root"/{dev,proc,sys,usr,etc,work,tmp,scratch,identity,app}
install -m644 /dev/null "$root/.aurora-client-root"
install -d -m755 "$root/etc/ssl/certs"
for placeholder in codex ca-bundle.crt etc/hosts etc/resolv.conf; do
  install -m644 /dev/null "$root/$placeholder"
done
for name in bin lib lib64; do
  if [[ ! -L "$root/$name" ]]; then ln -s "usr/$name" "$root/$name"; fi
  [[ $(readlink "$root/$name") == "usr/$name" ]] || exit 1
done
if [[ ! -d "$root/work/.git" ]]; then
  env -i PATH=/usr/bin:/bin HOME=/nonexistent GIT_CONFIG_NOSYSTEM=1 /usr/bin/git init --template= -q "$root/work"
  chmod -R a+rX "$root/work/.git"
fi
install -m755 "$tmp/codex" "$base/codex"
(cd "$base" && sha256sum codex >codex.sha256 && chmod 644 codex.sha256)
install -m644 "$tmp"/app/*.py "$base/app/"
if [[ ! -e $etc/projects.json ]]; then
  echo '[]' > "$etc/projects.json"
  chmod 644 "$etc/projects.json"
fi
install -m644 "$tmp"/aurora-* /etc/systemd/system/
systemctl daemon-reload
echo 'Installed inactive. No credential or execution policy changed.'
