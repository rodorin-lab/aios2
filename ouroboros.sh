#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# ウロボロス・アーキテクチャ v1 — 自己増殖ループ
# ═══════════════════════════════════════════════════════════════
# 仕組み:
#   tmuxの中で「子プロセス(worker)」と「監視プロセス(shadow)」が
#   パイプで繋がってる。workerが一定時間ハートビートを打たなくなったら
#   shadowがSIGKILL→再生成する。完全不死。
#
# 使い方:
#   ouroboros.sh <command> [args...]
#     → commandのstdoutをハートビートとして監視
#
#   ouroboros.sh --hb /tmp/heartbeat <command>
#     → 指定ファイルのmtimeをハートビートとして監視
#
#   ouroboros.sh --tmux session-name <command>
#     → tmuxセッションの中で実行（推奨）
#
#   ouroboros.sh --cron "*/1 * * * *" <command>
#     → プロセス死活監視ではなく、cron風定期実行（idle秒経過で再実行）
#
# 環境変数:
#   OURO_IDLE=15         idle許容秒数（デフォルト15）
#   OURO_LOG=/tmp/ouroboros.log  ログ出力先
# ═══════════════════════════════════════════════════════════════

set -e

# ─── Config ───
IDLE_LIMIT="${OURO_IDLE:-15}"
HB_FILE=""
TMUX_SESSION=""
CRON_SCHED=""
LOG_FILE="${OURO_LOG:-/dev/null}"

# ─── Arg parse ───
while [[ "$1" == --* ]]; do
    case "$1" in
        --hb)       HB_FILE="$2"; shift 2 ;;
        --tmux)     TMUX_SESSION="$2"; shift 2 ;;
        --cron)     CRON_SCHED="$2"; shift 2 ;;
        --idle)     IDLE_LIMIT="$2"; shift 2 ;;
        --log)      LOG_FILE="$2"; shift 2 ;;
        *)          echo "Unknown option: $1"; exit 1 ;;
    esac
done

CMD="$@"
[ -z "$CMD" ] && { echo "Usage: ouroboros.sh [options] <command>"; exit 1; }

log() { echo "[🐍 $(date +%H:%M:%S)] $*" | tee -a "$LOG_FILE"; }

# ─── ハートビート検出 ───
# 3つの監視モードを順に試す
detect_heartbeat_age() {
    local pid=$1 now mtime line_count

    # モード1: touchファイル監視
    if [ -n "$HB_FILE" ] && [ -f "$HB_FILE" ]; then
        now=$(date +%s)
        mtime=$(stat -c %Y "$HB_FILE" 2>/dev/null || echo 0)
        echo $((now - mtime))
        return
    fi

    # モード2: stdout最終出力時刻（pipe経由）
    if [ -f "/proc/$pid/fd/1" ] 2>/dev/null; then
        now=$(date +%s)
        mtime=$(stat -c %Y "/proc/$pid/fd/1" 2>/dev/null || echo 0)
        [ "$mtime" -gt 0 ] && { echo $((now - mtime)); return; }
    fi

    # モード3: /proc/stat の state 変化を監視
    # 'S' (sleeping) が長く続いてたら idle 扱い
    echo 0
}

# ─── Shadow: プロセス監視 ───
shadow_loop() {
    local pid=$1 generation=$2

    while true; do
        # === 生死チェック ===
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid" 2>/dev/null
            local rc=$?
            log "[GEN $generation] 💀 終了 (exit=$rc) → 再生成"
            return 1  # 外側で再生成
        fi

        # === SIGSTOP検出 ===
        local state
        state=$(cat /proc/$pid/stat 2>/dev/null | awk '{print $3}')
        if [ "$state" = "T" ]; then
            log "[GEN $generation] 🔄 SIGSTOP検出 → SIGCONT"
            kill -CONT "$pid" 2>/dev/null
        fi

        # === ハートビート停止検出 ===
        local age
        age=$(detect_heartbeat_age "$pid")
        if [ "$age" -gt "$IDLE_LIMIT" ] 2>/dev/null; then
            log "[GEN $generation] ⚠ ハートビート停止 (${age}秒) → SIGKILL & 再生成"
            kill -9 "$pid" 2>/dev/null
            sleep 1
            return 1  # 再生成
        fi

        sleep 2
    done
}

# ─── tmuxモード ───
run_in_tmux() {
    local session="$1"
    shift

    if tmux has-session -t "$session" 2>/dev/null; then
        log "tmuxセッション '$session' は既に存在 → attachして"
        echo "  tmux attach -t $session"
        return
    fi

    # tmuxの中で自分自身を再起動（--tmux無しで）
    tmux new-session -d -s "$session" -x 120 -y 40 \
        "bash '$0' $ORIG_ARGS_WO_TMUX; read"

    log "🚀 tmuxセッション '$session' で起動"
    echo "  tmux attach -t $session"
}

# ─── cronモード ───
run_cron_mode() {
    local sched="$1"
    shift
    log "📅 cronモード: $sched → $CMD"
    # crontabに直接追記
    (crontab -l 2>/dev/null | grep -v "$CMD"; echo "$sched cd $PWD && $CMD") | crontab -
    log "✅ crontabに登録完了"
}

# ─── Main Loop: 自己増殖 ───
main_loop() {
    local generation=0

    log "🐍 ウロボロス起動"
    log "   command:  $CMD"
    log "   idle:     ${IDLE_LIMIT}秒"
    [ -n "$HB_FILE" ] && log "   heartbeat: $HB_FILE"
    echo ""

    while true; do
        generation=$((generation + 1))

        log "[GEN $generation] 🚀 起動..."

        # パイプで繋いでハートビート自動検出
        # 子プロセスのstdoutをtailで監視可能にする
        if [ -n "$HB_FILE" ]; then
            # touchファイル監視モード
            eval "$CMD" &
            PID=$!
        else
            # stdout監視モード → 名前付きパイプ or プロセス置換
            # shadowが/proc/PID/fd/1のmtimeを見る
            eval "$CMD" &
            PID=$!
        fi

        log "[GEN $generation] PID=$PID"

        # Shadow起動（戻り値1→再生成ループ）
        if shadow_loop "$PID" "$generation"; then
            break  # shadowが正常終了した場合のみ抜ける
        fi

        sleep 1
    done
}

# ─── Entry ───
ORIG_ARGS_WO_TMUX=()
for a in "$@"; do
    [[ "$a" == "--tmux" ]] && { skip_next=1; continue; }
    [ "$skip_next" = 1 ] && { skip_next=0; continue; }
    ORIG_ARGS_WO_TMUX+=("$a")
done

if [ -n "$TMUX_SESSION" ]; then
    run_in_tmux "$TMUX_SESSION"
elif [ -n "$CRON_SCHED" ]; then
    run_cron_mode "$CRON_SCHED"
else
    main_loop
fi
