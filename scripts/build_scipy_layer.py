"""Build the SciPy Lambda layer (Linux x86_64, Python 3.12). Run before `sam build`, on any OS.

Needs internet access to PyPI. Output: layers/scipy/python/ (ignored by git).
"""
import shutil
import subprocess
import sys
from pathlib import Path

target = Path(__file__).resolve().parents[1] / "layers/scipy/python"
shutil.rmtree(target, ignore_errors=True)
subprocess.check_call([
    sys.executable, "-m", "pip", "install", "--target", str(target),
    "--platform", "manylinux2014_x86_64", "--python-version", "3.12", "--implementation", "cp",
    "--only-binary=:all:", "--upgrade", "numpy", "scipy",
])
for junk in target.rglob("__pycache__"):
    shutil.rmtree(junk, ignore_errors=True)
size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file()) / 1e6
print(f"Layer ready: {size:.0f} MB unzipped (Lambda limit is 250 MB with the function)")
sys.exit(0 if size < 200 else "Layer is too large")
