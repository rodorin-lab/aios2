import os, time, subprocess

def capture_live_clip(output_path, seconds=2, fps=5):
    frames = seconds * fps
    delay = 1.0 / fps
    os.makedirs("/tmp/axi_frames", exist_ok=True)
    
    print(f"Capturing {seconds}s clip at {fps}fps...")
    for i in range(frames):
        img_path = f"/tmp/axi_frames/frame_{i:03d}.jpg"
        # Wayland画面を連射！
        subprocess.run(["grim", "-o", "DP-1", "-t", "jpeg", "-q", "40", "-s", "0.5", img_path])
        time.sleep(delay)
    
    # ffmpegで動画に固める
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps), "-i", "/tmp/axi_frames/frame_%03d.jpg",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", output_path
    ], capture_output=True)
    
    # 掃除
    subprocess.run(["rm", "-rf", "/tmp/axi_frames"])

if __name__ == "__main__":
    capture_live_clip("/tmp/axi_live_stream.mp4")
    print("✓ Clip created: /tmp/axi_live_stream.mp4")
