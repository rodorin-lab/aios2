#!/bin/bash
# ═══════════════════════════════════════════════════════════════
# ouroboros-wrap.sh — ウロボロス用ラッパー
# プロセス起動＋ハートビート保証を1つのスクリプトに
# ═══════════════════════════════════════════════════════════════
# 使い方: ouroboros-wrap.sh <name> <command...>
#   例: ouroboros-wrap.sh api-server python3 -B api_server.py

NAME="$1"
shift

HB_FILE="/tmp/ouroboros-hb-${NAME}.hb"
CMD="$@"

# プロセス側にハートビートがない場合の保険
# 5秒ごとにhbファイルをtouchする別スレッド的な動き
(
    while true; do
        touch "$HB_FILE"
        sleep 5
    done
) &
HB_PID=$!

# 実際のプロセス起動
eval "$CMD" &
CMD_PID=$!

# どっちか死んだら全部kill
wait $CMD_PID
RC=$?

# hbループも掃除
kill $HB_PID 2>/dev/null
exit $RC
