#!/usr/bin/env python3
"""Send L+R to Citron via a temporary uinput Pro Controller"""
import struct, fcntl, os, time

UI_SET_EVBIT = 0x40045564; UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501; UI_DEV_DESTROY = 0x5502
BUS_USB = 0x03
EV_KEY = 0x01; EV_SYN = 0x00; SYN_REPORT = 0
BTN_TL = 0x136; BTN_TR = 0x137

fd = os.open('/dev/uinput', os.O_RDWR)
fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
fcntl.ioctl(fd, UI_SET_EVBIT, EV_SYN)
fcntl.ioctl(fd, UI_SET_KEYBIT, BTN_TL)
fcntl.ioctl(fd, UI_SET_KEYBIT, BTN_TR)
fcntl.ioctl(fd, UI_SET_KEYBIT, 0x130)  # BTN_GAMEPAD

name = b"Crystal LR Bridge\x00".ljust(80, b'\x00')
iid = struct.pack('4H', BUS_USB, 0x057e, 0x2009, 0x0001)
user_dev = name + iid + struct.pack('I', 0) + b'\x00' * 1024
os.write(fd, user_dev)
fcntl.ioctl(fd, UI_DEV_CREATE)

# Send L+R
def emit(e, c, v):
    t = time.time()
    os.write(fd, struct.pack('llHHI', int(t), int((t-int(t))*1e6), e, c, v))

emit(EV_KEY, BTN_TL, 1); emit(EV_KEY, BTN_TR, 1); emit(EV_SYN, SYN_REPORT, 0)
time.sleep(0.2)
emit(EV_KEY, BTN_TR, 0); emit(EV_KEY, BTN_TL, 0); emit(EV_SYN, SYN_REPORT, 0)

time.sleep(0.5)
fcntl.ioctl(fd, UI_DEV_DESTROY)
os.close(fd)
print("L+R sent via Crystal LR Bridge!")