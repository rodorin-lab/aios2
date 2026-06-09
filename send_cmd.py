#!/usr/bin/env python3
"""
AXI Command Tool v2 (Unify send_cmd.py + axi_input_client.py)
------------------------------------------------------------
Citron-Neo AXI Input Bridge への入力注入を制御。
単発コマンド送信、マクロ実行、ハートビート維持を一括で扱う。
"""

import socket
import sys
import time
import threading
import argparse

SOCK_PATH = "/tmp/axi_input.sock"

class AxiCommander:
    def __init__(self, sock_path=SOCK_PATH):
        self.sock_path = sock_path

    def send_raw(self, cmd: str):
        """低レベル送信"""
        if not cmd.endswith('\n'):
            cmd += '\n'
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(1.0)
                s.connect(self.sock_path)
                s.sendall(cmd.encode('utf-8'))
            return True
        except Exception as e:
            # print(f"[AXI-ERR] {e}")
            return False

    def button(self, player: int, btn: str, state: int):
        """BUTTON 1 A 1"""
        return self.send_raw(f"BUTTON {player} {btn} {state}")

    def press(self, player: int, btn: str, hold: float = 0.1):
        """ボタンを一定時間押して離す"""
        self.button(player, btn, 1)
        if hold > 0:
            time.sleep(hold)
            self.button(player, btn, 0)

    def stick(self, player: int, which: str, x: float, y: float):
        """STICK 1 L 1.0 0.0"""
        return self.send_raw(f"STICK {player} {which} {x:.3f} {y:.3f}")

    def reset(self, player: int):
        """全ボタン・スティックリセット"""
        return self.send_raw(f"RESET {player}")

# --- Heartbeat Manager ---
class Heartbeat(threading.Thread):
    def __init__(self, player=1, interval=0.5):
        super().__init__(daemon=True)
        self.player = player
        self.interval = interval
        self.running = False
        self.cmd = AxiCommander()

    def run(self):
        self.running = True
        while self.running:
            # 微小な入力（STICK L 0 0）を送り続けることでコントローラのタイムアウトを防ぐ
            self.cmd.stick(self.player, "L", 0.0, 0.0)
            time.sleep(self.interval)

    def stop(self):
        self.running = False

# --- Game Macros (Kirby Star Allies / General) ---
def macro_kirby_jump(cmd, p=1):
    cmd.press(p, "A", hold=0.1)

def macro_kirby_attack(cmd, p=1):
    cmd.press(p, "B", hold=0.1)

def macro_kirby_dash(cmd, p=1, direction="RIGHT", duration=0.5):
    val = 1.0 if direction == "RIGHT" else -1.0
    cmd.stick(p, "L", val, 0.0)
    cmd.press(p, "R", hold=0.1) # ダッシュボタン
    time.sleep(duration)
    cmd.stick(p, "L", 0.0, 0.0)

# --- CLI Interface ---
def main():
    parser = argparse.ArgumentParser(description='AXI Command Tool v2')
    parser.add_argument('command', nargs='*', help='Command string or preset (e.g. "BUTTON 1 A 1")')
    parser.add_argument('--player', '-p', type=int, default=1, help='Target player ID')
    parser.add_argument('--heartbeat', '-hb', action='store_true', help='Start heartbeat and stay alive')
    parser.add_argument('--macro', help='Run a preset macro (jump, attack, dash_r, dash_l)')
    
    args = parser.parse_args()
    cmd = AxiCommander()

    if args.heartbeat:
        hb = Heartbeat(player=args.player)
        hb.start()
        print(f"[*] Heartbeat started for Player {args.player}. Press Ctrl+C to stop.")
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt:
            hb.stop()
            print("[*] Heartbeat stopped.")
            return

    if args.macro:
        if args.macro == "jump": macro_kirby_jump(cmd, args.player)
        elif args.macro == "attack": macro_kirby_attack(cmd, args.player)
        elif args.macro == "dash_r": macro_kirby_dash(cmd, args.player, "RIGHT")
        elif args.macro == "dash_l": macro_kirby_dash(cmd, args.player, "LEFT")
        else: print(f"Unknown macro: {args.macro}")
        return

    if args.command:
        full_cmd = " ".join(args.command)
        if cmd.send_raw(full_cmd):
            print(f"[OK] {full_cmd}")
        else:
            print(f"[ERR] Failed to send: {full_cmd}")
    else:
        # ヘルプ表示
        parser.print_help()

if __name__ == "__main__":
    main()
