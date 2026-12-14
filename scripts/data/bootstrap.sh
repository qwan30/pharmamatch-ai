#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/../.."
if [ "$#" -eq 0 ]; then set -- dp-bootstrap; fi
exec make "$@"
