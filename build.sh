#!/bin/sh
# Parses the catechism sources and validates every reference against the Bible
# file the app ships. Fails on the first problem rather than emitting partial
# content -- see pipeline/refs.py for why silence is the worse failure here.
set -e

cd "$(dirname "$0")"

python3 pipeline/parse_wsc.py
python3 pipeline/parse_wlc.py
echo
python3 pipeline/validate.py "$@"
