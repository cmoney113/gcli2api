"""
iFlow API Client - Handles communication with iFlow API
处理与 iFlow API 的通信 (OpenAI compatible)
"""

import os
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from fastapi import Response

from log import log
from src.httpx_client import stream_post_async, post_async

# ==================== 配置和凭证管理 ====================

def load_iflow_credentials() -> tuple[Optional[str], str]:
    """
    Load API credentials from ~/.iflow/settings.json

    Returns:
        tuple: (api_key, base_url)
    """
    try:
        settings_path = Path.home() / ".iflow" / "settings.json"

        if not settings_path.exists():
            log.warning(f"iFlow settings not found at {settings_path}")
            return None, "https://apis.iflow.cn/v1"

        with open(settings_path) as f:
            settings = json.load(f)

        api_key = settings.get("apiKey")
        base_url = settings.get("baseUrl", "https://apis.iflow.cn/v1")

        if not api_key:
            log.warning("No apiKey found in iFlow settings")
            return None, base_url

        return api_key, base_url
    except Exception as e:
        log.error(f"Error loading iFlow credentials: {e}")
        return None, "https://apis.iflow.cn/v1"

# ==================== 格式转换 ====================

def convert_gemini_to_openai_request(gemini_request: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 Gemini 格式请求转换为 OpenAI 格式请求 (用于调用 iFlow API)

    Args:
        gemini_request: Gemini 格式的请求体 (已包含 model)

    Returns:
        OpenAI 格式的请求体
    """
    openai_request = {}

    # 1. 模型名称
    openai_request["model"] = gemini_request.get("model")

    # 2. 消息转换 (Contents -> Messages)
    messages = []

    # 处理 systemInstruction
    if "systemInstruction" in gemini_request:
        system_instruction = gemini_request["systemInstruction"]
        if isinstance(system_instruction, dict) and "parts" in system_instruction:
            content = ""
            for part in system_instruction["parts"]:
                if "text" in part:
                    content += part["text"]
            if content:
                messages.append({"role": "system", "content": content})

    # 处理 contents
    if "contents" in gemini_request:
        for content in gemini_request["contents"]:
            role = content.get("role")
            # 映射角色: model -> assistant
            if role == "model":
                role = "assistant"

            parts = content.get("parts", [])
            message_content = ""

            for part in parts:
                if "text" in part:
                    message_content += part["text"]
                # TODO: Handle images if supported by iFlow models (some like kimi might support file upload but usually simpler via URL)

            if message_content:
                messages.append({"role": role, "content": message_content})

    openai_request["messages"] = messages

    # 3. 生成配置转换 (GenerationConfig)
    if "generationConfig" in gemini_request:
        config = gemini_request["generationConfig"]

        if "temperature" in config:
            openai_request["temperature"] = config["temperature"]
        if "topP" in config:
            openai_request["top_p"] = config["topP"]
        if "maxOutputTokens" in config:
            openai_request["max_tokens"] = config["maxOutputTokens"]
        if "stopSequences" in config:
            openai_request["stop"] = config["stopSequences"]
        # frequencyPenalty, presencePenalty not standard in Gemini but might be passed
        if "frequencyPenalty" in config:
            openai_request["frequency_penalty"] = config["frequencyPenalty"]
        if "presencePenalty" in config:
            openai_request["presence_penalty"] = config["presencePenalty"]

    return openai_request

def convert_openai_chunk_to_gemini(openai_chunk: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 OpenAI 流式 chunk 转换为 Gemini 流式 chunk
    """
    choices = openai_chunk.get("choices", [])
    if not choices:
        return {}

    choice = choices[0]
    delta = choice.get("delta", {})
    finish_reason = choice.get("finish_reason")

    # Map finish reason
    gemini_finish_reason = None
    if finish_reason == "stop":
        gemini_finish_reason = "STOP"
    elif finish_reason == "length":
        gemini_finish_reason = "MAX_TOKENS"
    elif finish_reason == "content_filter":
        gemini_finish_reason = "SAFETY"

    # Content
    content = delta.get("content", "")
    role = delta.get("role")
    if role == "assistant":
        role = "model"

    # Construct Gemini chunk
    candidates = [{
        "index": choice.get("index", 0),
        "content": {
            "role": "model",
            "parts": [{"text": content}] if content else []
        },
        "finishReason": gemini_finish_reason
    }]

    return {
        "candidates": candidates
    }

def convert_openai_response_to_gemini(openai_response: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 OpenAI 非流式响应转换为 Gemini 响应
    """
    choices = openai_response.get("choices", [])
    candidates = []

    for choice in choices:
        message = choice.get("message", {})
        content = message.get("content", "")
        role = message.get("role")
        if role == "assistant":
            role = "model"

        finish_reason = choice.get("finish_reason")
        gemini_finish_reason = "STOP" # Default
        if finish_reason == "length":
            gemini_finish_reason = "MAX_TOKENS"
        elif finish_reason == "content_filter":
            gemini_finish_reason = "SAFETY"

        candidates.append({
            "index": choice.get("index", 0),
            "content": {
                "role": "model",
                "parts": [{"text": content}]
            },
            "finishReason": gemini_finish_reason
        })

    gemini_response = {
        "candidates": candidates
    }

    if "usage" in openai_response:
        usage = openai_response["usage"]
        gemini_response["usageMetadata"] = {
            "promptTokenCount": usage.get("prompt_tokens", 0),
            "candidatesTokenCount": usage.get("completion_tokens", 0),
            "totalTokenCount": usage.get("total_tokens", 0)
        }

    return gemini_response

# ==================== API 请求 ====================

async def stream_request(
    body: Dict[str, Any],
    native: bool = False,
) -> Any:
    """
    流式请求 iFlow API

    Args:
        body: 请求体 (Gemini 格式)
        native: 是否返回原生响应对象 (这里实际上都是返回 SSE 数据流)

    Yields:
        SSE 数据流
    """
    api_key, base_url = load_iflow_credentials()

    if not api_key:
        yield Response(
            content=json.dumps({"error": "iFlow credentials not found. Run 'iflow' to login first."}),
            status_code=500,
            media_type="application/json"
        )
        return

    # 转换请求格式
    openai_request = convert_gemini_to_openai_request(body)
    openai_request["stream"] = True

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    target_url = f"{base_url}/chat/completions"

    try:
        # 使用 httpx_client 的 stream_post_async
        # 修正: stream_post_async 参数为 body=...
        async for chunk in stream_post_async(url=target_url, body=openai_request, headers=headers):
            if isinstance(chunk, bytes):
                chunk_str = chunk.decode("utf-8")
            else:
                chunk_str = str(chunk)

            # Parse OpenAI SSE
            for line in chunk_str.split("\n"):
                line = line.strip()
                if not line:
                    continue

                if line == "data: [DONE]":
                    yield "data: [DONE]\n\n"
                    continue

                if line.startswith("data: "):
                    try:
                        data = json.loads(line[6:])
                        # Convert OpenAI chunk to Gemini chunk
                        gemini_chunk = convert_openai_chunk_to_gemini(data)
                        yield f"data: {json.dumps(gemini_chunk)}\n\n"
                    except Exception:
                        pass

    except Exception as e:
        log.error(f"iFlow stream request failed: {e}")
        yield Response(
            content=json.dumps({"error": str(e)}),
            status_code=500,
            media_type="application/json"
        )

async def non_stream_request(
    body: Dict[str, Any],
) -> Response:
    """
    非流式请求 iFlow API
    """
    api_key, base_url = load_iflow_credentials()

    if not api_key:
        return Response(
            content=json.dumps({"error": "iFlow credentials not found. Run 'iflow' to login first."}),
            status_code=500,
            media_type="application/json"
        )

    openai_request = convert_gemini_to_openai_request(body)
    openai_request["stream"] = False

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    target_url = f"{base_url}/chat/completions"

    try:
        response = await post_async(url=target_url, json=openai_request, headers=headers)

        if response.status_code == 200:
            openai_response = response.json()
            # Convert OpenAI response to Gemini response
            gemini_response = convert_openai_response_to_gemini(openai_response)
            return Response(
                content=json.dumps(gemini_response),
                status_code=200,
                media_type="application/json"
            )
        else:
            return response

    except Exception as e:
        log.error(f"iFlow request failed: {e}")
        return Response(
            content=json.dumps({"error": str(e)}),
            status_code=500,
            media_type="application/json"
        )
