#!/usr/bin/env bash
# Run all offline quality gates for SplitCheckLocal: Python syntax, module imports,
# pytest unit/API tests, JavaScript syntax, zero-Chinese Git hygiene, and README audit.
# Inputs: None (uses local .venv if present, otherwise python3).
# Outputs: Exits 0 only if every verification gate passes cleanly.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="python3"
fi

echo "=== 1. Python syntax (py_compile) ==="
"$PYTHON_BIN" -m py_compile \
  backend/*.py \
  eval/*.py \
  scripts/*.py \
  tests/*.py
echo "PASS: py_compile"

echo "=== 2. Package imports ==="
"$PYTHON_BIN" -c "import backend.config, backend.image_ops, backend.privacy, backend.schemas, backend.math_audit, backend.reconciler, backend.splitter, backend.settlement, backend.vision_client, backend.main, eval.run_eval, eval.run_benchmark"
echo "PASS: imports"

echo "=== 3. Offline unit & API tests (pytest) ==="
"$PYTHON_BIN" -m pytest -q

echo "=== 4. Frontend JavaScript syntax ==="
node --check frontend/i18n.js
node --check frontend/api.js
node --check frontend/export.js
node --check frontend/ledger.js
node --check frontend/app.js
echo "PASS: frontend JS syntax"

echo "=== 5. Zero-Chinese scan (outside i18n locale file) & directory README check ==="
"$PYTHON_BIN" -c "
import re
from pathlib import Path

root = Path('.')
cjk = re.compile(r'[\u4e00-\u9fff]')
skip_dirs = {'.git', '.venv', 'models', 'logs', 'data', '__pycache__', '.pytest_cache'}
# Only frontend/i18n.js is explicitly permitted to hold Simplified Chinese UI strings
allowed_cjk_files = {'frontend/i18n.js'}
hits = []

for p in sorted(root.rglob('*')):
    if any(part in skip_dirs for part in p.parts) or not p.is_file():
        continue
    if p.suffix.lower() in {'.png', '.jpg', '.jpeg', '.gguf', '.pyc'}:
        continue
    rel = p.as_posix()
    if rel in allowed_cjk_files:
        continue
    if cjk.search(p.read_text(encoding='utf-8', errors='ignore')):
        hits.append(rel)

assert not hits, f'Chinese characters found outside frontend/i18n.js: {hits}'
for d in ['.', 'backend', 'docs', 'eval', 'frontend', 'samples', 'scripts', 'tests']:
    assert (root / d / 'README.md').exists(), f'Missing README.md in {d}'
print('PASS: 0 stray Chinese characters & all 8 README.md files verified')
"

echo "=== 6. Line-length check (<= 100 chars across Python & JS) ==="
"$PYTHON_BIN" -c "
from pathlib import Path

root = Path('.')
violations = []
targets = (
    list(root.glob('backend/*.py'))
    + list(root.glob('eval/*.py'))
    + list(root.glob('scripts/*.py'))
    + list(root.glob('tests/*.py'))
    + list(root.glob('frontend/*.js'))
)
for p in sorted(targets):
    for lineno, line in enumerate(p.read_text(encoding='utf-8').splitlines(), start=1):
        if len(line) > 100:
            violations.append(f'{p}:{lineno} ({len(line)} chars)')

assert not violations, 'Line length > 100 chars:\n' + '\n'.join(violations)
print(f'PASS: {len(targets)} Python/JS source files all <= 100 chars per line')
"

echo "ALL OFFLINE VERIFICATION GATES PASSED."
