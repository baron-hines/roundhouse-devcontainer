#!/usr/bin/env bash
# Go, for the go target.
set -euo pipefail
: "${GO_VERSION:?}"
curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz" | tar -xz -C /opt
/opt/go/bin/go version
