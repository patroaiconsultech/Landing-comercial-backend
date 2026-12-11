"""R23 offline Maritaca contract; deliberately no network, credentials or ledger writes."""
from decimal import Decimal, ROUND_CEILING
import json

ENDPOINT = "https://chat.maritaca.ai/api/chat/completions"
MODEL = "S5-nano"
MAX_OUTPUT = 350
INPUT_ENVELOPE = 24000
# Micro-BRL per token, 2x published Standard rates (2026-12-11).
INPUT_PADDED = Decimal("0.20")
OUTPUT_PADDED = Decimal("1.20")
RESERVATION_MICRO_BRL = 5220

class ContractError(ValueError):
    pass

def prepare(instructions, message, history):
    if not isinstance(instructions, str) or not instructions.strip():
        raise ContractError("institutional instructions required")
    if not isinstance(message, str) or not message.strip() or len(message)>1200:
        raise ContractError("invalid message")
    if not isinstance(history, list) or len(history)>6:
        raise ContractError("invalid history")
    messages = [{"role":"system","content":instructions}]
    for item in history:
        if not isinstance(item, dict) or set(item)!={"role","content"} or item["role"] not in ("user","assistant"):
            raise ContractError("invalid history role")
        if not isinstance(item["content"],str) or not item["content"].strip() or len(item["content"])>1200:
            raise ContractError("invalid history content")
        messages.append(dict(item))
    messages.append({"role":"user","content":message.strip()})
    body = dict(model=MODEL, messages=messages, max_tokens=MAX_OUTPUT,
                reasoning_effort="none", n=1, stream=False,
                web_search=False, tool_choice="none")
    size = len(json.dumps(body,ensure_ascii=False).encode("utf-8")) + 8192
    if size>INPUT_ENVELOPE:
        raise ContractError("input envelope exceeded")
    return body

def estimate_micro_brl(input_tokens, output_tokens):
    if type(input_tokens) is not int or type(output_tokens) is not int:
        raise ContractError("invalid token counts")
    if not 0<=input_tokens<=INPUT_ENVELOPE or not 0<=output_tokens<=MAX_OUTPUT:
        raise ContractError("token envelope exceeded")
    return int((Decimal(input_tokens)*INPUT_PADDED + Decimal(output_tokens)*OUTPUT_PADDED).to_integral_value(rounding=ROUND_CEILING))

def decode(data):
    try:
        if not isinstance(data,dict) or data["model"].lower()!=MODEL.lower():
            raise ContractError("unexpected model")
        choices=data["choices"]
        if not isinstance(choices,list) or len(choices)!=1:
            raise ContractError("invalid response")
        choice=choices[0]
        if choice["finish_reason"]!="stop":
            raise ContractError("incomplete response")
        msg=choice["message"]
        if msg["role"]!="assistant" or msg.get("tool_calls") or msg.get("function_call"):
            raise ContractError("unexpected response type")
        reply=msg["content"]
        if not isinstance(reply,str) or not reply.strip():
            raise ContractError("empty response")
        usage=data["usage"]
        estimate_micro_brl(usage["prompt_tokens"],usage["completion_tokens"])
        return reply.strip()[:2500]
    except (KeyError,TypeError,AttributeError,IndexError):
        raise ContractError("invalid response") from None
