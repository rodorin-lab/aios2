# GUARDIX OS (AIOS) 完全オリジナルデスクトップ環境 設計書
## 調査日: 2026-05-19 | 調査者: Hermes Agent (Subagent)

---

## 目次

1. [現状分析と前提](#1-現状分析と前提)
2. [最小構成アーキテクチャ](#2-最小構成アーキテクチャ)
3. [6つの技術課題の徹底調査](#3-6つの技術課題の徹底調査)
   - 3.1 Tauriアプリをデスクトップシェルとして起動する方法
   - 3.2 WebView内ターミナルエミュレータの完全実装
   - 3.3 WebView内ブラウザの完全実装
   - 3.4 Tauri複数ウィンドウ管理
   - 3.5 ログインマネージャからの直接起動
   - 3.6 完全オリジナルデスクトップの最小構成
4. [実装ロードマップ](#4-実装ロードマップ)
5. [参考リソース](#5-参考リソース)

---

## 1. 現状分析と前提

### 現在の環境

| 項目 | 内容 |
|------|------|
| OS | Gentoo Linux 2.18 (カーネル 6.18.18) |
| セッションタイプ | Wayland |
| ディスプレイマネージャ | SDDM |
| 使用DE | Hyprland + 一部KDE |
| Rust | 1.93.1 |
| wayland-server | あり (pkg-config 確認) |
| Tauri | v2 (guardix-terminal) |
| 既存プロダクト | guardix-terminal (React 19 + Three.js + xterm.js) |

### 既存GUARDIXのアーキテクチャ

guardix-terminal は現在 **Tauri 2 アプリ内** で以下を実現済み:

- Rust バックエンド (`lib.rs`) に portable-pty を使った擬似端末
- xterm.js + fit-addon による WebView内ターミナル
- Three.js による 3D ワールド表示 (F1-F5 ゲームモード)
- Crystal Hub / Agent Room との連携
- 音声制御 (faster-whisper)
- GxBrowser (iframe方式の簡易ブラウザUI)
- CyberCompanion (AIキャラクター)
- CVE Necropolis (モンスター管理)

**問題点**: 現在は Hyprland 上で動作。GUARDIX が独立DEになるには、Hyprland を排除し、GUARDIX自身が Wayland クライアント兼シェルになる必要がある。

---

## 2. 最小構成アーキテクチャ

```
┌─────────────────────────────────────────────────────┐
│                    SDDM / greetd                     │
│           (ログインマネージャ、ユーザー認証)           │
└────────────────┬────────────────────────────────────┘
                 │ 起動
                 ▼
┌─────────────────────────────────────────────────────┐
│               Wayland Compositor Layer               │
│  ┌──────────────────────────────────────────────┐   │
│  │  smithay (Rust) または KWin Embedded           │   │
│  │  → 画面出力、入力デバイス、ウィンドウ管理      │   │
│  └──────────────────────────────────────────────┘   │
└────────────────┬────────────────────────────────────┘
                 │ 内部連携 (IPC / RPC)
                 ▼
┌─────────────────────────────────────────────────────┐
│               GUARDIX Core (Tauri 2)                 │
│  ┌──────────────────┐  ┌────────────────────────┐   │
│  │  Rust Backend    │  │  React Frontend         │   │
│  │  (lib.rs)        │  │  (WebView)              │   │
│  │                  │  │                         │   │
│  │  - portable-pty  │  │  - xterm.js ターミナル  │   │
│  │  - ウィンドウ管理│  │  - Three.js 3D ワールド │   │
│  │  - Crystal Hub   │  │  - Hermes Chat UI       │   │
│  │  - Agent Room    │  │  - GxBrowser UI         │   │
│  │  - 音声処理      │  │  - 各ゲームモードUI     │   │
│  │  - ファイル管理  │  │  - クリスタル表示       │   │
│  └──────────────────┘  └────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

### 3つのアプローチ (トレードオフ)

| アプローチ | 難度 | 完成度 | 自由度 | 説明 |
|-----------|------|--------|--------|------|
| **A. ハイブリッド** | ★★☆ | ★★★ | ★★☆ | smithay/Rust でWaylandコンポジタを書き、その上でTauriアプリを起動。Tauri側でUIシェルを提供 |
| **B. KWin埋め込み** | ★☆☆ | ★★★ | ★★☆ | KWinのWindowManagementAPIを使い、KWinをコンポジタとしたままTauriがシェルを担当 |
| **C. フルスクラッチ** | ★★★ | ★☆☆ | ★★★ | Tauri+Rust+smithayでウィンドウマネージャ機能まで完全自作。最も自由だが最も時間がかかる |

**推奨: アプローチA (ハイブリッド)** を第1フェーズとし、徐々にCに移行。

---

## 3. 6つの技術課題の徹底調査

### 3.1 Tauriアプリを「デスクトップシェル」として使う方法

#### 3.1.1 SDDMでTauriアプリを直接起動

**原理**: SDDMは `.desktop` ファイルに従ってセッション起動コマンドを実行する。
`/usr/share/wayland-sessions/guardix.desktop` を作成し、起動スクリプトに `Hyprland` の代わりにTauriアプリを指定する。

**必要なファイル:**

1. **`/usr/share/wayland-sessions/guardix.desktop`**
```ini
[Desktop Entry]
Name=GUARDIX OS
Comment=Original Desktop Environment by Rodorin
Exec=/usr/local/bin/start-guardix
Type=Application
DesktopNames=GUARDIX
```

2. **`/usr/local/bin/start-guardix`** (起動スクリプト)
```bash
#!/usr/bin/env bash
# GUARDIX OS Launcher
# Phase 1: Start minimal Wayland compositor
# Phase 2: Launch Tauri app as the shell

export XDG_SESSION_DESKTOP=guardix
export XDG_CURRENT_DESKTOP=GUARDIX
export GDK_BACKEND=wayland
export CLUTTER_BACKEND=wayland
export QT_QPA_PLATFORM=wayland

# Option A: Compositor-less mode (Tauri's WebView handles display directly via DRM/KMS)
# This only works if GUARDIX is the sole visible app and there's no other window management needed

# Option B: Start a lightweight compositor
if command -v kwin_wayland &>/dev/null; then
    # KWin in standalone mode: just provide compositor, no shell
    kwin_wayland --standalone --no-lockscreen &
    KWIN_PID=$!
    sleep 1
elif command -v Hyprland &>/dev/null; then
    # Minimal Hyprland config for GUARDIX
    Hyprland &
    sleep 1
fi

# Launch GUARDIX Tauri app
exec /home/rodorin/AIOS2/guardix-terminal/src-tauri/target/release/guardix-terminal
```

#### 3.1.2 greetd で Tauri を起動

greetdはよりシンプルなログインマネージャ。`/etc/greetd/config.toml`:

```toml
[terminal]
vt = 1

[default_session]
command = "/usr/local/bin/start-guardix"
user = "rodorin"
```

**メリット**: SDDMより軽量、Waylandネイティブ、設定が簡単
**デメリット**: ユーザー選択/パスワードUIを別途用意する必要あり (agreeterm など)

#### 3.1.3 キーポイント

- **TauriはWaylandクライアントとして動作可能**: Tauri 2 の WebView は WebKitGTK を使用。Wayland上ではネイティブWaylandウィンドウとして表示される
- **`.xinitrc` は使わない**: 現在はWayland環境。`.xinitrc` はX11専用
- **環境変数の設定が重要**: `GDK_BACKEND=wayland`, `WAYLAND_DISPLAY=wayland-0` など

---

### 3.2 WebView内ターミナルエミュレータの完全実装

#### 現状の実装 (guardix-terminal)

既に **xterm.js v5.5 + @xterm/addon-fit v0.10** で動作している。
Rust側の `portable-pty` が擬似端末を提供し、TauriコマンドでWebViewと通信。

```
┌──────────────────────────┐
│  React UI (WebView)      │
│  ┌────────────────────┐  │
│  │  xterm.js Terminal │  │
│  │  + FitAddon        │  │
│  └─────────┬──────────┘  │
│            │ Tauri IPC   │
└────────────┼─────────────┘
             │
┌────────────┼─────────────┐
│  Rust (lib.rs)           │
│  ┌────────────────────┐  │
│  │  portable-pty (Pty)│  │
│  │  → spawn(fish/bash)│  │
│  │  → spawn thread    │  │
│  │  → emit to WebView │  │
│  └────────────────────┘  │
└──────────────────────────┘
```

#### 改良ポイント

**a) 現在の課題**
- `terminal_resize` コマンドが実質何もしない (ダミー)
- ターミナルサイズがブラウザリサイズに追従するが、PTY側のサイズ通知が不完全
- フルスクリーン対応がない

**b) フルスクリーン対応**
```typescript
// React側でフルスクリーン制御
const handleFullscreen = async () => {
  if (!document.fullscreenElement) {
    await terminalHostRef.current?.requestFullscreen();
    fitAddon.fit();
  } else {
    await document.exitFullscreen();
  }
};
```

**c) PTY resize の修正**
```rust
// lib.rs の terminal_resize を本実装に
#[tauri::command]
fn terminal_resize(
    state: tauri::State<'_, TerminalState>,
    rows: u16,
    cols: u16,
) -> Result<(), String> {
    let mut guard = state.inner.lock().map_err(|e| e.to_string())?;
    if let Some(session) = guard.as_mut() {
        session.writer.resize(PtySize {
            rows,
            cols,
            pixel_width: 0,
            pixel_height: 0,
        }).map_err(|e| e.to_string())?;
    }
    Ok(())
}
```

**d) マルチタブ対応**
```typescript
// 複数ターミナルインスタンス管理
interface TabData {
  id: string;
  title: string;
  terminal: Terminal;
  fitAddon: FitAddon;
}

const [tabs, setTabs] = useState<TabData[]>([]);
const [activeTab, setActiveTab] = useState<string | null>(null);

const createTab = async () => {
  const term = new Terminal({...});
  const fit = new FitAddon();
  term.loadAddon(fit);
  await invoke('terminal_start'); // Rustで新規PTY
  setTabs(prev => [...prev, { id: crypto.randomUUID(), title: 'shell', terminal: term, fitAddon: fit }]);
};
```

**e) 代替: hterm (ChromeOSのターミナル)**
- hterm (chromium) はより高速で本格的なターミナルエミュレータ
- ただし依存が大きく、xterm.jsで十分実用可能

**結論**: xterm.js + portable-pty の現在の構成に、フルスクリーンとマルチタブを追加すれば完全に実用可能。

---

### 3.3 WebView内ブラウザの完全実装

#### 現状 (GxBrowser.tsx)

現在の GxBrowser は **iframe を使っていない**。URLが入力されると `tauri_plugin_opener` で外部ブラウザを開き、代わりに「URL opened externally」というUIを表示する。つまり、**現在iframeは使われていない**。

#### iframe方式の限界

**調査結果**: Tauri 2のWebView (WebKitGTK) では iframe による外部サイトの埋め込みに**重大な制限**がある:

1. **CSP (Content Security Policy)**: TauriのデフォルトCSPがiframeを制限。CSPを `null` にすれば緩和できるがセキュリティリスク
2. **X-Frame-Options**: Google, YouTube, Twitter/X など主要サイトは `X-Frame-Options: DENY` または `SAMEORIGIN` を設定しており、iframe内表示を拒否
3. **SameSite Cookies**: 多くのサイトがSameSite制限によりiframe内で認証不可
4. **CORS/Frame Ancestors**: 最新のCSP仕様では `frame-ancestors` ディレクティブで拒否

**実証**: 以下はiframeで埋め込めない:
- `https://google.com` → X-Frame-Options: SAMEORIGIN
- `https://youtube.com` → X-Frame-Options: SAMEORIGIN
- `https://github.com` → frame-ancestors 'self'
- `https://twitter.com/x.com` → frame-ancestors 'self' など

#### 代替案 (評価)

| 代替案 | 難度 | 完成度 | 説明 |
|-------|------|--------|------|
| **1. Tauri Multiwebview** | ★★☆ | ★★★★ | Tauri 2の `WebviewWindow` APIで独立したWebViewウィンドウを開く。別プロセスのブラウザのように振る舞う |
| **2. WebKitGTK embedded** | ★★★ | ★★★ | Rustの `webkit2gtk` クレートでWebViewを直接制御。Tauriと統合 |
| **3. Firefox/XULRunner** | ★★★★ | ★★★★ | Firefoxを `-app` モードでGUARDIXのコンポーネントとして埋め込み |
| **4. Electron-like approach** | ★★★ | ★★★ | Tauriの代わりにElectronを使い、BrowserView APIで別ウィンドウのWebコンテンツを管理 |
| **5. 外部ブラウザ起動 (現状維持)** | ★☆☆ | ★★★ | 現状の `tauri_plugin_opener` + 外部ブラウザでOK。GUARDIX側はURL管理と履歴のみ担当 |

**推奨: ハイブリッド戦略**

- **基本的なWeb閲覧**: 現状の外部ブラウザ起動方式を維持
- **GUARDIX内蔵ミニブラウザ**: `WebviewWindow` APIでGTKポップアップウィンドウを開く。これにより、X-Frame-Optionsの制限を回避
- **セキュリティツール**: Hack Mode / Recon Dive はURL分析を外部ブラウザに任せつつ、GUARDIX側でメタデータ管理

```typescript
// Tauri 2 の WebviewWindow API で独立ブラウザウィンドウ
import { WebviewWindow } from '@tauri-apps/api/webviewWindow';

const openInGuardixBrowser = async (url: string) => {
  const label = `browser-${Date.now()}`;
  const webview = new WebviewWindow(label, {
    url: `https://web.telegram.org`, // 直接URLは開けない、GUARDIXのラッパーが必要
    title: `GUARDIX Browser`,
    width: 1024,
    height: 768,
    center: true,
  });
  
  // ウィンドウが作成されたら、中身をGUARDIXブラウザUIで埋める
  webview.once('tauri://created', () => {
    // GUARDIXのブラウザコンポーネントをロード
    // 実際にはGUARDIXのブラウザラッパーURLを開く
  });
};
```

**ただし**: セキュリティ制限は回避できない。WebView内に任意のWebサイトを「完全なブラウザとして」表示することは、Tauriのアーキテクチャ上想定されていない。

**究極の解決策**: GUARDIXが**自身のコンポジタを実装**している場合、埋め込みウィンドウとして外部の本物のブラウザ (Firefox, Chromium) をGUARDIXのウィンドウとして表示できる (後述 3.4)。

---

### 3.4 Tauriの複数ウィンドウ管理

#### 3.4.1 Tauri 2 の WebviewWindow API

Tauri 2 では複数ウィンドウの作成が標準サポート:

```typescript
import { WebviewWindow } from '@tauri-apps/api/webviewWindow';

// 新しいウィンドウを作成
const window = new WebviewWindow('terminal-window', {
  url: '/terminal',  // React Router でルーティング
  title: 'GUARDIX Terminal',
  width: 800,
  height: 600,
  decorations: false, // 枠なし → GUARDIX独自のウィンドウデコレーション
  transparent: true,
  center: true,
});

// 全ウィンドウ取得
const allWindows = await WebviewWindow.getAll();

// 特定ウィンドウにイベント送信
const mainWindow = await WebviewWindow.getByLabel('main');
await mainWindow.emit('custom-event', { data: 'hello' });

// ウィンドウを閉じる
await window.close();
```

#### 3.4.2 GUARDIX独自のウィンドウマネージャ (React側で実装)

Hyprlandの代わりにGUARDIXがウィンドウ管理を行う:

```typescript
// WindowManager.tsx — React版ウィンドウマネージャ
interface ManagedWindow {
  id: string;
  label: string;
  title: string;
  appType: 'terminal' | 'browser' | 'settings' | 'crystal' | 'external';
  position: { x: number; y: number };
  size: { width: number; height: number };
  minimized: boolean;
  focused: boolean;
}

const WindowManager: React.FC = () => {
  const [windows, setWindows] = useState<ManagedWindow[]>([]);
  
  // WebviewWindow API で実際のOSウィンドウを管理
  const openWindow = async (type: string) => {
    const label = `guardix-${type}-${Date.now()}`;
    try {
      const wv = new WebviewWindow(label, {
        url: `/${type}`,       // React Router のルート
        decorations: false,     // 枠なし → GUARDIXがデコレーション
        transparent: true,
        width: 900,
        height: 600,
      });
      
      setWindows(prev => [...prev, {
        id: label,
        label,
        title: type.toUpperCase(),
        appType: type as any,
        position: { x: 100, y: 100 },
        size: { width: 900, height: 600 },
        minimized: false,
        focused: true,
      }]);
    } catch (e) {
      // Fallback: 外部アプリを起動
      console.error('Cannot open Tauri window:', e);
    }
  };
  
  return (
    <div className="guardix-window-manager">
      {/* タスクバー */}
      <TaskBar windows={windows} onFocus={...} />
      {/* Window切り替えはTauriのネイティブウィンドウが担当 */}
    </div>
  );
};
```

#### 3.4.3 外部アプリをGUARDIXウィンドウとして埋め込む

**これはWaylandコンポジタレベルの実装が必要**。以下の2つの方法がある:

**方法1: サブコンポジタ (subcompositor)**
Waylandの `wl_subcompositor` プロトコルを使い、外部アプリのサーフェスをGUARDIXのサーフェス内に埋め込む。

```rust
// Rust + smithay で実装
use smithay::wayland::shell::wlr_layer::WlrLayerShell;
use smithay::reexports::wayland_server::protocol::wl_subcompositor::WlSubcompositor;

// GUARDIXのサーフェス上にFirefoxのサーフェスをサブサーフェスとして配置
// → これによりFirefoxがGUARDIXの「中にある」ように見える
```

**方法2: XWayland / XEmbed**
X11アプリであれば、XEmbed プロトコルで埋め込める。
Waylandでは `zwp_foreign_toplevel_manager_v1` プロトコルを使って外部ウィンドウの取得/管理が可能。

```rust
// 外部ウィンドウの管理
// 1. KWin の WindowManagement API を使う
// 2. または smithay の foreign-toplevel-listener で外部アプリのウィンドウをリストアップ
// 3. zwlr_foreign_toplevel_handle_v1 で位置/サイズを制御
```

**方法3: Tauri Shell (最も実用的)**
外部アプリケーションをTauriのRustバックエンドから直接管理し、GUARDIXのタスクバーに表示:

```rust
#[tauri::command]
async fn launch_external_app(app: AppHandle, path: String) -> Result<ManagedApp, String> {
    // 外部アプリを起動
    let child = std::process::Command::new(&path)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| e.to_string())?;
    
    // アプリの管理情報を返す
    Ok(ManagedApp {
        pid: child.id(),
        name: path.split('/').last().unwrap_or(&path).to_string(),
        executable: path,
    })
}

#[tauri::command]
async fn focus_app_window(app: AppHandle, pid: u32) -> Result<(), String> {
    // wlr-foreign-toplevel を使って外部ウィンドウをフォーカス
    // または単に xdg-open / wmctrl 等の外部ツールを呼ぶ
    Ok(())
}
```

---

### 3.5 ログインマネージャから直接Tauriアプリを起動する設定

#### 3.5.1 SDDMでの設定

**ステップ1: `.desktop` ファイル作成**
```bash
sudo tee /usr/share/wayland-sessions/guardix.desktop > /dev/null <<'EOF'
[Desktop Entry]
Name=GUARDIX OS
Comment=GUARDIX Guardian × Galaxy × Infinity
Exec=/usr/local/bin/start-guardix
Type=Application
DesktopNames=GUARDIX
EOF
```

**ステップ2: 起動スクリプト作成**
```bash
sudo tee /usr/local/bin/start-guardix > /dev/null <<'EOF'
#!/usr/bin/env bash
# GUARDIX OS Launcher
export XDG_SESSION_DESKTOP=guardix
export XDG_CURRENT_DESKTOP=GUARDIX
export GDK_BACKEND=wayland
export WAYLAND_DISPLAY=wayland-0

# Wait for Wayland socket
for i in $(seq 1 10); do
    [ -e "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ] && break
    sleep 0.5
done

# Launch GUARDIX
exec /home/rodorin/AIOS2/guardix-terminal/src-tauri/target/release/guardix-terminal
EOF
sudo chmod +x /usr/local/bin/start-guardix
```

**ステップ3: SDDMに認識させる**
SDDMは `/usr/share/wayland-sessions/` を自動スキャンする。既存のHyprlandと並んでGUARDIXが選択可能になる。

#### 3.5.2 greetd での設定

```bash
# greetd のインストールと設定
sudo emerge --ask greetd  # Gentoo
# または
sudo apt install greetd   # Debian/Ubuntu

sudo tee /etc/greetd/config.toml > /dev/null <<'EOF'
[terminal]
vt = 1

[default_session]
command = "/usr/local/bin/start-guardix"
user = "rodorin"
EOF

# greetdを有効化
sudo systemctl enable greetd --now
```

**注意**: SDDMからgreetdへの切り替えは、デスクトップ選択UIがなくなることを意味する。自動ログインで十分ならgreetdが最適。

#### 3.5.3 自動ログイン設定

**SDDM**: `/etc/sddm.conf.d/autologin.conf`
```ini
[Autologin]
User=rodorin
Session=guardix.desktop
```

**greetd**: 上記の `config.toml` の `user` に `rodorin` を指定 (既に設定済み)

---

### 3.6 完全オリジナルデスクトップの最小構成

#### 絶対に必要なもの

| コンポーネント | GUARDIX内蔵 | 外部依存 | 実現方法 |
|--------------|------------|---------|----------|
| **画面表示** | Rust + smithay | DRM/KMS (Linuxカーネル) | smithayの `drm` または `backend/egl` で直接画面出力 |
| **キーボード入力** | Rust + wayland-server | libinput (Linuxカーネル) | smithayの `input` モジュールでlibinputイベントを処理 |
| **マウス入力** | Rust + wayland-server | libinput | 同上、ポインタイベントとしてハンドリング |
| **ウィンドウ管理** | Rust + smithay または React | なし (自作) | smithayの `shell` (xdg-shell/layer-shell) でウィンドウ管理。またはReact側でTauriのWebviewWindowを管理 |
| **ターミナル** | xterm.js + portable-pty | シェル (fish/bash) | 既に実装済み |
| **ブラウザ** | 外部ブラウザ起動 | Firefox/Chromium | `tauri_plugin_opener` で起動。将来的にembed |
| **ファイル管理** | Rust + std::fs | なし | Tauriコマンドで実装可能 |

#### Tauri + Rust でカバーできるか？ → 結論: できる

**Yes, ただし:**

1. **画面出力**: Tauri自体はWebViewをWebKitGTKに任せるため、画面出力はGTK/WebKitに依存。**「Tauriだけで」画面出力するには、WaylandコンポジタをRustで書き、そのクライアントとしてTauriを起動する2層構造が必要**

2. **キーボード/マウス**: TauriのWebView内ではReactのキーイベントで処理可能。システム全体のインプットはWaylandコンポジタレベルでlibinputから取得

3. **ウィンドウ管理**: Tauri 2の `WebviewWindow` APIで複数ウィンドウを開ける。ただし、これはOSのネイティブウィンドウとして開くため、GUARDIX独自の装飾は `decorations: false` + Reactでカスタム描画

#### 最小実装の3ステップ

**Phase 0 (現在): Tauriアプリとして動作 → Hyprland上で起動**
→ すでに実現済み

**Phase 1: SDDM/greetdからの直接起動**
1. 起動スクリプト作成 (3.5節)
2. `.desktop` ファイル作成
3. コンポジタとしてKWinをバックグラウンド起動 → その上でTauri

**Phase 2: 独自Waylandコンポジタ (smithay) の実装**
1. `cargo add smithay` で依存追加
2. 最小のWaylandコンポジタを作成:
   - `Anvil` (smithay付属のサンプル) をベース
   - DRM/KMSでの画面出力
   - libinputでの入力処理
   - xdg-shellでのウィンドウ管理
   - wlr-layer-shellでの通知領域/タスクバー
3. コンポジタが起動したら内部でTauriアプリを子プロセスとして起動

**Phase 3: 完全統合**
1. GUARDIXがコンポジタとTauriの両方を兼ねる
2. 外部アプリ (Firefox, Steam等) をGUARDIXのコンポジタが管理
3. GUIでのウィンドウ切り替え、タスクバー、システムトレイ実装

---

## 4. 実装ロードマップ

### マイルストーン1: 即日対応 (1-2日)
- [ ] `/usr/share/wayland-sessions/guardix.desktop` を作成
- [ ] 起動スクリプト `/usr/local/bin/start-guardix` を作成
- [ ] KWinをスタンドアロンコンポジタとして起動する試験
- [ ] TauriアプリをSDDMのセッション選択肢として追加
- [ ] Hyprland不要でGUARDIXが直接起動できることの確認

### マイルストーン2: ターミナル強化 (1週間)
- [ ] `terminal_resize` のPTYサイズ通知を本実装
- [ ] フルスクリーン対応 (Fullscreen API)
- [ ] マルチタブ対応
- [ ] ドラッグ&ドロップでファイルパス送信
- [ ] Ctrl+Click でURLを開く

### マイルストーン3: ブラウザ改良 (1-2週間)
- [ ] WebviewWindow API で独立ブラウザウィンドウ
- [ ] ブックマーク管理
- [ ] ダウンロード管理 (Tauriのdownloadプラグイン)
- [ ] セキュリティ分析ツール統合

### マイルストーン4: コンポジタ開発 (2-4週間)
- [ ] smithay ベースの最小Waylandコンポジタ (`guardix-compositor`)
- [ ] DRM/KMS出力 + libinput入力
- [ ] xdg-shell による外部アプリのウィンドウ管理
- [ ] GUARDIXのTauriアプリをコンポジタ上の「最初のクライアント」として起動
- [ ] コンポジタ内で外部アプリ(Firefox等)のウィンドウをGUARDIXのUIで装飾

### マイルストーン5: 完全統合 (1ヶ月+)
- [ ] コンポジタ + Tauri の完全統合バイナリ
- [ ] システムトレイ
- [ ] 通知管理 (mpris, notifications)
- [ ] スクリーンキャプチャ/録画
- [ ] greetdへの完全移行

---

## 5. 参考リソース

### Tauri関連
- [Tauri 2 WebviewWindow API](https://v2.tauri.app/reference/api/js/webviewwindow/)
- [Tauri 2 Window API](https://v2.tauri.app/reference/api/js/window/)
- [Tauri 2 Multiple Webview Windows](https://v2.tauri.app/develop/windows/)
- [tauri_plugin_opener](https://crates.io/crates/tauri-plugin-opener)

### Waylandコンポジタ関連
- [smithay](https://github.com/Smithay/smithay) - RustでWaylandコンポジタを書くためのライブラリ
- [smithay-anvil](https://github.com/Smithay/smithay/tree/master/anvil) - smithay付属のサンプルコンポジタ
- [Wayland Book](https://wayland-book.com/) - Waylandプロトコル解説
- [wlr-foreign-toplevel-management](https://wayland.app/protocols/wlr-foreign-toplevel-management-unstable-v1) - 外部ウィンドウ管理プロトコル
- [wlr-layer-shell](https://wayland.app/protocols/wlr-layer-shell-unstable-v1) - レイヤーシェル（タスクバー、通知）

### 参考実装
- [COSMIC (Pop!_OS Rust DE)](https://github.com/pop-os/cosmic-epoch) - System76のRust製DE。smithayベース
- [KWin (KDE)](https://invent.kde.org/plasma/kwin) - KDEのWaylandコンポジタ。埋め込み可能
- [Cage](https://github.com/cage-kiosk/cage) - KioskモードWaylandコンポジタ。単一アプリだけを表示
- [Wayfire](https://github.com/WayfireWM/wayfire) - プラグイン可能なWaylandコンポジタ

### ターミナル関連
- [xterm.js](https://xtermjs.org/) - Webベースターミナルエミュレータ
- [portable-pty](https://crates.io/crates/portable_pty) - Rust製クロスプラットフォームPTY
- [hterm](https://chromium.googlesource.com/apps/libapps/+/master/hterm/) - ChromeOSターミナル。xterm.jsの高度な代替

### システム設定
- [SDDM Wayland Sessions](https://wiki.archlinux.org/title/SDDM#Wayland) - Arch Wiki
- [greetd](https://man.archlinux.org/man/greetd.8.en) - 最小ログインマネージャ
- [systemd-logind](https://www.freedesktop.org/wiki/Software/systemd/logind/) - セッション管理

---

## 付録: 技術的な決定事項

### A. Tauri アプリが Wayland コンポジタを兼ねる設計 (最終形)

```rust
// guardix-compositor/src/main.rs (Phase 4の目標)
use smithay::{
    backend::{
        drm::{DrmDevice, DrmEvent},
        egl::EGLDisplay,
        input::InputBackend,
        libinput::{LibinputInputBackend, LibinputSessionInterface},
        session::{auto::AutoSession, Session, SessionObserver},
    },
    delegate_compositor, delegate_data_device, delegate_layer_shell,
    delegate_output, delegate_seat, delegate_shm, delegate_xdg_shell,
    output::{Mode, Output},
    reexports::wayland_server::{
        protocol::{wl_seat::WlSeat, wl_surface::WlSurface},
        Display, Client,
    },
    shell::{
        wlr_layer::{Layer, LayerSurface},
        xdg::XdgShellHandler,
    },
    utils::{Logical, Point, Rectangle},
    wayland::{
        compositor::{CompositorHandler, CompositorToken},
        data_device::DataDeviceHandler,
        output::OutputHandler,
        seat::{SeatHandler, SeatState},
        shell::xdg::XdgRequest,
        shm::ShmHandler,
    },
    wayland::compositor::CompositorToken as _,
};

fn main() {
    // 1. smithay で Wayland コンポジタを初期化
    // 2. GUARDIX Tauri アプリを最初のクライアントとして spawn
    // 3. GUARDIX は WebView 内でシェルUIを提供
    // 4. 外部アプリ (Firefox, Steam, etc) は smithay がウィンドウ管理
    // 5. GUARDIX は TaskBar/WindowSwitcher を表示
}
```

### B. 推奨技術スタック (最終形)

| レイヤー | 技術 | 理由 |
|---------|------|------|
| コンポジタ | smithay 0.7 | Rustネイティブ、Waylandに完全準拠、COSMICも採用 |
| ウィンドウ管理 | smithay xdg-shell + GUARDIX React UI | 外部アプリのウィンドウ管理 |
| 画面出力 | DRM/KMS (smithay) | NVIDIA/AMD/Intelすべて対応、最低レイテンシ |
| 入力 | libinput (smithay) | キーボード/マウス/タッチパッド |
| アプリケーション | Tauri 2 (Rust + React) | WebViewベースの高速なUI |
| ターミナル | xterm.js + portable-pty | 既存実装を流用 |
| ブラウジング | Firefox/Chromium外部起動 + Tauri opener | 現実的な解決策 |
| AIコア | Hermes Agent | GUARDIXの中核AI |

### C. リスクと対策

| リスク | 確率 | 対策 |
|-------|------|------|
| Wayland Compositor開発が複雑すぎる | 高 | Phase 1はKWin埋め込みで回避。smithayは徐々に |
| TauriのWebView制限 (iframe等) | 中 | 外部ブラウザ起動で回避。WebviewWindowは補助的に |
| NVIDIA GPU非互換 | 低 | smithayはEGL経由で動作。DRMもカバー |
| Gentooでのパッケージ不足 | 中 | portageでカバーできないものはcargo install |
| バッテリー効率/パフォーマンス | 中 | smithayは軽量。TauriはWebViewのメモリ使用に注意 |
