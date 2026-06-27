#!/usr/bin/env python3
"""
LLM API クライアント（共通モジュール）
Anthropic Claude / DeepSeek / OpenAI互換API の3プロバイダをサポート

使い方:
  from llm_client import call_llm, HAS_LLM
  text, error = call_llm(system_prompt, user_message, model="deepseek-chat")

環境変数:
  LLM_PROVIDER     "deepseek"（推奨） | "anthropic"（デフォルト） | "openai"

  【deepseek モード】（推奨）
    DEEPSEEK_API_KEY        DeepSeek APIキー
    DEEPSEEK_BASE_URL       APIエンドポイント（デフォルト: https://api.deepseek.com）

  【openai モード】
    OPENAI_API_KEY          OpenAI APIキー
    OPENAI_BASE_URL         APIエンドポイント

  【anthropic モード】
    ANTHROPIC_API_KEY       Anthropic Claude APIキー
"""

import json
import os
import sys
from typing import Optional, Any

# === Provider detection ===
PROVIDER = os.environ.get('LLM_PROVIDER', 'anthropic').lower()
USE_OPENAI_SDK = PROVIDER in ('deepseek', 'openai')

# === Anthropic SDK ===
HAS_ANTHROPIC = False
if PROVIDER == 'anthropic':
    try:
        from anthropic import Anthropic
        HAS_ANTHROPIC = True
    except ImportError:
        HAS_ANTHROPIC = False

# === OpenAI SDK（DeepSeekも内部でOpenAI互換SDKを使用） ===
HAS_OPENAI = False
if USE_OPENAI_SDK:
    try:
        from openai import OpenAI
        HAS_OPENAI = True
    except ImportError:
        HAS_OPENAI = False

HAS_LLM = HAS_ANTHROPIC or HAS_OPENAI


def call_llm(
    system_prompt: str,
    user_message: str,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    max_tokens: int = 32768,
    temperature: float = 0.1,
) -> tuple[Optional[str], Optional[str]]:
    """
    LLM APIを呼び出し、レスポンステキストを返す。
    戻り値: (content_text, error_message)
    成功時: (content, None)
    失敗時: (None, error_message)
    """
    if model is None:
        model = get_default_model()

    if PROVIDER == 'deepseek':
        return _call_deepseek(system_prompt, user_message, model, api_key, max_tokens, temperature)
    elif PROVIDER == 'openai':
        return _call_openai(system_prompt, user_message, model, api_key, max_tokens, temperature)
    else:
        return _call_anthropic(system_prompt, user_message, model, api_key, max_tokens, temperature)


def _call_anthropic(
    system_prompt: str,
    user_message: str,
    model: str = "claude-sonnet-4-6",
    api_key: Optional[str] = None,
    max_tokens: int = 32768,
    temperature: float = 0.1,
) -> tuple[Optional[str], Optional[str]]:
    """Anthropic Claude API 呼び出し"""
    if not HAS_ANTHROPIC:
        return None, ("[ERROR] anthropic パッケージがインストールされていません。\n"
                       "pip install anthropic")

    key = api_key or os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        return None, "[ERROR] ANTHROPIC_API_KEY が設定されていません"

    try:
        client = Anthropic(api_key=key)
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            stream=True
        )

        content = ""
        for chunk in response:
            if hasattr(chunk, 'delta') and hasattr(chunk.delta, 'text') and chunk.delta.text:
                content += chunk.delta.text

        if not content:
            return None, "[ERROR] レスポンスにテキストが見つかりません"
        return content, None

    except Exception as e:
        return None, f"[ERROR] Anthropic API呼び出し失敗: {e}"


def _call_openai(
    system_prompt: str,
    user_message: str,
    model: str = "gpt-4o",
    api_key: Optional[str] = None,
    max_tokens: int = 32768,
    temperature: float = 0.1,
) -> tuple[Optional[str], Optional[str]]:
    """OpenAI API 呼び出し"""
    if not HAS_OPENAI:
        return None, ("[ERROR] openai パッケージがインストールされていません。\n"
                       "pip install openai")

    key = api_key or os.environ.get('OPENAI_API_KEY')
    if not key:
        return None, "[ERROR] OPENAI_API_KEY が設定されていません"

    base_url = os.environ.get('OPENAI_BASE_URL', 'https://api.openai.com')

    try:
        client = OpenAI(api_key=key, base_url=base_url)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True
        )

        content = ""
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                content += chunk.choices[0].delta.content

        if not content:
            return None, "[ERROR] レスポンスにテキストが見つかりません"
        return content, None

    except Exception as e:
        return None, f"[ERROR] OpenAI API呼び出し失敗: {e}"


def _call_deepseek(
    system_prompt: str,
    user_message: str,
    model: str = "deepseek-chat",
    api_key: Optional[str] = None,
    max_tokens: int = 32768,
    temperature: float = 0.1,
) -> tuple[Optional[str], Optional[str]]:
    """DeepSeek API 呼び出し（OpenAI互換SDKを使用）"""
    if not HAS_OPENAI:
        return None, ("[ERROR] openai パッケージがインストールされていません。\n"
                       "pip install openai")

    key = api_key or os.environ.get('DEEPSEEK_API_KEY') or os.environ.get('OPENAI_API_KEY')
    if not key:
        return None, "[ERROR] DEEPSEEK_API_KEY が設定されていません"

    base_url = os.environ.get('DEEPSEEK_BASE_URL', 'https://api.deepseek.com')

    try:
        client = OpenAI(api_key=key, base_url=base_url)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True
        )

        content = ""
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                content += chunk.choices[0].delta.content

        if not content:
            return None, "[ERROR] レスポンスにテキストが見つかりません"
        return content, None

    except Exception as e:
        return None, f"[ERROR] DeepSeek API呼び出し失敗: {e}"


def extract_json_from_response(content: str) -> Optional[dict]:
    """レスポンステキストからJSONブロックを抽出してパース"""
    # ```json ... ``` 形式
    if '```json' in content:
        json_str = content.split('```json')[1].split('```')[0].strip()
    elif '```' in content:
        json_str = content.split('```')[1].split('```')[0].strip()
    else:
        json_str = content.strip()

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return None


def get_provider_name() -> str:
    """現在のプロバイダー名を返す"""
    return PROVIDER


def get_default_model() -> str:
    """プロバイダーに応じたデフォルトモデルを返す"""
    if PROVIDER == 'deepseek':
        return 'deepseek-chat'
    elif PROVIDER == 'openai':
        return 'gpt-4o'
    return 'claude-sonnet-4-6'
