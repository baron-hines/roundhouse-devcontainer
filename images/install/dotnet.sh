#!/usr/bin/env bash
# The .NET SDK, for the csharp target.
set -euo pipefail
: "${DOTNET_VERSION:?}"
apt-get update -qq && apt-get install -y -qq --no-install-recommends libicu-dev >/dev/null
curl -fsSL https://dot.net/v1/dotnet-install.sh -o /tmp/dotnet-install.sh
bash /tmp/dotnet-install.sh --version "$DOTNET_VERSION" --install-dir /opt/dotnet --no-path
rm /tmp/dotnet-install.sh
DOTNET_CLI_TELEMETRY_OPTOUT=1 /opt/dotnet/dotnet --version
