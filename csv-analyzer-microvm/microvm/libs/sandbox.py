import subprocess
import sys

DF_PATH = "/tmp/df.pkl"
TIMEOUT_SECONDS = 20
MAX_OUTPUT_CHARS = 10_000

RUNNER = r"""
import ast, sys
import numpy as np
import pandas as pd
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 50)
df = pd.read_pickle(sys.argv[1])
code = sys.stdin.read()
tree = ast.parse(code)
scope = {"df": df, "pd": pd, "np": np}
last = None
if tree.body and isinstance(tree.body[-1], ast.Expr):
    last = ast.Expression(tree.body.pop().value)
exec(compile(tree, "<code>", "exec"), scope)
if last is not None:
    value = eval(compile(last, "<expr>", "eval"), scope)
    if value is not None:
        print(value)
"""


def run_code(code: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [sys.executable, "-c", RUNNER, DF_PATH],
            input=code,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            env={"PATH": "/usr/bin:/bin", "HOME": "/tmp"},
            cwd="/tmp",
        )
    except subprocess.TimeoutExpired:
        return False, f"Timed out after {TIMEOUT_SECONDS}s."

    if proc.returncode != 0:
        return False, proc.stderr[-MAX_OUTPUT_CHARS:]
    out = proc.stdout
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[:MAX_OUTPUT_CHARS] + "\n...[truncated]"
    return True, out or "(no output)"
