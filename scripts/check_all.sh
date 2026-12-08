#!/bin/sh
# Verterra full check: pytest + web JS check + simulator smoke.
set -e
cd "$(dirname "$0")/.."
cd backend && python -m pytest -q && cd ..
node --check web/app.js && echo "web JS OK"
cd backend && python simulator.py --recipe butterhead-lettuce > /dev/null && echo "simulator OK"
echo "ALL CHECKS PASSED"
