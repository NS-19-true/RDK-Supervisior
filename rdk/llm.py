"""One interface to the AI models.

Every provider below speaks the OpenAI chat-completions format, so they sit
behind the same small client. Providers are tried in order; ones without an
API key are skipped. If none answers, callers get None and fall back to
hand-written templates, so the product keeps working offline.

Configure with environment variables (only set the ones you have):
  ZHIPUAI_API_KEY      Zhipu GLM (open.bigmodel.cn)      model: RDK_GLM_MODEL
  SILICONFLOW_API_KEY  SiliconFlow (api.siliconflow.cn)  model: RDK_SILICONFLOW_MODEL
  MODELSCOPE_API_KEY   ModelScope inference API          model: RDK_MODELSCOPE_MODEL
  RDK_OLLAMA_MODEL     local Ollama model name (e.g. qwen3:4b) — offline fallback
  RDK_LLM_PROVIDERS    order, default "glm,siliconflow,modelscope,ollama"
  RDK_LLM_DISABLE=1    never call a model (templates only)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import config


@dataclass
class Provider:
    name: str
    base_url: str
    model: str
    key: str | None
    extra: dict


def providers() -> list[Provider]:
    env = os.environ.get
    table = {
        "glm": Provider("glm", "https://open.bigmodel.cn/api/paas/v4",
                        env("RDK_GLM_MODEL", "glm-4.7-flash"), env("ZHIPUAI_API_KEY"),
                        {"thinking": {"type": "disabled"}}),
        "siliconflow": Provider("siliconflow", "https://api.siliconflow.cn/v1",
                                env("RDK_SILICONFLOW_MODEL", "Qwen/Qwen3-8B"),
                                env("SILICONFLOW_API_KEY"), {"enable_thinking": False}),
        "modelscope": Provider("modelscope", "https://api-inference.modelscope.cn/v1",
                               env("RDK_MODELSCOPE_MODEL", "Qwen/Qwen3-8B"),
                               env("MODELSCOPE_API_KEY"), {"enable_thinking": False}),
        "ollama": Provider("ollama", env("RDK_OLLAMA_URL", "http://localhost:11434/v1"),
                           env("RDK_OLLAMA_MODEL", ""), "ollama", {}),
    }
    order = env("RDK_LLM_PROVIDERS", "glm,siliconflow,modelscope,ollama").split(",")
    out = []
    for name in order:
        p = table.get(name.strip())
        if p and p.key and p.model:
            out.append(p)
    return out


# GLM's free tier allows one request at a time, so all calls are queued.
_lock = threading.Lock()
_cache_lock = threading.Lock()


def _cache_load() -> dict:
    try:
        return json.loads(config.LLM_CACHE.read_text())
    except (OSError, ValueError):
        return {}


def _cache_get(key: str) -> dict | None:
    with _cache_lock:
        return _cache_load().get(key)


def _cache_put(key: str, value: dict) -> None:
    with _cache_lock:
        config.ensure_dirs()
        data = _cache_load()
        data[key] = value
        config.LLM_CACHE.write_text(json.dumps(data, ensure_ascii=False, indent=1))


def _call(p: Provider, system: str, user: str, timeout: float) -> str:
    body = {"model": p.model, "temperature": 0.4,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}], **p.extra}
    req = urllib.request.Request(
        p.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {p.key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    text = data["choices"][0]["message"]["content"] or ""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


@dataclass
class Answer:
    text: str
    provider: str


def complete(system: str, user: str, *, timeout: float = 25.0, use_cache: bool = True) -> Answer | None:
    """Ask the first provider that answers. None if no model is available."""
    if os.environ.get("RDK_LLM_DISABLE") == "1":
        return None
    key = hashlib.sha1((system + "\x00" + user).encode()).hexdigest()
    if use_cache and (hit := _cache_get(key)):
        return Answer(hit["text"], hit["provider"] + " (cached)")
    for p in providers():
        try:
            with _lock:
                text = _call(p, system, user, timeout)
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError):
            continue
        if text:
            _cache_put(key, {"text": text, "provider": p.name})
            return Answer(text, p.name)
    return None


def complete_json(system: str, user: str, **kw) -> tuple[dict | list | None, str | None]:
    """Like complete(), but parses a JSON object/array out of the reply."""
    ans = complete(system + "\nReply with JSON only, no prose, no code fences.", user, **kw)
    if not ans:
        return None, None
    m = re.search(r"(\{.*\}|\[.*\])", ans.text, flags=re.S)
    if not m:
        return None, None
    try:
        return json.loads(m.group(1)), ans.provider
    except ValueError:
        return None, None


def status() -> dict:
    ps = providers()
    return {"configured": [p.name for p in ps],
            "disabled": os.environ.get("RDK_LLM_DISABLE") == "1",
            "mode": "AI" if ps and os.environ.get("RDK_LLM_DISABLE") != "1" else "templates only"}
