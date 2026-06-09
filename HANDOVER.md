# AXI.CYBERDECK v3.0 HOLO-EDITION - 引き継ぎメモ

## 作成日: 2026-04-24
## ステータス: ベータ版動作中
## 次の担当者向け

---

## 1. プロジェクト概要

AXI.CYBERDECK は、Gentoo Minimal Live CD をベースにした「ゲーミング AI OS」です。
ターミナル・RPG・AIモンスターファーム・サイバーパンク演出が融合した、
ド派手なゲーミングターミナルインターフェースを目指しています。

---

## 2. ディレクトリ構造

```
/home/rodorin/AIOS2/
├── axi-live/                          # ISOビルド設定・オーバーレイ
│   ├── tools/
│   │   └── build-axi-live-iso.sh      # ISOビルドスクリプト
│   └── overlay/                       # ISO組み込み用ファイル
│       ├── usr/local/bin/axi-live-autologin.sh
│       ├── usr/local/bin/axi-live-tui.sh
│       └── usr/local/axi-live-tui/    # ISO内TUI配置先
│
├── axi-live-tui/                      # 開発用TUIディレクトリ
│   ├── main.py                        # 標準版TUI（マルチスクリーン）
│   ├── requirements.txt
│   ├── screens/                       # 各画面
│   │   ├── ai_chat.py                 # AIチャット画面（Ollama連携）
│   │   ├── hacker_terminal.py         # システム情報画面
│   │   ├── matrix_effect.py           # マトリエフェクト画面
│   │   └── system_monitor.py          # モニタ画面
│   ├── ai/
│   │   └── ollama_client.py           # Ollama APIクライアント
│   └── game/
│       └── main.py                    # ★ RPGゲーミング版 ★
│
├── axi-live-build/                    # ビルド成果物（作業ディレクトリ）
└── axi-live-prototype.iso             # 完全品ISO（934MB）
```

---

## 3. 二つのTUI実装

### A) 標準版 TUI (`axi-live-tui/main.py`)
- **方式**: Textual製、マルチスクリーン
- **構成**: システム情報 → AIチャット → マトリエフェクト → モニタ
- **AI連携**: `ai/ollama_client.py` で Ollama へ通信
- **状態**: 動作確認済み

### B) ゲーミング版 TUI (`axi-live-tui/game/main.py`) ← 最新・最終版
- **方式**: Textual製、ワンスクリーン + 3Dホログラム
- **構成**: パーティ + モンスター農場 + 戦闘 + AIルーター + クエスト + 実績
- **AI連携**: ScorpionRouter クラスで Ollama 状態監視
- **状態**: 最終実装完了、動作確認済み
- **次の人へ**: **こちらがメインです**

---

## 4. ローカルLLM（Ollama）連携状況

### 実装済み機能
1. **ScorpionRouter クラス** (`game/main.py`)
   - `http://127.0.0.1:11434` でOllama待機
   - Cloud/Local 自動フォールバック（Cloudは未実装）
   - ステータス: ONLINE/OFFLINE

2. **OllamaClient クラス** (`ai/ollama_client.py`)
   - `/api/tags` でモデル一覧取得
   - `/api/generate` で生成
   - `/api/chat` で対話
   - デフォルトモデル: `qwen2.5:7b`

3. **コマンド連携**
   - `scorpion` → ScorpionRouter 状態表示
   - `ai <メッセージ>` → Ollama へ問い合わせ
   - 失敗時 → フォールバックメッセージ

### 起動スクリプトの連携
- `axi-live-autologin.sh` → `axi-live-tui.sh` → `main.py`
- Ollama 自動起動: `nohup ollama serve &`

---

## 5. game版の主要システム

### 5-1. パーティシステム
```python
self.party = [
    PartyMember("AXI", "Neural Commander", "LEADER", ...),
    PartyMember("SCORPION", "AI Router", "SUPPORT", ...),
    PartyMember("SAMURAI", "Code Ninja", "DAMAGE", ...),
]
```
- HP/MP/ATK/DEF/EXP/LV 表示
- スキル: NEURAL_LINK, SYSTEM_SCAN, AI_BROKER 等

### 5-2. クエストシステム
- 3つの初期クエスト（Boot Sequence, Build ISO, AI Integration）
- 難易度: EASY / MED / HARD / BOSS
- 達成時に EXP 配布

