# kimi-code-proxy-toolkit

让 **Kimi Code Canary** 稳定访问 OpenDesign（ODG）的一套工具，工位电脑照此实施。

## 背景与思路

- 本机 FlClash 是 **单实例**桌面版（`singleInstanceLock`），同时只能开一个。FlClash 底层是
  **Concord 内核**（Rust，Clash 配置兼容）。
- 我们另外用 Concord 官方命令行内核跑一个独立实例，专供 Kimi Code 走代理：
  - Kimi 专用内核 `mixed-port = 127.0.0.1:17890`；FlClash 桌面版照常用 `7890`，互不干扰。
  - Kimi Code 的引擎子进程只认环境变量 `HTTPS_PROXY`（不读 Windows 系统代理），
    启动时把 `HTTPS_PROXY=http://127.0.0.1:17890`、`NO_PROXY=localhost,127.0.0.1,::1,code.lfxstek.lan,.lfxstek.lan,192.168.0.0/16` 传给它即可。
  - `NO_PROXY` 里的内网域名/网段会直连（内网 git `code.lfxstek.lan` 等不会被代理拦成 502），其余外网仍走代理。
  - 内核配置从 FlClash 当前订阅配置复制生成，并把「节点选择」**固定到测出的最优节点**。
- `od-node-bench` 用来在 **日本 / 新加坡 / 香港** 节点里测出访问 OD 最快且最稳的节点。

## 目录

| 目录 | 内容 |
|---|---|
| `bin/` | `concord.exe` + `concord_tsnet.dll`（concord-net/concord v0.1.1+3，Windows x64） |
| `kimi-kernel/` | 专用内核管理：`kimi-kernel.py`、`start-kimi.cmd`、`start-kimi.vbs`、`update-after-subscription.cmd` |
| `od-node-bench/` | 节点测速脚本 |
| `scripts/` | 辅助：桌面快捷方式、安装检查等 |
| `docs/` | 详细说明与迁移清单 |

## 推荐实施顺序（工位电脑）

1. **安装 FlClash** 并导入订阅，确认 `mixed-port 7890` 在监听；关闭 TUN 与系统代理，保持 FlClash 运行。
2. **检测节点**：把 `od-node-bench/od-node-bench.py` 复制到 `bin/` 同级或按默认路径运行：

   ```bash
   cd kimi-code-proxy-toolkit
   python od-node-bench\od-node-bench.py --top 8 --samples 4
   ```

   只测日本/新加坡/香港节点，最后会输出「建议选：<节点名>」。
   把该节点名填进 `kimi-kernel/kimi-kernel.py` 的 `PIN_NODE = "..."`。
   （节点名不固定，以每次测速输出的「建议选」为准；换机器/换订阅后重新跑一次即可。）
3. **启动专用内核 + Kimi Code**：双击 `kimi-kernel\start-kimi.cmd`（无黑框）。
   - 首次会自动从 FlClash 配置生成 `kimi-kernel\home\config.yaml`（改端口、关 TUN、固定节点），
     并从 FlClash 配置目录复制 Geo 数据库。
4. **验证**：

   ```bash
   python kimi-kernel\kimi-kernel.py status
   ```

   应看到 `port listening: True`、`concord.exe: True`、`节点选择: <PIN_NODE>`。
   Kimi Code 里发消息后，`Get-NetTCPConnection -RemotePort 17890` 应能看到 Kimi Code 的进程连接。
5. **（可选）桌面快捷方式**：运行 `scripts\make-shortcut.ps1`，或手动把快捷方式指向
   `kimi-kernel\start-kimi.cmd`。

## 日常操作

| 场景 | 操作 |
|---|---|
| 平时启动 | 双击 `kimi-kernel\start-kimi.cmd`，或点桌面快捷方式 |
| FlClash 更新订阅后 | 双击 `kimi-kernel\update-after-subscription.cmd`（重新生成配置 + 重启内核）；随后重新启动 Kimi Code |
| 查状态 | `python kimi-kernel\kimi-kernel.py status` |
| 停内核 | `python kimi-kernel\kimi-kernel.py stop`（只停本工具的 concord.exe） |
| 重新测节点 | `python od-node-bench\od-node-bench.py`，再改 `PIN_NODE` 并 `regen-restart` |

## 端口与隔离

| 项 | 值 |
|---|---|
| Kimi 专用内核 mixed-port | `127.0.0.1:17890` |
| 专用内核 Clash API（本机，secret=`kimi`） | `127.0.0.1:19091` |
| FlClash mixed-port | `127.0.0.1:7890`（不动） |
| 专用内核 DNS 监听 | `127.0.0.1:11053`（避开 FlClash 的 1053） |

## 依赖与前提

- Windows 10+，Python 3（`python` / `pythonw` 在 PATH；`kimi-kernel` 需要 `pythonw`）。
- FlClash 配置路径：`%APPDATA%\com.follow\clash\config.yaml`（订阅配置，含节点）。
- Kimi Code Canary 路径：`%LOCALAPPDATA%\Programs\Kimi Code Canary\Kimi Code Canary.exe`。
- 详细步骤见 `docs/` 下文档。
