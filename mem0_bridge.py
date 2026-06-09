#!/usr/bin/env python3
"""
Mem0 Bridge - Hermes長期記憶エンジン
Mem0をバックエンドに使い、高度な埋め込みベースの意味記憶を提供する
"""

import json
import sys
import os
from datetime import datetime

def init_mem0():
    """Mem0クライアントを初期化"""
    from mem0 import Memory
    
    # 環境変数からAPIキーを取得（なければデフォルト）
    api_key = os.environ.get("MEM0_API_KEY", os.environ.get("OPENAI_API_KEY", ""))
    
    config = {
        "llm": {
            "provider": "openai",
            "config": {
                "api_key": api_key,
                "model": "gpt-4o-mini",
            }
        },
        "embedder": {
            "provider": "openai",
            "config": {
                "api_key": api_key,
                "model": "text-embedding-3-small",
            }
        },
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "path": os.path.expanduser("~/.hermes/mem0_db"),
                "collection_name": "hermes_memory",
            }
        },
        "history_db_path": os.path.expanduser("~/.hermes/mem0_history.db"),
    }
    
    return Memory.from_config(config)


def add_memory(m: Memory, content: str, user_id: str = "rodorin"):
    """記憶を追加"""
    result = m.add(content, user_id=user_id)
    return result


def search_memory(m: Memory, query: str, user_id: str = "rodorin", limit: int = 5):
    """記憶を検索"""
    results = m.search(query, user_id=user_id, limit=limit)
    return results


def get_all_memories(m: Memory, user_id: str = "rodorin"):
    """全記憶を取得"""
    return m.get_all(user_id=user_id)


def format_results(results):
    """検索結果を読みやすくフォーマット"""
    if not results:
        return "メモリが見つかりませんでした。"
    
    lines = []
    for i, r in enumerate(results, 1):
        memory = r.get("memory", str(r))
        score = r.get("score", None)
        if score:
            lines.append(f"[{i}] (score: {score:.3f}) {memory}")
        else:
            lines.append(f"[{i}] {memory}")
    
    return "\n".join(lines)


def cli():
    """CLIモード"""
    if len(sys.argv) < 2:
        print("Usage: python3 mem0_bridge.py <add|search|list> [text...]")
        print("  add '覚えたい内容'        - 記憶を追加")
        print("  search '検索クエリ'      - 記憶を検索")
        print("  list                     - 全記憶表示")
        sys.exit(1)
    
    command = sys.argv[1]
    
    try:
        m = init_mem0()
    except Exception as e:
        print(f"ERROR: Mem0初期化失敗: {e}")
        sys.exit(1)
    
    if command == "add":
        if len(sys.argv) < 3:
            print("ERROR: 追加するテキストを指定してください")
            sys.exit(1)
        text = " ".join(sys.argv[2:])
        result = add_memory(m, text)
        print(f"✅ 記憶を追加しました: {text[:80]}...")
        
    elif command == "search":
        if len(sys.argv) < 3:
            print("ERROR: 検索クエリを指定してください")
            sys.exit(1)
        query = " ".join(sys.argv[2:])
        results = search_memory(m, query)
        print(format_results(results))
        
    elif command == "list":
        results = get_all_memories(m)
        print(format_results(results))
        
    else:
        print(f"不明なコマンド: {command}")


if __name__ == "__main__":
    cli()