### 5-3. モンスター農場
- 出現: `spawn error.log DEBUG` → DEBUG型
- 出現: `spawn http://... RECON` → RECON型
- 5種類: DEBUG, RECON, DEV, COMBAT, STEALTH
- 育成: `train <name>`, `feed <name> <source>`
- 進化: `evolve <name>`（LV.3以上）
- 合体: `fuse <m1> <m2>` → 実績「Chimera」

### 5-4. 戦闘システム
- `scan` → 敵出現（NullPointer, SegFault, MemoryLeak, 404_Demon, BufferOverflow）
- `attack` → 先頭パーティメンバーが攻撃
- 敵のカウンター実装済み
- 戦闘UI: 敵HPバー + パーティHP/MPバー + コマンド表示

### 5-5. 実績システム（10種類）
| ID | タイトル | 解除条件 |
|----|---------|---------|
| FIRST_BOOT | First Contact | 初回起動（自動）|
| FIRST_COMMAND | Operator | 最初のコマンド実行 |
| FIRST_QUEST | Quest Accepted | クエスト達成 |
| FIRST_AI_CHAT | AI Whisperer | AIと会話 |
| ERROR_SLAYER | Bug Hunter | エラー修正 |
| BUILDER | Constructor | ビルド成功 |
| PARTY_LEADER | Commander | 全パーティアクティブ |
| MONSTER_TAMER | Beast Master | 最初のモンスター出現 |
| EVOLUTION | Transcendence | モンスター進化 |
| FUSION_MASTER | Chimera | モンスター合体 |

### 5-6. 視覚設定（VisualSettings）
```python
self.visual.effects_enabled   # 全演出ON/OFF
self.visual.holo_enabled      # ホログラムON/OFF
self.visual.glitch_enabled    # グリッチON/OFF
self.visual.scanlines_enabled # スキャンラインON/OFF
self.visual.pulse_enabled     # パルスON/OFF
self.visual.radar_enabled     # レーダーON/OFF
```
- `effects on/off` → 全効果一括切替
- `Ctrl+H` → ショートカット

---

## 6. 3Dホログラム演出（実装済み）

### レイヤー効果
| クラス | 色 | 用途 |
|-------|-----|------|
| `.layer-front` | 白 `#ffffff` | 前衛（近く）|
| `.layer-mid` | 灰 `#888888` | 中衛 |
| `.layer-back` | 暗灰 `#444444` | 後衛（遠く）|

### 奥行きログ
| 接頭辞 | クラス | 用途 |
|-------|--------|------|
| `>>>` | `depth-near` | 最新ログ（明るい緑）|
| `>>` | `depth-mid` | 中間ログ |
| `>` | `depth-far` | 古いログ（暗い緑）|

### リアルタイムアニメーション（2秒周期 `_tick`）
| 要素 | アニメーション |
|------|--------------|
| レーダー | 中心文字 ◇◆◈◎ が回転 |
| アバター | グリッチ文字 ▓▒░█▀ が変化 |
| グリッチヘッダ | FRAME:XXX が更新 |
| パルスバー | `<═══════════════>` 長さ変化 |

---

## 7. ゲームモード（7種類）

| モード | 色 | 絵文字 | 主な用途 |
|-------|-----|--------|---------|
| NORMAL | 緑 #00ff41 | ◆ | 通常ターミナル |
| DEV | シアン #00ffff | ⚒ | 開発・ビルド |
| RECON | 橙 #ffaa00 | ◉ | 情報収集・スキャン |
| BATTLE | 赤 #ff0040 | ⚔ | 戦闘時 |
| FARM | 緑 #00ff00 | ≡ | モンスター育成 |
| DIVE | マゼンタ #ff00ff | ▼ | 深層調査 |
| GHOST | 灰 #888888 | 👻 | 隠密・ステルス |

---

## 8. 状態保存

- **セーブ先**: `~/.axi-cyberdeck/savegame.json`
- **保存内容**: パーティ, モンスター, クエスト, 実績, セッション統計, モード, 視覚設定
- **自動保存**: `save` / `load` / `exit` コマンド
- **手動保存**: `Ctrl+S`

---

## 9. 残された課題（TODO）

### 優先度高
1. **コマンド入力時の波紋エフェクト**
   - 現状: パルスバーは常時表示
   - 目標: `spawn` や `attack` 入力時に特別な波紋を出す

