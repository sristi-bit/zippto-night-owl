"""One tiny LLM wrapper. Works with Anthropic, or any OpenAI-compatible API (Gemini, Groq, OpenRouter...).

Env vars:
  ZIPPTO_PROVIDER = anthropic | openai   (default anthropic)
  ANTHROPIC_API_KEY / OPENAI_API_KEY     (or the same names in Streamlit secrets)
  ZIPPTO_MODEL, OPENAI_BASE_URL          (optional)
Returns None when no key is set, so the app still works without AI (graceful fallback).
"""
import os


def _secret(name):
    v = os.getenv(name)
    if v:
        return v
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:
        return None


def available() -> bool:
    prov = (_secret("ZIPPTO_PROVIDER") or "anthropic").lower()
    return bool(_secret("ANTHROPIC_API_KEY" if prov == "anthropic" else "OPENAI_API_KEY"))


def chat(system: str, user: str, max_tokens: int = 900, temperature: float = 0.0):
    prov = (_secret("ZIPPTO_PROVIDER") or "anthropic").lower()
    model = _secret("ZIPPTO_MODEL")
    if prov == "anthropic":
        key = _secret("ANTHROPIC_API_KEY")
        if not key:
            return None
        import anthropic
        c = anthropic.Anthropic(api_key=key)
        r = c.messages.create(model=model or "claude-sonnet-5-5", max_tokens=max_tokens, temperature=temperature,
                              system=system, messages=[{"role": "user", "content": user}])
        return r.content[0].text
    key = _secret("OPENAI_API_KEY")
    if not key:
        return None
    import requests
    base = _secret("OPENAI_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai"
    r = requests.post(f"{base}/chat/completions", timeout=60,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model or "gemini-2.0-flash", "temperature": temperature, "max_tokens": max_tokens,
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]
