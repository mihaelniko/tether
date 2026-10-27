#!/bin/bash
# Starts Tether from wherever the project folder is.
cd "$(dirname "$(readlink -f "$0")")" && exec python3 -m tether "$@"
