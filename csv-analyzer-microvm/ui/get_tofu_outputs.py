import json
import subprocess
from functools import lru_cache


@lru_cache(maxsize=1)
def get_tofu_outputs() -> dict:
    result = subprocess.run(
        ["tofu", "output", "-json"],
        cwd="terraform",
        capture_output=True,
        text=True,
        check=True,
    )
    return {k: v["value"] for k, v in json.loads(result.stdout).items()}
