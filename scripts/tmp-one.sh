#!/bin/bash
# one.sh TITLE COMMAND... : runs the command with poll.py beside it
t=$1; shift; mkdir -p figures
python3 scripts/tmp-poll.py figures/figures.txt "$t" & p=$!
"$@"; e=$?
kill $p; wait $p
echo "  exit $e" >> figures/figures.txt; cat figures/figures.txt; exit $e
