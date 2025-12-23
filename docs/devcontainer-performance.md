# DevContainer パフォーマンス最適化ガイド

DevContainer使用時のパフォーマンス問題と解決策について説明します。

## 概要

DevContainerはDocker上で動作するため、ホスト環境によってはパフォーマンスが低下する場合があります。
特に**Windows環境**では、ファイル配置場所によって大きな速度差が生じます。

---

## Windows環境での最適化（重要）

### 問題

WindowsでDevContainerを使用する際、プロジェクトファイルの配置場所によって**3〜10倍の速度差**が発生します。

| ファイル配置場所 | パフォーマンス | 理由 |
|-----------------|---------------|------|
| `C:\Users\...`（Windows側） | **遅い** | Windows ↔ WSL2 間の9Pファイルシステムブリッジのオーバーヘッド |
| `\\wsl$\Ubuntu\home\...`（WSL2内） | **速い** | ネイティブLinux I/O |

### なぜ遅いのか（技術的背景）

#### WSL2のアーキテクチャ

```
┌─────────────────────────────────────────────────────────────┐
│ Windows ホスト                                               │
│  ┌──────────────────┐     ┌──────────────────────────────┐ │
│  │ Windows Files    │     │ WSL2 (軽量VM)                 │ │
│  │ C:\Users\...     │     │  ┌────────────────────────┐  │ │
│  │                  │◄───►│  │ 9P Protocol Server     │  │ │
│  │ NTFS             │ 9P  │  └────────────────────────┘  │ │
│  │                  │     │  ┌────────────────────────┐  │ │
│  └──────────────────┘     │  │ Linux Files            │  │ │
│                           │  │ /home/user/...         │  │ │
│                           │  │ ext4 (ネイティブ)       │  │ │
│                           │  └────────────────────────┘  │ │
│                           └──────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

#### 9Pプロトコルとは

WSL2はHyper-V上で動作する**本物のLinuxカーネル**を実行しています。
WindowsファイルシステムとLinux間を橋渡しするために**9Pプロトコル**（Plan 9由来のネットワークファイルシステムプロトコル）が使用されます。

#### なぜ9Pが遅いのか

| 操作 | ネイティブext4 | 9P経由（Windows側） | 原因 |
|------|---------------|-------------------|------|
| ファイル読み込み | 高速 | **遅い** | VM境界を越えるネットワーク的なオーバーヘッド |
| メタデータ取得（stat） | 高速 | **非常に遅い** | 1ファイルごとにプロトコル往復が発生 |
| ディレクトリ走査 | 高速 | **非常に遅い** | 大量のメタデータ取得が必要 |
| ファイルロック | 高速 | **遅い** | Windows/Linux間のロックセマンティクス変換 |

#### Python/Node.jsで特に影響が大きい理由

```
Pythonの import 文実行時:
1. sys.path の各ディレクトリを走査
2. 各ディレクトリで __init__.py の存在確認 (stat)
3. モジュールファイルの読み込み
4. .pyc キャッシュの確認/作成

→ 1回のimportで数十〜数百回のファイルI/Oが発生
→ 9P経由だと各I/Oにオーバーヘッドが乗算される
```

同様に `pip install` や `npm install` も大量のファイル操作を行うため、顕著に遅くなります。

#### 解決策がなぜ効くのか

プロジェクトをWSL2内（`/home/user/...`）に配置すると:

- ファイルは **ext4ファイルシステム**上に存在
- 9Pプロトコルを経由しない **ネイティブLinux I/O**
- DevContainerもWSL2内のDockerで動作するため、同一環境内で完結

```
【遅いパターン】
DevContainer → Docker → WSL2 → 9P → Windows NTFS
                                 ↑ ボトルネック

【速いパターン】
DevContainer → Docker → WSL2 → ext4 (ネイティブ)
                         ↑ 直接アクセス
