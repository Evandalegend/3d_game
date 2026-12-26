#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec code --enable-proposed-api ms-python.python \
  --enable-proposed-api ms-python.debugpy \
  --enable-proposed-api ms-python.vscode-python-envs .
