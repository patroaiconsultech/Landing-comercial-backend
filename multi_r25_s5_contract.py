"""Bounded S5 premium contract; no network, no ledger writes."""
import json
import logging
from decimal import Decimal, ROUND_CEILING
import multi_r23_maritaca_contract as nano

MODEL = "S5"
POLICY = "R25-S5-100-10"
MAX_OUTPUT = 8192
INPUT_ENVELOPE = nano.INPUT_ENVELOPE
# Twice Standard price (micro-BRL/token); reasoning counts as output.
INPUT_PADDED = Decimal("1.00")
OUTPUT_PADDED = Decimal("5.00")
RESERVATION_MICRO_BRL = 64960
_LOG = logging.getLogger("uvicorn.error.multi.contract")

class IncompleteResponse(nano.ContractError):
    """Validated provider length termination, not a complete answer."""

def instructions(text, model):
    if model == MODEL:
        return text.replace("até 150 palavras", "até 700 palavras quando necessário; responda a todos os pontos, mostre os cálculos e declare as premissas")
    return text

def incomplete_notice(language):
    return {
        "pt": "A geração atingiu o limite de resposta antes de terminar. Não apresento a análise incompleta como conclusão. Você pode dividir a pergunta em partes e enviar uma nova solicitação.",
        "en": "The response reached its generation limit before completion. I will not present an incomplete analysis as a conclusion. You may split the question into parts and send a new request.",
        "es": "La respuesta alcanzó el límite de generación antes de completarse. No presento un análisis incompleto como conclusión. Puedes dividir la pregunta y enviar una nueva solicitud."
    }[language]

def prepare(rules, message, history):
    body = nano.prepare(rules,message,history)
    body.update(model=MODEL,max_tokens=MAX_OUTPUT,reasoning_effort="medium")
    if len(json.dumps(body,ensure_ascii=False).encode("utf-8"))+8192 > INPUT_ENVELOPE:
        raise nano.ContractError("input envelope exceeded")
    return body

def estimate_micro_brl(input_tokens, output_tokens):
    if type(input_tokens) is not int or type(output_tokens) is not int:
        raise nano.ContractError("invalid token counts")
    if not 0<=input_tokens<=INPUT_ENVELOPE or not 0<=output_tokens<=MAX_OUTPUT:
        raise nano.ContractError("token envelope exceeded")
    return int((Decimal(input_tokens)*INPUT_PADDED+Decimal(output_tokens)*OUTPUT_PADDED).to_integral_value(rounding=ROUND_CEILING))

def decode(data, model):
    try:
        if model not in (MODEL,nano.MODEL) or not isinstance(data,dict) or data["model"].lower()!=model.lower():
            raise nano.ContractError("unexpected model")
        choices=data["choices"]
        if not isinstance(choices,list) or len(choices)!=1:
            raise nano.ContractError("invalid response")
        choice=choices[0]
        reason=choice["finish_reason"]
        if reason not in ("stop","length"):
            raise nano.ContractError("unexpected completion reason")
        # The established Nano complete-response path retains its original contract.
        if model==nano.MODEL and reason=="stop":
            reply=nano.decode(data)
            _LOG.info("MULTI model=%s finish_reason=stop prompt_tokens=%d completion_tokens=%d",model,data["usage"]["prompt_tokens"],data["usage"]["completion_tokens"])
            return reply
        msg=choice["message"]
        if msg["role"]!="assistant" or msg.get("tool_calls") or msg.get("function_call"):
            raise nano.ContractError("unexpected response type")
        usage=data["usage"]
        i,o=usage["prompt_tokens"],usage["completion_tokens"]
        (estimate_micro_brl if model==MODEL else nano.estimate_micro_brl)(i,o)
        details=usage.get("completion_tokens_details")
        if details is not None:
            if not isinstance(details,dict):
                raise nano.ContractError("invalid usage details")
            reasoning=details.get("reasoning_tokens",0)
            if type(reasoning) is not int or not 0<=reasoning<=o:
                raise nano.ContractError("invalid reasoning usage")
        if usage.get("tool_execution_details"):
            raise nano.ContractError("unexpected tool usage")
        reply=msg["content"]
        if reason=="length":
            if reply is not None and not isinstance(reply,str):
                raise nano.ContractError("invalid incomplete response")
            _LOG.warning("MULTI model=%s finish_reason=length prompt_tokens=%d completion_tokens=%d",model,i,o)
            raise IncompleteResponse("generation limit reached")
        if not isinstance(reply,str) or not reply.strip():
            raise nano.ContractError("empty response")
        _LOG.info("MULTI model=%s finish_reason=stop prompt_tokens=%d completion_tokens=%d",model,i,o)
        return reply.strip()
    except (KeyError,TypeError,AttributeError,IndexError):
        raise nano.ContractError("invalid response") from None
