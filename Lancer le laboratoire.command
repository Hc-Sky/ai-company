#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$base/ops/demarrer-laboratoire.command"
