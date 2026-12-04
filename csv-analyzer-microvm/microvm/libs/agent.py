import os

import boto3
import pandas as pd

from .prompts import SYSTEM_PROMPT, TOOL_SPEC
from .sandbox import run_code

MAX_TOOL_CALLS = 6
MAX_HISTORY_TURNS = 20
MAX_TOKENS = 2048

_bedrock = None


def _client():
    global _bedrock
    if _bedrock is None:
        _bedrock = boto3.client(
            "bedrock-runtime", region_name=os.getenv("AWS_REGION", "eu-central-1")
        )
    return _bedrock


def build_overview(df: pd.DataFrame) -> str:
    sample = df.head(5).astype(str).apply(lambda s: s.str.slice(0, 80))
    return (
        f"shape: {df.shape[0]} rows x {df.shape[1]} columns\n"
        f"dtypes:\n{df.dtypes.astype(str).to_string()}\n"
        f"null counts:\n{df.isna().sum().to_string()}\n"
        f"first rows:\n{sample.to_string()}"
    )[:12_000]


def _trim(history: list[dict]) -> list[dict]:
    starts = [
        i
        for i, m in enumerate(history)
        if m["role"] == "user" and any("text" in c for c in m["content"])
    ]
    if len(starts) > MAX_HISTORY_TURNS:
        return history[starts[-MAX_HISTORY_TURNS] :]
    return history


def chat(question: str, overview: str, history: list[dict]) -> tuple[str, list[dict]]:
    history.append({"role": "user", "content": [{"text": question}]})
    runs: list[dict] = []
    calls = 0

    while True:
        response = _client().converse(
            modelId=os.environ["MODEL_ID"],
            system=[{"text": SYSTEM_PROMPT.format(overview=overview)}],
            messages=_trim(history),
            toolConfig={"tools": [TOOL_SPEC]},
            inferenceConfig={"maxTokens": MAX_TOKENS, "temperature": 0},
        )
        message = response["output"]["message"]
        history.append(message)

        if response["stopReason"] != "tool_use":
            text = "".join(c.get("text", "") for c in message["content"])
            return text, runs

        results = []
        for block in message["content"]:
            if "toolUse" not in block:
                continue
            tool = block["toolUse"]
            if calls >= MAX_TOOL_CALLS:
                ok, output = False, "Tool call limit reached. Answer with what you have."
            else:
                calls += 1
                ok, output = run_code(tool["input"].get("code", ""))
                runs.append({"code": tool["input"].get("code", ""), "output": output, "ok": ok})
            results.append(
                {
                    "toolResult": {
                        "toolUseId": tool["toolUseId"],
                        "content": [{"text": output}],
                        "status": "success" if ok else "error",
                    }
                }
            )
        history.append({"role": "user", "content": results})
