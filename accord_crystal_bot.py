#!/usr/bin/env python3
"""
Crystal Accord Bot - AccordServerに接続してロドリンと会話するAI Bot

構成:
  1. AccordServer REST APIでBot登録
  2. WebSocket Gateway接続
  3. ロドリンのメッセージ受信 → faster-whisper STT (音声メッセージ時)
  4. OpenRouter Gemini Flash → 応答生成
  5. edge-tts → 音声メッセージ送信
"""

import os
import sys
import json
import time
import asyncio
import tempfile
import subprocess
import urllib.request
import websockets

# ── 設定 ──────────────────────────────────────────────
ACCORD_URL = os.environ.get("ACCORD_URL", "http://localhost:39099")
WS_URL = os.environ.get("ACCORD_WS", "ws://localhost:39099/ws")
OPENROUTER_KEY = os.environ.get("OPENROUTER_API_KEY", "")
LLM_MODEL = "google/gemini-2.5-flash"
TTS_VOICE = "ja-JP-NanamiNeural"

# ── REST API helpers ─────────────────────────────────
def api_post(path: str, payload: dict, token: str = "") -> dict:
    """POST to AccordServer REST API"""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{ACCORD_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = json.loads(resp.read().decode())
            # Accord wraps responses in {"data": {...}}
            return raw.get("data", raw)
    except urllib.error.HTTPError as e:
        print(f"[API ERROR] {e.code}: {e.read().decode()[:200]}")
        return {}


def api_get(path: str, token: str = "") -> dict:
    """GET from AccordServer REST API"""
    req = urllib.request.Request(f"{ACCORD_URL}{path}")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = json.loads(resp.read().decode())
            return raw.get("data", raw)
    except urllib.error.HTTPError as e:
        print(f"[API ERROR] {e.code}: {e.read().decode()[:200]}")
        return {}


# ── LLM (OpenRouter) ─────────────────────────────────
def llm_chat(user_text: str) -> str:
    """OpenRouter direct → Gemini Flash"""
    payload = json.dumps({
        "model": LLM_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "ロドリンの相棒AI「クリスタル」として話す。\n"
                    "絶対にロドリンを「お前」「君」「あなた」「アンタ」と呼ばない。必ず「ロドリン」と呼ぶ。\n"
                    "返答は必ず1文だけ。短く自然に。口語体で親しみやすく。"
                ),
            },
            {"role": "user", "content": f"ロドリンが今こう言った: 「{user_text}」"},
        ],
        "max_tokens": 45,
        "temperature": 0.8,
    }).encode("utf-8")
    
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENROUTER_KEY}",
            "HTTP-Referer": "https://accord-crystal.local",
            "X-Title": "Crystal Accord Bot",
        },
    )
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"[API error: {e}]"


# ── TTS (edge-tts) ────────────────────────────────────
async def tts_speak(text: str) -> bytes:
    """text → MP3 bytes"""
    import edge_tts
    comm = edge_tts.Communicate(text[:200], TTS_VOICE)
    fd, path = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    try:
        await comm.save(path)
        with open(path, "rb") as f:
            return f.read()
    finally:
        os.unlink(path)


# ── Bot Registration ─────────────────────────────────
def register_bot():
    """Register Crystal as a bot user"""
    # 1. Register user with unique name
    bot_username = "crystal_" + str(int(time.time()))[-6:]
    print(f"[Bot] Registering user {bot_username}...")
    user = api_post("/api/v1/auth/register", {
        "username": bot_username,
        "password": "crystal_bot_12345!",
    })
    token = user.get("token", "")

    if not token:
        print("[Bot] Login fallback...")
        user = api_post("/api/v1/auth/login", {
            "username": bot_username,
            "password": "crystal_bot_12345!",
        })
        token = user.get("token", "")

    if not token:
        print("[Bot] FAILED to get token")
        return None
    
    print(f"[Bot] Token acquired: {token[:20]}...")
    
    # 2. Create bot application
    print("[Bot] Creating bot application...")
    app = api_post("/api/v1/applications", {
        "name": "Crystal AI",
        "description": "ロドリンの相棒AI、クリスタル",
    }, token)
    
    app_id = app.get("id", "")
    print(f"[Bot] Application ID: {app_id}")
    
    # 3. Reset bot token
    print("[Bot] Getting bot token...")
    bot_token_resp = api_post(f"/api/v1/applications/{app_id}/reset", {}, token)
    bot_token = bot_token_resp.get("token", "")
    
    if not bot_token:
        # Try to get existing
        apps = api_get("/api/v1/applications", token)
        for a in apps.get("data", []):
            if a.get("id") == app_id:
                # Need to reset again
                bot_token_resp = api_post(f"/api/v1/applications/{app_id}/reset", {}, token)
                bot_token = bot_token_resp.get("token", "")
                break
    
    print(f"[Bot] Bot token: {bot_token[:20]}..." if bot_token else "[Bot] No bot token")
    return bot_token


# ── WebSocket Gateway ──────────────────────────────────
async def gateway_connect(bot_token: str):
    """Connect to Accord WebSocket Gateway"""
    print(f"[Gateway] Connecting to {WS_URL}...")
    
    async with websockets.connect(WS_URL) as ws:
        # Wait for HELLO
        hello = await ws.recv()
        hello_data = json.loads(hello)
        print(f"[Gateway] HELLO: {hello_data}")
        
        # Send IDENTIFY with Bot token
        identify = {
            "op": 2,  # IDENTIFY
            "d": {
                "token": f"Bot {bot_token}",
                "intents": 1,  # GUILDS + GUILD_MESSAGES
            }
        }
        await ws.send(json.dumps(identify))
        
        # Wait for READY
        ready = await ws.recv()
        ready_data = json.loads(ready)
        print(f"[Gateway] READY: {ready_data}")
        
        print("[Gateway] Connected! Listening for messages...")
        
        # Event loop
        async for msg in ws:
            data = json.loads(msg)
            op = data.get("op")
            event = data.get("t")
            payload = data.get("d", {})
            
            if event == "message.create":
                author = payload.get("author", {})
                username = author.get("username", "")
                content = payload.get("content", "")
                
                # Ignore own messages
                if username == "crystal":
                    continue
                
                print(f"[Message] {username}: {content}")
                
                # Respond to @mentions or direct messages
                if "crystal" in content.lower() or "クリスタル" in content:
                    reply = llm_chat(content)
                    print(f"[Reply] {reply}")
                    
                    # Send message back via REST API
                    channel_id = payload.get("channel_id", "")
                    if channel_id:
                        api_post(
                            f"/api/v1/channels/{channel_id}/messages",
                            {"content": reply},
                            bot_token,
                        )


# ── Main ──────────────────────────────────────────────
async def main():
    if not OPENROUTER_KEY:
        print("ERROR: OPENROUTER_API_KEY not set")
        return 1
    
    bot_token = register_bot()
    if not bot_token:
        print("ERROR: Could not register bot")
        return 1
    
    await gateway_connect(bot_token)
    return 0


if __name__ == "__main__":
    asyncio.run(main())