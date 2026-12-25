#!/bin/sh
set -eu
cd -- "$(dirname -- "$0")"
case "$(uname -m)" in
  x86_64|amd64) arch=x64 ;;
  aarch64|arm64) arch=arm64 ;;
  *) echo "Use a 64-bit x86 or ARM Linux computer." >&2; exit 1 ;;
esac
exec "./flopaNX-Owner-$arch" "$@"
