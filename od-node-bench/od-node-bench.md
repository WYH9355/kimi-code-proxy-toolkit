# od-node-bench.py 使用说明

用 Concord 内核（FlClash 同款）起一个临时实例，测各代理节点访问 OD 的延迟与稳定性。
不碰正在运行的 FlClash、不改它的配置。

## 用法

```bash
cd Desktop\workspace\od-node-bench
python od-node-bench.py                  # 全量：41 节点延迟测试 + 前 6 候选真实 TLS/TTFB 实测（并发 8，约 1 分钟）
python od-node-bench.py --delay-only     # 只跑延迟测试（最快，约 30–60 秒）
python od-node-bench.py --top 10         # 实测候选改为前 10
python od-node-bench.py --samples 10     # 每个候选实测 10 次
python od-node-bench.py --keep           # 测完不关内核（调试用，结束后手动杀 concord.exe）
```

## 依赖

- 同目录 `concord.exe`（已放好，来源 concord-net/concord v0.1.1+3，x86_64 Windows）
- 读取 `%APPDATA%\com.follow\clash\config.yaml`（FlClash 当前配置，自动复制到 concord-home/，
  端口改为 17890，API 19090，避免与 FlClash 的 7890 冲突）
- 测试 URL：`https://amr-link.open-design.ai/healthz`（200 的 2 字节响应，流量可忽略）

## 输出

1. 每个节点两次健康检查延迟（ms）
2. 延迟排名（min ms）
3. 前 N 候选各 6 次真实 TLS 握手与 TTFB（经临时内核 17890）
4. 建议选哪个节点

## 注意

- 选好节点后，仍需在 FlClash 界面「节点选择」里手动切到该节点（工具不会改 FlClash 的选择）
- 如果 FlClash 订阅更新后节点名变化，重新跑一遍即可
- 输出中的「超时」= 该节点 6 秒内没连上 OD 边缘
