#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试各代理节点访问 OpenDesign 的延迟与稳定性。

做法：用 Concord 内核（FlClash 同款内核）起一个临时实例，读 FlClash 的当前配置副本，
不碰 FlClash 本身。调用内核的 Clash API 切换节点、测健康检查延迟，再用 curl 走临时端口
实测 TLS 握手与 TTFB。

用法：
    python od-node-bench.py              # 全量：延迟测试 + 候选实测
    python od-node-bench.py --delay-only # 只跑延迟测试
    python od-node-bench.py --top 10     # 实测候选从默认 6 个改为 10 个
    python od-node-bench.py --keep       # 结束后不杀内核（调试用）

需要：
    - concord.exe 放在本脚本同目录（或 --concord 指定路径），见 README 注释
    - FlClash 配置在 %APPDATA%\\com.follow\\clash\\config.yaml（默认路径，可用 --config 覆盖）
"""
import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.parse

DEFAULT_CFG = os.path.join(os.environ.get("APPDATA", ""), "com.follow", "clash", "config.yaml")
TEST_URL = "https://amr-link.open-design.ai/healthz"
MIXED_PORT = 17890
API_PORT = 19090
SECRET = "odbench"

BASE = f"http://127.0.0.1:{API_PORT}"


def _port_in_use(port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def pick_ports(mixed=MIXED_PORT, api=API_PORT, span=20):
    """选一对空闲端口：从默认值向后找，避开专用内核 17890 / FlClash 7890 等已占用端口。"""
    for off in range(span):
        m, a = mixed + off, api + off
        if not _port_in_use(m) and not _port_in_use(a):
            return m, a
    sys.exit("找不到可用的 mixed/API 端口（17890..17909 / 19090..19109 都被占用）")


def run(cmd, timeout=20):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace")


def api(path, method="GET", data=None, timeout=20):
    args = ["curl", "-s", "--noproxy", "*", "--max-time", str(timeout),
            "-H", f"Authorization: Bearer {SECRET}"]
    if data is not None:
        args += ["-X", method, "-H", "Content-Type: application/json", "-d", json.dumps(data)]
    args.append(BASE + path)
    out = run(args, timeout=timeout + 5).stdout
    try:
        return json.loads(out)
    except Exception:
        return {"_raw": out}


def prepare_config(src, home):
    t = open(src, encoding="utf-8", errors="replace").read()
    t = re.sub(r"^mixed-port:\s*\d+", f"mixed-port: {MIXED_PORT}", t, flags=re.M)
    t = re.sub(r"^port:\s*\d+", "port: 0", t, flags=re.M)
    t = re.sub(r"^socks-port:\s*\d+", "socks-port: 0", t, flags=re.M)
    t = re.sub(r"^external-controller:.*$", f"external-controller: 127.0.0.1:{API_PORT}", t, flags=re.M)
    t = re.sub(r"^secret:.*$", f"secret: {SECRET}", t, flags=re.M)
    t = re.sub(r"^tun:\n(?:^  .*\n)+", "tun:\n  enable: false\n", t, flags=re.M)
    t = re.sub(r"^\s+listen:\s*127\.0\.0\.1:1053", "  listen: 127.0.0.1:11053", t, flags=re.M)
    out = os.path.join(home, "config.yaml")
    open(out, "w", encoding="utf-8").write(t)
    clash_dir = os.path.dirname(src)
    for f in ("GEOIP.dat", "GEOSITE.dat", "ASN.mmdb", "GEOIP.metadb"):
        p = os.path.join(clash_dir, f)
        if os.path.exists(p) and not os.path.exists(os.path.join(home, f)):
            shutil.copy2(p, home)
    return out


def wait_api(deadline=25):
    t0 = time.time()
    while time.time() - t0 < deadline:
        d = api("/version", timeout=2)
        if d.get("version"):
            return True
        time.sleep(0.5)
    return False


REGION_PREFIXES = ("日本", "新加坡", "香港")  # 只测这三个地区的节点

def group_members(group="节点选择"):
    d = api("/proxies/" + urllib.parse.quote(group))
    alls = d.get("all", [])
    return [n for n in alls if n.startswith(REGION_PREFIXES)]


def delay(node, url=TEST_URL, timeout=6000, n=2):
    vals = []
    q = "/proxies/" + urllib.parse.quote(node) + "/delay?url=" + urllib.parse.quote(url, safe="") + f"&timeout={timeout}"
    for _ in range(n):
        d = api(q, timeout=timeout // 1000 + 4)
        vals.append(d.get("delay"))
    return vals


def select(group, node):
    api("/proxies/" + urllib.parse.quote(group), method="PUT", data={"name": node})


def curl_samples(port, url=TEST_URL, n=6):
    tls, ttfb = [], []
    for _ in range(n):
        out = run(["curl", "-s", "-x", f"http://127.0.0.1:{port}", "-o", "/dev/null",
                   "-w", "%{time_appconnect} %{time_starttransfer}", "--max-time", "10", url]).stdout.split()
        if len(out) == 2:
            tls.append(float(out[0]))
            ttfb.append(float(out[1]))
    return tls, ttfb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=DEFAULT_CFG)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--concord", default=(os.path.join(here, "concord.exe") if os.path.exists(os.path.join(here, "concord.exe"))
                                          else os.path.join(os.path.dirname(here), "bin", "concord.exe")))
    ap.add_argument("--group", default="节点选择")
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--samples", type=int, default=6)
    ap.add_argument("--delay-only", action="store_true")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.concord):
        sys.exit(f"找不到 concord.exe：{a.concord}，见文件头注释")
    if not os.path.exists(a.config):
        sys.exit(f"找不到 FlClash 配置：{a.config}")

    global MIXED_PORT, API_PORT, BASE
    chosen = pick_ports()
    if chosen != (MIXED_PORT, API_PORT):
        print(f"默认端口 {MIXED_PORT}/{API_PORT} 已被占用（专用内核或 FlClash），"
              f"改用 {chosen[0]}/{chosen[1]}")
    MIXED_PORT, API_PORT = chosen
    BASE = f"http://127.0.0.1:{API_PORT}"

    home = os.path.join(os.path.dirname(os.path.abspath(__file__)), "concord-home")
    os.makedirs(home, exist_ok=True)
    cf = prepare_config(a.config, home)

    proc = subprocess.Popen([a.concord, "run", "-c", cf, "-d", home],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_api():
            sys.exit("concord 内核启动超时；检查是否端口冲突或配置有问题")
        nodes = group_members(a.group)
        print(f"节点数 {len(nodes)}，开始延迟测试（{TEST_URL}）...")
        from concurrent.futures import ThreadPoolExecutor
        res = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            for n, v in zip(nodes, ex.map(delay, nodes)):
                res[n] = v
                print(f"  {n:24} {v}", flush=True)

        ok = {}
        for n, v in res.items():
            good = [x for x in v if isinstance(x, (int, float)) and x > 0]
            ok[n] = min(good) if good else 99999

        ranked = sorted(ok.items(), key=lambda kv: kv[1])
        print("\n延迟测试排名（min ms）：")
        for n, v in ranked:
            print(f"  {n:24} {v if v < 99999 else '超时'}")

        if a.delay_only:
            return

        cands = [n for n, _ in ranked[:a.top] if _ < 99999]
        print(f"\n对前 {len(cands)} 个候选做 {a.samples} 次真实 TLS/TTFB 实测...")
        report = []
        for n in cands:
            select(a.group, n)
            tls, ttfb = curl_samples(MIXED_PORT, n=a.samples)
            if not ttfb:
                report.append((n, None))
                continue
            report.append((n, (statistics.median(tls), statistics.median(ttfb), min(ttfb), max(ttfb))))
        report.sort(key=lambda r: (r[1] is None, r[1][1] if r[1] else 9e9))
        print(f"\n{'node':24} {'tls_med':>8} {'ttfb_med':>9} {'ttfb_min':>9} {'ttfb_max':>9}")
        for n, r in report:
            if r is None:
                print(f"{n:24} 全部超时")
            else:
                print(f"{n:24} {r[0]:>8.2f} {r[1]:>9.2f} {r[2]:>9.2f} {r[3]:>9.2f}")
        if report and report[0][1]:
            print(f"\n建议选：{report[0][0]}")
    finally:
        if not a.keep:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        else:
            print(f"\n内核保持运行（API {BASE}，mixed 127.0.0.1:{MIXED_PORT}），结束请手动停止进程 {proc.pid}")


if __name__ == "__main__":
    main()
