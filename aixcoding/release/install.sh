#!/usr/bin/env bash
# AIxCoding CLI native installer for Linux and macOS.
set -euo pipefail
echo '=== AIxCoding CLI 安装程序 ==='
base=http://aicoding.s.bocsys.cn/aixcoding/file/aixcoding
channel=prod
version=
force=0
digest=
fail() { printf '安装中止：%s\n' "$*" >&2; exit 1; }
usage() {
  echo '用法：bash install.sh [--force] [--version 0.38.0] [--channel prod|test] [--base-url 地址] [--sha256 摘要]'
}
while [ "$#" -gt 0 ]; do
  case "$1" in
    --force) force=1 ;;
    -h|--help) usage; exit 0 ;;
    --version|--channel|--base-url|--sha256)
      [ "$#" -ge 2 ] && [ -n "$2" ] || fail "$1 缺少参数"
      case "$1" in
        --version) version=$2 ;;
        --channel) channel=$2 ;;
        --base-url) base=${2%/} ;;
        --sha256) digest=$2 ;;
      esac
      shift ;;
    *) usage; fail "未知参数 $1" ;;
  esac
  shift
done
case "$channel" in prod|test) ;; *) fail '渠道只能是 prod 或 test' ;; esac
os=$(uname -s)
cpu=$(uname -m)
if [ "$os" = Darwin ] && [ "$(/usr/sbin/sysctl -n sysctl.proc_translated 2>/dev/null || true)" = 1 ]; then
  cpu=arm64
fi
case "$cpu" in
  arm64|aarch64) arch=aarch64; deb=arm64; mac=arm64; package_arch=arm64 ;;
  x86_64|amd64) arch=x86_64; deb=amd64; mac=x86_64; package_arch=x64 ;;
  *) fail "不支持的处理器 $cpu" ;;
esac
case "$os" in
  Linux)
    command -v apt >/dev/null && command -v dpkg-deb >/dev/null || fail '需要支持 DEB 和 apt 的 Linux 系统'
    [ "$(dpkg --print-architecture)" = "$deb" ] || fail '系统软件包架构与处理器不一致'
    system_bin=/usr/bin
    program=/opt/aixcoding-cli/aixcoding-cli
    ;;
  Darwin)
    system_bin=/usr/local/bin
    program=/usr/local/lib/aixcoding-cli/aixcoding-cli
    ;;
  *) fail "不支持的系统 $os" ;;
esac
download() { curl -fsSL --connect-timeout 15 --retry 2 "$@"; }
if [ -z "$version" ]; then
  echo '正在查询内网版本…'
  version=$(download "$base/channels/cli/$channel.txt") || fail '无法获取版本号，请检查内网连接'
