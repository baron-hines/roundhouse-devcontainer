#!/usr/bin/env bash
# Python through uv, for the python target. `python3` is the newest release in
# the PYTHON_VERSION line, as setup-python gives Roundhouse's CI.
set -euo pipefail
: "${PYTHON_VERSION:?}"
mkdir -p /opt/python/bin
curl -fsSL https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz \
  | tar -xz -C /opt/python/bin --strip-components=1
UV_PYTHON_INSTALL_DIR=/opt/python/versions /opt/python/bin/uv python install "$PYTHON_VERSION"
py=$(UV_PYTHON_INSTALL_DIR=/opt/python/versions /opt/python/bin/uv python find --managed-python "$PYTHON_VERSION")
for name in python3 python "python$PYTHON_VERSION"; do ln -sf "$py" "/opt/python/bin/$name"; done
chmod -R a+rX /opt/python
/opt/python/bin/python3 --version; /opt/python/bin/uv --version
