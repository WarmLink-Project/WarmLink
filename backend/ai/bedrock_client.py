"""Call Bedrock Converse and decode its JSON response."""

import json
import os
import re


def _client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "bedrock-runtime",
        region_name=os.environ["BEDROCK_REGION"],
        config=Config(connect_timeout=3, read_timeout=20, retries={"total_max_attempts": 1}),
    )


def _reject_constant(value: str):
    raise ValueError(f"{value} is not valid JSON")


def converse_json(system: str, user_text: str, images: list[dict]) -> dict:
    response = _client().converse(
        modelId=os.environ["BEDROCK_MODEL_ID"],
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": user_text}, *images]}],
    )
    if response.get("stopReason", "end_turn") not in {"end_turn", "stop_sequence"}:
        raise ValueError("Bedrock did not finish the response")
    text = "".join(
        block["text"] for block in response["output"]["message"]["content"] if "text" in block
    ).strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    result = json.loads(fenced[1] if fenced else text, parse_constant=_reject_constant)
    if not isinstance(result, dict):
        raise ValueError("Bedrock must return a JSON object")
    return result