fi
version=$(printf '%s' "$version" | tr -d '\r' | sed -E 's/^[[:space:]]*[vV]?//;s/[[:space:]]*$//')
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+([._-][a-zA-Z0-9._-]+)?$ ]] || fail '版本号格式无效'
echo "系统 $os / ${arch}，目标版本 $version"
# Mirror filenames changed at 0.38.1. Keep the full version in the URL.
IFS='._-' read -r major minor patch _ <<< "$version"
if (( 10#$major > 0 || 10#$minor > 38 || (10#$minor == 38 && 10#$patch >= 1) )); then
  if [ "$os" = Linux ]; then
    name="AIxCoding-cli-linux-${package_arch}-v${version}.deb"
  else
    name="AIxCoding-cli-macos-${package_arch}-v${version}.pkg"
  fi
elif [ "$os" = Linux ]; then
  name="aixcoding-cli_${version}_${deb}.deb"
else
  name="aixcoding-cli-macos-${arch}-v${version}.pkg"
fi

package_ready() {
  local current
  [ -x "$program" ] && [ "$system_bin/aixcoding" -ef "$program" ] &&
    [ "$system_bin/aixcoding-cli" -ef "$program" ] || return 1
  if [ "$os" = Linux ]; then
    current=$(dpkg-query -W -f='${Status} ${Version} ${Architecture}' aixcoding-cli 2>/dev/null) || return 1
    [ "$current" = "install ok installed $version $deb" ]
  else
    current=$(/usr/sbin/pkgutil --pkg-info cn.bocsys.aicoding.cli 2>/dev/null | awk '/^version:/{print $2}') || return 1
    [ "$current" = "$version" ] && file -Lb "$program" | grep -q "$mac"
  fi
}

finish_install() {
  local bin="${HOME:?}/.local/bin" cmd link target backup resolved actual commands=''
  actual=$("$system_bin/aixcoding-cli" --version </dev/null) || fail '系统版启动失败，未更改旧命令'
  [ "$actual" = "$version" ] || fail "系统版返回 ${actual}，与 $version 不符，未更改旧命令"
  for cmd in aixcoding aixcoding-cli; do
    link="$bin/$cmd"
    if [ -L "$link" ]; then
      target=$(readlink "$link")
      case "$target" in
        chrys|./chrys|"$bin/chrys")
          backup="$bin/.$cmd.before-setup.$$"
          ln -s "$target" "$backup" || fail "无法备份 $link"
          ln -sfn "$system_bin/$cmd" "$link" || fail "切换失败，备份位于 $backup"
          echo "已切换 $cmd 到 $system_bin/${cmd}，旧链接备份在 $backup"
          ;;
      esac
    fi
    resolved=$(command -v "$cmd" || true)
    if [ -z "$resolved" ] || [ ! "$resolved" -ef "$program" ]; then
      echo "提示：$cmd 未指向系统版。保留现有配置，请使用 $system_bin/$cmd" >&2
      continue
    fi
    commands="${commands:+$commands 或 }$cmd"
  done
  printf '\n✓ AIxCoding CLI %s\n\n安装目录：%s\n启动命令：%s\n' \
    "$1" "${program%/*}" "${commands:-$system_bin/aixcoding-cli}"
}

if [ "$force" = 0 ] && package_ready; then
  finish_install '已是当前版本，无需重复安装。'
  exit 0
fi
work=$(mktemp -d "${TMPDIR:-/tmp}/aixcoding.XXXXXXXX") || fail '无法创建临时目录'
work=$(CDPATH= cd -- "$work" && pwd -P) || fail '无法定位临时目录'
trap 'rm -rf "$work"' EXIT
pkg="$work/$name"
url="$base/releases/cli/$version/$name"
echo "正在下载安装程序：$name"
curl -fSL --progress-bar --connect-timeout 15 --retry 2 -o "$pkg" "$url" &&
  [ -s "$pkg" ] || fail '下载失败，请检查内网安装程序是否已发布'
echo '下载完成，正在检查安装包…'
if [ -n "$digest" ]; then
  [[ "$digest" =~ ^[a-fA-F0-9]{64}$ ]] || fail 'SHA-256 摘要格式无效'
  digest=$(printf '%s' "$digest" | tr 'A-F' 'a-f')
  if command -v sha256sum >/dev/null; then sum=$(sha256sum "$pkg"); else sum=$(shasum -a 256 "$pkg"); fi
  [ "${sum%% *}" = "$digest" ] || fail 'SHA-256 校验失败'
  echo 'SHA-256 校验通过'
fi
if [ "$os" = Darwin ]; then
  [ "$(head -c 4 "$pkg")" = xar! ] || fail '下载内容不是有效的 PKG 文件'
  receipt_time() {
    /usr/sbin/pkgutil --pkg-info cn.bocsys.aicoding.cli 2>/dev/null | awk '/^install-time:/{print $2}'
  }
  before=$(receipt_time || true)
  echo '请在 macOS 安装向导中完成安装。'
  open -W "$pkg" || fail '未能打开 macOS 安装程序'
  after=$(receipt_time || true)
  [ -n "$after" ] && [ "$after" != "$before" ] || fail '安装已取消或没有检测到新的安装记录，保留原有启动命令'
else
  [ "$(dpkg-deb -f "$pkg" Package)" = aixcoding-cli ] &&
  [ "$(dpkg-deb -f "$pkg" Version)" = "$version" ] &&
  [ "$(dpkg-deb -f "$pkg" Architecture)" = "$deb" ] || fail 'DEB 包名、版本或架构不符'
  args=(install)
  if [ "$force" = 1 ]; then args+=(--reinstall); fi
  # A detached updater can still write to a terminal without a controlling tty.
  if [ "$EUID" -eq 0 ]; then
    apt "${args[@]}" "$pkg"
  elif [ -t 0 ]; then
    sudo apt "${args[@]}" "$pkg"
  elif ( : </dev/tty ) 2>/dev/null; then
    sudo apt "${args[@]}" "$pkg" </dev/tty
  else
    manual='请在普通终端中手动运行内网安装脚本。'
    [ -x /usr/bin/pkexec ] || fail "系统未安装 pkexec，无法请求图形授权。$manual"
    echo '正在请求系统授权，请在桌面的授权窗口中确认安装。'
    if /usr/bin/pkexec --disable-internal-agent /usr/bin/apt-get -y --no-remove \
        "${args[@]}" "$pkg" </dev/null; then
      echo '正在验证安装结果…'
    else
      status=$?
      case "$status" in
        126) fail '已取消授权，未执行安装' ;;
        127) fail "未取得管理员授权，请检查桌面授权服务和账户权限。$manual" ;;
        *) fail "系统安装失败（退出码 ${status}）。$manual" ;;
      esac
    fi
  fi
fi
package_ready || fail '未检测到目标版本的完整安装，保留原有启动命令'
finish_install '安装成功！'
