#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# NEXUS-EMU ウロボロス統合ランチャー
#   ouroboros.shを使って全常駐プロセスを不死身化
# ═══════════════════════════════════════════════════════════════
#
# 使い方:
#   ./ouroboros-launcher.sh start    全プロセス起動
#   ./ouroboros-launcher.sh stop     全停止
#   ./ouroboros-launcher.sh status   状態確認
#   ./ouroboros-launcher.sh restart  再起動
# ═══════════════════════════════════════════════════════════════

DIR="$(cd "$(dirname "$0")" && pwd)"
OURO="$DIR/ouroboros.sh"
LOG_DIR="/tmp/ouroboros"
mkdir -p "$LOG_DIR"

# ─── 監視対象プロセス ───
# 各プロセスは touch /tmp/ouroboros-<name>.hb でハートビートを打つ
declare -A PROCESSES
PROCESSES=(
    ["api-server"]="python3 -B $DIR/nexus-emu-v3-tauri/api_server.py"
    ["voice-mirror"]="python3 -B $DIR/nexus-emu-v3-tauri/voice_mirror.py"
    ["crystal-resident"]="python3 -B $DIR/nexus-emu-v3-tauri/resident_crystal.py"
    ["axi-resident"]="python3 -B $DIR/axi-resident/resident_loop.py"
    ["nexus-tts"]="python3 -B $DIR/nexus-emu-v3-tauri/nexus_tts.py"
)

# 各プロセスのハートビートファイル
HB_PREFIX="/tmp/ouroboros-hb"

# ─── PIDファイル管理 ───
PID_FILE="/tmp/ouroboros-pids"

get_ouro_pids() {
    if [ -f "$PID_FILE" ]; then
        cat "$PID_FILE"
    fi
}

save_pid() {
    local name="$1" pid="$2"
    # PIDファイルから同名の古いエントリを削除して追記
    local tmp=$(mktemp)
    grep -v "^${name}|" "$PID_FILE" 2>/dev/null > "$tmp" || true
    echo "${name}|${pid}" >> "$tmp"
    mv "$tmp" "$PID_FILE"
}

WRAPPER="$DIR/ouroboros-wrap.sh"

# ─── 起動 ───
start_all() {
    echo "🐍 ウロボロス起動シーケンス開始"

    for name in "${!PROCESSES[@]}"; do
        cmd="${PROCESSES[$name]}"
        hb_file="${HB_PREFIX}-${name}.hb"

        # ハートビートファイル初期化
        touch "$hb_file"

        # ラッパースクリプト経由でウロボロス起動
        # ouroboros-wrap.shがhb touch保証＋プロセス起動を行う
        OURO_LOG="${LOG_DIR}/${name}.log" \
        OURO_IDLE=25 \
        bash "$OURO" --hb "$hb_file" --log "${LOG_DIR}/${name}.log" \
            bash "$WRAPPER" "$name" $cmd \
            2>&1 &

        OURO_PID=$!
        save_pid "$name" "$OURO_PID"
        echo "  🐍 $name → PID $OURO_PID (hb: $hb_file, idle: 25秒)"
        sleep 1
    done

    echo ""
    echo "✅ 全プロセス起動完了"
    echo "  ログ: $LOG_DIR/*.log"
    echo "  確認: ./ouroboros-launcher.sh status"
}

# ─── 停止 ───
stop_all() {
    echo "🐍 ウロボロス停止シーケンス"
    for pid in $(get_ouro_pids | cut -d'|' -f2); do
        echo "  ⚔ PID $pid を強制終了"
        # ouroborosツリー全体を殺す
        kill -9 "$pid" 2>/dev/null
        # 子プロセスも掃除
        pkill -P "$pid" 2>/dev/null
    done
    rm -f "$PID_FILE" "$HB_PREFIX"-*
    echo "✅ 全停止"
}

# ─── 状態確認 ───
show_status() {
    echo "🐍 ウロボロス状態"
    echo "───"
    local any=0
    while IFS='|' read -r name pid; do
        if kill -0 "$pid" 2>/dev/null; then
            local age=0
            local hb_file="${HB_PREFIX}-${name}.hb"
            if [ -f "$hb_file" ]; then
                local now=$(date +%s)
                local mtime=$(stat -c %Y "$hb_file" 2>/dev/null || echo 0)
                age=$((now - mtime))
            fi
            echo "  ✅ $name → PID $pid (hb: ${age}秒前)"
            any=1
        else
            echo "  💀 $name → PID $pid (死亡)"
        fi
    done < <(get_ouro_pids)
    [ "$any" = 0 ] && echo "  （プロセスなし）"
}

# ─── Main ───
case "${1:-status}" in
    start)   start_all ;;
    stop)    stop_all ;;
    restart) stop_all; sleep 1; start_all ;;
    status)  show_status ;;
    *)
        echo "使い方: $0 {start|stop|restart|status}"
        echo ""
        echo "起動対象プロセス:"
        for name in "${!PROCESSES[@]}"; do
            echo "  - $name: ${PROCESSES[$name]}"
        done
        ;;
esac
