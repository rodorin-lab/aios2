#!/usr/bin/env python3
"""
AXI-GDB-Link v1.0 — GDBでエミュの心臓から座標を直接抜く
ロドリン & クリスタル & アーク 共同開発

pygdbmiでCitron/Edenにアタッチし、ゲストRAMから
ユニットデータ（HP, 座標x/y/z, 名前）を抽出して
Hermesの疑似3Dワールドとして /dev/shm に書き出す。
"""
import os
import json
import time
import struct
import sys
from pygdbmi.gdbcontroller import GdbController

class AXIGDBLink:
    def __init__(self, process_name="citron"):
        self.process_name = process_name
        self.pid = self._get_pid()
        self.gdb = GdbController()
        self.guest_ram_base = None
        self._attach()
        if self.guest_ram_base:
            print(f"  ⚡ AXI-GDB-Link Established")
            print(f"     Target : {process_name} (PID: {self.pid})")
            print(f"     RAM    : {hex(self.guest_ram_base)}")

    def _get_pid(self):
        try:
            return int(os.popen(f"pidof {self.process_name}").read().split()[0])
        except:
            raise RuntimeError(f"Process '{self.process_name}' not found. Start Citron first!")

    def _gdb_cmd(self, cmd):
        """GDBコマンドを送って結果を返す"""
        resp = self.gdb.write(cmd, timeout_sec=10)
        return [r for r in resp if r.get('type') == 'result']

    def _attach(self):
        """GDBでプロセスにアタッチ"""
        resp = self._gdb_cmd(f"attach {self.pid}")
        # /proc/pid/maps からゲストRAMを探す
        maps_path = f"/proc/{self.pid}/maps"
        with open(maps_path, 'r') as f:
            for line in f:
                parts = line.split()
                addr_range = parts[0]
                start, end = [int(x, 16) for x in addr_range.split('-')]
                size = end - start
                if 100*1024*1024 <= size <= 200*1024*1024:
                    if "rw-p" in parts[1] and "00:00 0" in line and "[heap]" not in line:
                        self.guest_ram_base = start
                        self.guest_ram_size = size
                        break

    def read_memory(self, offset, size):
        """GDBでゲストRAMのoffsetからsizeバイト読み取り"""
        addr = self.guest_ram_base + offset
        resp = self._gdb_cmd(f"-data-read-memory-bytes {addr} {size}")
        try:
            hex_str = resp[0]['payload']['memory'][0]['contents']
            return bytes.fromhex(hex_str)
        except:
            return None

    def read_u32(self, offset):
        raw = self.read_memory(offset, 4)
        if raw is None: return None
        return struct.unpack("<I", raw)[0]

    def read_f32(self, offset):
        raw = self.read_memory(offset, 4)
        if raw is None: return None
        return struct.unpack("<f", raw)[0]

    def scan_u32(self, value, region_start=0, region_size=None):
        """値でRAMをスキャンして一致する全オフセットを返す"""
        if region_size is None:
            region_size = self.guest_ram_size
        matches = []
        chunk = 0x100000  # 1MB単位
        for base in range(region_start, region_start + region_size, chunk):
            raw = self.read_memory(base, min(chunk, region_start + region_size - base))
            if raw is None: continue
            for i in range(0, len(raw) - 3, 4):
                val = struct.unpack_from("<I", raw, i)[0]
                if val == value:
                    matches.append(base + i)
            if len(matches) > 1000:
                return matches[:1000]  # 多すぎたら打ち切り
        return matches

    def dump_region(self, offset, size):
        """指定領域をダンプしてhexで表示"""
        raw = self.read_memory(offset, size)
        if raw is None:
            print("  ❌ Read failed")
            return
        for i in range(0, len(raw), 16):
            hex_part = ' '.join(f"{b:02x}" for b in raw[i:i+16])
            ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in raw[i:i+16])
            print(f"  {offset+i:08x}: {hex_part:<48} |{ascii_part}|")

    def detach(self):
        self._gdb_cmd("detach")
        self.gdb.exit()

# --- CLI ---
if __name__ == "__main__":
    proc = sys.argv[1] if len(sys.argv) > 1 else "citron"
    gdb_link = AXIGDBLink(proc)

    if len(sys.argv) > 2:
        cmd = sys.argv[2]
        if cmd == "scan":
            val = int(sys.argv[3])
            print(f"  🔍 Scanning for {val}...")
            matches = gdb_link.scan_u32(val)
            print(f"  Found {len(matches)} matches")
            for m in matches[:20]:
                print(f"    0x{m:x}")

        elif cmd == "dump":
            off = int(sys.argv[3], 16)
            size = int(sys.argv[4], 16) if len(sys.argv) > 4 else 256
            gdb_link.dump_region(off, size)

        elif cmd == "read":
            off = int(sys.argv[3], 16)
            val = gdb_link.read_u32(off)
            print(f"  u32 @ 0x{off:x} = {val}")

    gdb_link.detach()
