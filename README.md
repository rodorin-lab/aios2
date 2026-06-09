# 🐍 AIOS2 — AIオペレーティングシステム ツールキット

![Status](https://img.shields.io/badge/status-%E5%AE%9F%E6%88%A6%E9%81%8B%E7%94%A8%E4%B8%AD-brightgreen) ![Stack](https://img.shields.io/badge/stack-Python%20%2B%20Bash-blue)

AXI CYBERDECK の **常駐プロセス管理・自己修復・ライブビジョン** を支えるコアツール群だよ！

## 🎯 主要コンポーネント

### 🐉 ウロボロス (Ouroboros)
自己増殖型の不死身プロセス管理。落ちても自動復活！

```bash
./ouroboros-launcher.sh start    # 全プロセス起動
./ouroboros-launcher.sh stop     # 全停止
./ouroboros-launcher.sh status   # 状態確認
./ouroboros-launcher.sh restart  # 再起動
```

### 👁️ ライブビジョン
- `live_vision.py` — リアルタイム画像認識

### 🧠 メモリブリッジ
- `mem0_bridge.py` — AI間メモリ共有

### 🔮 Crystal LR
- `crystal_lr.py` — クリスタル低ランク最適化

### 🎵 Accord
- `accord_crystal_bot.py` — Discordボット連携
- `accordserver/` — サーバー実装

### 🔗 その他
- `axi_gdb_link.py` — GDBデバッガ連携
- `send_cmd.py` — リモートコマンド送信
- `AXIWEB.html` — Webインターフェース

## 🛠 技術

- Bashスクリプト群
- Python 3
- `/dev/shm` 共有メモリ
- プロセス監視・自動復旧

## 📝 作者

- **ロドリン** & **シンクロ（グラム）** 💎🛸
- rodorin-lab © 2026