```

### 症状

- DevContainer内でのPython実行が遅い
- ファイル保存・読み込みに時間がかかる
- `pip install` や `npm install` が異常に遅い
- VS Codeの補完やLintが遅延する

### 解決策: プロジェクトをWSL2内に配置

#### 1. WSL2ディストリビューションのインストール（未インストールの場合）

```powershell
# PowerShell（管理者権限）で実行
wsl --install -d Ubuntu
```

#### 2. Docker Desktop のWSL2統合を有効化

1. **Docker Desktop** を開く
2. **Settings** → **Resources** → **WSL Integration**
3. 以下を設定:
   - ☑ Enable integration with my default WSL distro
   - ☑ Ubuntu（トグルをON）
4. **Apply & Restart** をクリック

#### 3. プロジェクトをWSL2内に配置

```bash
# Ubuntuターミナルで実行
cd ~
mkdir -p projects
cd projects

# リポジトリをクローン
git clone <repository-url>
cd <project-folder>

# VS Codeで開く
code .
```

#### 4. DevContainerを開く

VS Codeで `Ctrl+Shift+P` → `Dev Containers: Reopen in Container`

### 確認方法

DevContainer内で以下を実行し、パスを確認:

```bash
pwd
```

- `/mnt/c/...` → **遅いパターン**（Windows側にファイルがある）
- `/workspaces/...` または `/home/...` → **速いパターン**（WSL2内にある）

### エクスプローラーでの見え方

| パス | 用途 |
|------|------|
| `\\wsl$\docker-desktop` | Docker内部用（**使用しない**） |
| `\\wsl$\docker-desktop-data` | Dockerデータ用（**使用しない**） |
| `\\wsl$\Ubuntu\home\<user>\` | **プロジェクト配置場所** |

### Docker が見つからないエラーの対処

WSL2内からDockerが見つからない場合:

1. Docker Desktop が起動しているか確認
2. **Settings** → **Resources** → **WSL Integration** で Ubuntu が有効か確認
3. WSL を再起動:
   ```powershell
   wsl --shutdown
   ```
4. 再度 Ubuntu を開いて確認:
   ```bash
   docker --version
   ```

---

## macOS環境での最適化

macOSでもDevContainerはホスト直接実行より遅くなります。

### 原因

- Docker Desktop が VM（HyperKit / Apple Virtualization Framework）上で動作
- bind mount によるファイルI/Oオーバーヘッド

### 実測データ

| 実行場所 | 所要時間 | 備考 |
|----------|----------|------|
| ホスト側（直接実行） | ~74ms | 最速 |
| DevContainer内 | ~384ms | 約5倍遅い |

### 対策

1. **ホスト側での直接実行**（推奨）
   ```bash
   poetry run python scripts/run_local.py list_todos
   ```

2. **Docker Desktop設定の最適化**
   - Settings → General → 「Use VirtioFS accelerated directory sharing」を有効化
   - Settings → Resources で適切なCPU/メモリを割り当て

3. **Apple Silicon (M1/M2/M3) の場合**
   - `arm64` イメージを使用（`--platform=linux/arm64`）
   - x86_64エミュレーションを避ける

---

## 推奨ワークフロー

パフォーマンスを考慮した開発ワークフロー:

### 日常的な開発・テスト

```bash
# ホスト側で高速実行
poetry run python scripts/run_local.py list_todos
```

### 環境統一が必要な場合

DevContainerを使用（ただし上記最適化を適用）

### 本番に近いテスト

```bash
# SAM + Docker
make sam-invoke-v2 FUNC=ListTodosFunctionV2 EVENT=events/list_todos.json
```

---

## まとめ

| 環境 | 最も重要な対策 |
|------|---------------|
| **Windows** | プロジェクトをWSL2内（`\\wsl$\Ubuntu\home\...`）に配置 |
| **macOS** | ホスト側で `poetry run` を使用 / VirtioFS有効化 |
| **Linux** | 特になし（ネイティブDocker） |

パフォーマンス問題が発生した場合は、まずファイル配置場所を確認してください。
