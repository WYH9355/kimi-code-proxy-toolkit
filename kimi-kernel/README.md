# kimi-kernel —— 给 Kimi Code 单独跑一个 Concord 内核（方案 A）

FlClash 是单实例应用，桌面版同一时间只能开一个。这里另外用 Concord 内核（FlClash 同款内核）
独立运行一个实例，专门给 Kimi Code 走代理，FlClash 桌面版照常用自己的 7890 和界面。

## 组成

| 文件 | 作用 |
|---|---|
| `../bin/concord.exe` / `concord_tsnet.dll` | 内核（concord-net/concord v0.1.1+3 x86_64 Windows）；脚本会自动在 `../bin` 找 |
| `kimi-kernel.py` | 管理脚本：生成配置、拉起内核、拉起 Kimi Code、查状态 |
| `start-kimi.cmd` | 双击启动（ensure 内核 + 起 Kimi Code，窗口自动关） |
| `home/config.yaml` | 从 FlClash 配置副本生成，端口 17890、关 TUN、关 1053 监听冲突 |
| `home/*.dat/mdb` | Geo 数据库副本（从 FlClash 配置目录复制） |

## 用法

```
python kimi-kernel.py start     # 确保内核在跑 + 拉起 Kimi Code Canary（HTTPS_PROXY=http://127.0.0.1:17890）
python kimi-kernel.py kernel    # 只启动内核
python kimi-kernel.py status    # 看端口/进程/API 状态
python kimi-kernel.py stop      # 停内核（只会停本目录的 concord.exe 进程）
python kimi-kernel.py regen     # 重新从 FlClash 配置生成 home/config.yaml
```

也可以双击 `start-kimi.cmd`。

## 端口与隔离

| 项 | 值 |
|---|---|
| Kimi 专用内核 `mixed-port` | `127.0.0.1:17890` |
| 它的 Clash API（仅本机，secret=`kimi`） | `127.0.0.1:19091` |
| FlClash 的 `mixed-port` | `127.0.0.1:7890`（不动） |
| 内核 DNS 监听 | `127.0.0.1:11053`（避开 FlClash 的 1053） |

- 两套内核读的配置内容相同（节点/规则），但各自一个进程，互不影响；FlClash 界面随便用。
- FlClash 订阅更新后，运行一次 `python kimi-kernel.py regen`（或在 `start` 时自动检测 `config.yaml` 比
  FlClash 配置旧时重新生成）。
- Kimi Code 启动环境变量：`HTTPS_PROXY=http://127.0.0.1:17890`、`NO_PROXY=localhost,127.0.0.1,::1,code.lfxstek.lan,.lfxstek.lan,192.168.0.0/16`（内网 git / 设备直连不走代理，外网走代理）。

## 拉起的 Kimi Code 走哪个端口

`kimi-kernel.py start` 和 `start-kimi.cmd` 会用 `HTTPS_PROXY=http://127.0.0.1:17890` 直接拉起
`%LOCALAPPDATA%\Programs\Kimi Code Canary\Kimi Code Canary.exe`。

注意：如果你已经在用旧的桌面快捷方式（`~/.kimi-code/bin/start-canary-with-proxy.cmd`，走 7890），
那是 FlClash 的端口；改成用本目录的 `start-kimi.cmd` 启动后才会走 17890。两者不要同时开。

## 3 个需求对应的实现

1. 测速只测 日本/新加坡/香港：`od-node-bench.py` 的 `group_members` 只保留 `日本`、`新加坡`、`香港` 开头的节点（其余大洲跳过）。
2. 内核不出黑框：`kimi-kernel.py` 用 WMI `Win32_ProcessStartup ShowWindow=0` 启动 concord
   （conhost 的 ConsoleWindowClass 窗口为 hidden）；`start-kimi.cmd` 调 `start-kimi.vbs` → `pythonw`，全程无黑框。
3. 固定节点：`kimi-kernel.py` 的 `PIN_NODE = "<测速建议的节点名>"`（不固定，按每次测速结果填），`gen_config()` 每次生成配置时把它挪到
   「节点选择」第一位（select 组默认选第一项）；订阅更新后 `regen-restart` 也会保持固定。

## 日常操作（速查）

- 平时启动：双击 `start-kimi.cmd`（自动确保内核在跑 + 起 Kimi Code）。也可以命令行
  `python kimi-kernel.py start`。
- FlClash 更新订阅后：在 FlClash 里点「更新订阅」，然后
  - 最简单：再双击 `start-kimi.cmd` 时如果检测到 FlClash 配置比 `home/config.yaml` 新，会自动重新生成配置（但内核已在跑时不会自动重启，需先 stop 或执行 `restart`）；
  - 推荐：`python kimi-kernel.py regen-restart`（重新生成配置 + 重启内核），或者先 `stop` 再 `start`。
  注意：更新订阅后要先重启内核，新节点才会生效。