2. **画面切替型戦闘 UI**
   - 現状: ワンスクリーン内に戻闘UIを表示
   - 目標: `Ctrl+F` でフルスクリーン戦闘画面に切り替え

3. **モンスター育成グラフ**
   - 現状: LV, HP, ATK を数値のみ表示
   - 目標: ASCII/Unicode で成長グラフを表示

### 優先度中
4. **Ollama Cloud フォールバック**
   - 現状: Local のみ対応、Cloud エンドポイントは未接続
   - 目標: `Cloud OFFLINE` → 自動的に `Local` に切替

5. **AI アバター対話**
   - 現状: `ai こんにちは` → 固定ログ
   - 目標: 実際に Ollama と会話して結果をログに表示

6. **グリッチノイズ強化**
   - 現状: ヘッダーのみ
   - 目標: 画面全体にランダムノイズ（0.5秒間隔）

### 優先度低
7. **マトリックス雨の統合**
   - `screens/matrix_effect.py` を game版に組み込む
   - `dive` コマンド実行時に全画面マトリックス表示

8. **ISO への組み込み**
   - `axi-live/overlay/usr/local/axi-live-tui/` に game/main.py を配備
   - 起動スクリプトで `python3 game/main.py` を呼ぶよう修正

---

## 10. Textual の制限と注意

| 項目 | 制限 | 対応策 |
|------|------|--------|
| `linear-gradient` | CSS非対応 | 単色の背景で代用 |
| `border: dotted` | CSS非対応 | `solid/dashed/double/thick` のみ |
| マルチライン f-string | インデント破壊 | 単純な join() を使用 |
| `focus=True` | `Input.__init__` に無い | `on_mount()` で `.focus()` を呼ぶ |

---

## 11. 起動確認手順

```bash
# 1. 依存インストール（初回のみ）
pip3 install textual httpx

# 2. syntaxチェック
cd /home/rodorin/AIOS2/axi-live-tui/game
python3 -m py_compile main.py && echo "OK"

# 3. 起動テスト（5秒で強制終了）
timeout 5 python3 main.py

# 4. 完全起動（ユーザー操作必要）
python3 main.py
```

---

## 12. コマンド早見表

```
# 情報表示
party            quest            achievement      status

# モンスター農場
spawn error.log DEBUG
train LogHound_001
evolve LogHound_001
fuse m1 m2
monster          # 農場表示

# 戦闘
scan             # 敵を出現
attack           # 攻撃
enemy            # 敵状態確認

# AI
ai こんにちは    # AI会話
scorpion         # ルーター状態

# モード切替
mode BATTLE      # 戦闘モード（赤）
mode DIVE        # ダイブモード（マゼンタ）
mode NORMAL      # 通常モード（緑）

# 視覚効果
effects on       # 全効果ON
effects off      # 全効果OFF
holo on          # ホログラムON
glitch on        # グリッチON
pulse on         # パルスON
radar on         # レーダーON

# セーブ/ロード
save             load

# 終了
exit             quit             Esc
```

---

## 13. ISOビルド手順（参考）

```bash
cd /home/rodorin/AIOS2/axi-live/tools

./build-axi-live-iso.sh \
  --source /home/rodorin/AIOS2/install-amd64-minimal-*.iso \
  --output /home/rodorin/AIOS2/axi-live-prototype.iso
```

---

## 14. 連絡先

- プロジェクトルート: `/home/rodorin/AIOS2`
- 開発版TUI: `/home/rodorin/AIOS2/axi-live-tui/game/main.py`
- ISOビルドスクリプト: `/home/rodorin/AIOS2/axi-live/tools/build-axi-live-iso.sh`
- 保存データ: `~/.axi-cyberdeck/savegame.json`

---

## 15. 次の担当者へ

1. **まず動かす**: `python3 -m py_compile main.py` → `timeout 5 python3 main.py`
2. **次に遊ぶ**: `scan` → `attack` → `spawn error.log` → `monster`
3. **次に改造**: `update_terminal()` の演出強化 or `_make_combat_ui()` の完成度UP
4. **最後にISO化**: `axi-live/overlay` にコピー → ビルドスクリプト実行

AXI.CYBERDECK は「遊びながら進化していくターミナル」です。
自由に改造して、毎日開きたくなるターミナルにしてください。

---

*引き継ぎメモ完了*
