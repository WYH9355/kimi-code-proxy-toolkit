#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kimi Code 专用 Concord 内核管理脚本（方案 A）。

独立于 FlClash 桌面版，为 Kimi Code 拉起一个专用内核实例：
  - 配置从 FlClash 当前 config.yaml 复制生成（改端口、关 TUN、固定节点）
  - 内核监听 127.0.0.1:17890，Kimi Code 经 HTTPS_PROXY 走它
  - FlClash 桌面版继续用 7890，互不干扰

用法：
  python kimi-kernel.py start     # 确保内核运行 + 拉起 Kimi Code Canary
  python kimi-kernel.py kernel    # 只启动内核
  python kimi-kernel.py status    # 端口/进程/节点状态
  python kimi-kernel.py stop      # 停止内核
  python kimi-kernel.py restart   # 重启内核
  python kimi-kernel.py regen     # 重新从 FlClash 配置生成 home/config.yaml
  python kimi-kernel.py regen-restart  # 生成配置并重启内核（订阅更新后用）
"""
import os
import re
import shutil
import socket
import subprocess
import sys
import time

class _Null:
    def write(self, s):
        pass

    def flush(self):
        pass


if sys.stdout is None:
    sys.stdout = _Null()
if sys.stderr is None:
    sys.stderr = _Null()

ROOT = os.path.dirname(os.path.abspath(__file__))
HOME_DIR = os.path.join(ROOT, "home")
CFG = os.path.join(HOME_DIR, "config.yaml")
def _find_concord():
    for c in (os.path.join(ROOT, "concord.exe"),
              os.path.join(ROOT, "bin", "concord.exe"),
              os.path.join(os.path.dirname(ROOT), "bin", "concord.exe")):
        if os.path.exists(c):
            return c
    return os.path.join(ROOT, "concord.exe")


CONCORD = _find_concord()
LOG = os.path.join(ROOT, "kimi-kernel.log")
PORT = 17890
API_PORT = 19091
API_SECRET = "kimi"
PIN_NODE = "日本JP-HY2"  # 固定节点；设为 None 则不固定（沿用配置原有顺序）
FLCLASH_CFG = os.path.join(os.environ.get("APPDATA", ""), "com.follow", "clash", "config.yaml")
KIMI_EXE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Kimi Code Canary", "Kimi Code Canary.exe")
# 内网直连白名单：除本机外，把公司内网域名/网段排除在代理外（内网 git、设备、板卡等直连）
INTRANET_NO_PROXY = "localhost,127.0.0.1,::1,code.lfxstek.lan,.lfxstek.lan,192.168.0.0/16"


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def run(cmd, timeout=15):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        log(f"run {cmd!r} failed: {e!r}")
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def port_listening(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def api(path):
    out = run(["curl", "-s", "--noproxy", "*", "--max-time", "3",
               "-H", f"Authorization: Bearer {API_SECRET}", f"http://127.0.0.1:{API_PORT}{path}"]).stdout
    return out


def pin_node(t, node):
    """把「节点选择」分组固定到指定节点：把该节点挪到 proxies 列表第一位（select 组默认选第一项）。"""
    if not node:
        return t
    m = re.search(r"^  - name: 节点选择\n((?:    .*\n|      .*\n)+)", t, flags=re.M)
    if not m:
        log("pin_node: 未找到「节点选择」分组")
        return t
    block = m.group(0)
    pm = re.search(r"(    proxies:\n)((?:      - .*\n)+)", block)
    if not pm:
        return t
    items = pm.group(2).splitlines()
    target = f"      - {node}"
    if target not in items:
        log(f"pin_node: 节点「{node}」不在「节点选择」列表里，保持原样")
        return t
    items.remove(target)
    items.insert(0, target)
    return t.replace(block, block.replace(pm.group(2), "\n".join(items) + "\n"))


def gen_config():
    if not os.path.exists(FLCLASH_CFG):
        sys.exit(f"找不到 FlClash 配置：{FLCLASH_CFG}")
    os.makedirs(HOME_DIR, exist_ok=True)
    t = open(FLCLASH_CFG, encoding="utf-8", errors="replace").read()
    t = re.sub(r"^mixed-port:\s*\d+", f"mixed-port: {PORT}", t, flags=re.M)
    t = re.sub(r"^port:\s*\d+", "port: 0", t, flags=re.M)
    t = re.sub(r"^socks-port:\s*\d+", "socks-port: 0", t, flags=re.M)
    t = re.sub(r"^external-controller:.*$", f"external-controller: 127.0.0.1:{API_PORT}", t, flags=re.M)
    t = re.sub(r"^secret:.*$", f"secret: {API_SECRET}", t, flags=re.M)
    t = re.sub(r"^tun:\n(?:^  .*\n)+", "tun:\n  enable: false\n", t, flags=re.M)
    t = re.sub(r"^\s+listen:\s*127\.0\.0\.1:1053", "  listen: 127.0.0.1:11053", t, flags=re.M)
    t = pin_node(t, PIN_NODE)
    open(CFG, "w", encoding="utf-8").write(t)
    clash_dir = os.path.dirname(FLCLASH_CFG)
    for f in ("GEOIP.dat", "GEOSITE.dat", "ASN.mmdb", "GEOIP.metadb"):
        p = os.path.join(clash_dir, f)
        if os.path.exists(p):
            try:
                shutil.copy2(p, HOME_DIR)
            except OSError:
                pass
    log(f"gen_config: 已生成 {CFG}")


def wmi_start_kernel():
    """用 WMI 创建进程：脱离当前控制台/进程树，ShowWindow=0 不出黑框。"""
    ps = "& { " + (
        "$cmd = '\"" + CONCORD + "\" run -c \"" + CFG + "\" -d \"" + HOME_DIR + "\"';"
        "$si = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ShowWindow=[uint16]0} -ClientOnly;"
        "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
        "-Arguments @{CommandLine=$cmd; CurrentDirectory='" + ROOT + "'; ProcessStartupInformation=$si};"
        "Write-Output $r.ReturnValue; exit $r.ReturnValue }"
    )
    res = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], timeout=20)
    return res.returncode == 0


def ensure_kernel():
    if port_listening():
        print(f"内核已在端口 {PORT} 运行")
        return
    if not os.path.exists(CFG) or os.path.getmtime(CFG) < os.path.getmtime(FLCLASH_CFG):
        gen_config()
    if not os.path.exists(CONCORD):
        sys.exit(f"找不到 {CONCORD}")
    ok = wmi_start_kernel()
    if not ok:
        log("WMI 启动失败，改用 subprocess")
        subprocess.Popen([CONCORD, "run", "-c", CFG, "-d", HOME_DIR],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) |
                                       getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    for _ in range(30):
        time.sleep(0.5)
        if port_listening():
            print(f"内核已启动，端口 {PORT}")
            log("kernel started")
            return
    log("内核启动超时")
    sys.exit("内核启动超时")


KIMI_PID_FILE = os.path.join(HOME_DIR, "kimi.pid")


def kimi_pids():
    out = run(["tasklist", "/FI", "IMAGENAME eq Kimi Code Canary.exe", "/NH", "/FO", "CSV"]).stdout
    pids = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == "kimi code canary.exe":
            try:
                pids.append(int(parts[1]))
            except ValueError:
                pass
    return pids


def stop_kimi():
    """关闭现有 Kimi Code Canary（先发关闭消息，超时再强杀）。"""
    run(["taskkill", "/IM", "Kimi Code Canary.exe"], timeout=10)
    for _ in range(16):
        if not kimi_pids():
            return True
        time.sleep(0.5)
    run(["taskkill", "/IM", "Kimi Code Canary.exe", "/F", "/T"], timeout=10)
    for _ in range(10):
        if not kimi_pids():
            return True
        time.sleep(0.5)
    return False


def start_kimi():
    if not os.path.exists(KIMI_EXE):
        sys.exit(f"找不到 Kimi Code：{KIMI_EXE}")
    env = os.environ.copy()
    env["HTTPS_PROXY"] = f"http://127.0.0.1:{PORT}"
    env["HTTP_PROXY"] = f"http://127.0.0.1:{PORT}"
    # 内网直连白名单：内网 git（code.lfxstek.lan）等不走代理，其余外网照常走 17890
    env["NO_PROXY"] = INTRANET_NO_PROXY
    env["no_proxy"] = INTRANET_NO_PROXY
    tracked = None
    try:
        tracked = int(open(KIMI_PID_FILE).read().strip())
    except (OSError, ValueError):
        pass
    pids = kimi_pids()
    if pids and tracked in pids:
        print("Kimi Code 已在运行（走代理）")
        return
    if pids:
        # 现有实例不是本脚本拉起的（没有 HTTPS_PROXY），关掉重开
        log(f"start_kimi: 发现未走代理的实例 {pids}，先关闭")
        if not stop_kimi():
            log("start_kimi: 旧实例没能关掉，仍尝试启动")
        time.sleep(0.5)
    p = subprocess.Popen([KIMI_EXE], cwd=os.path.dirname(KIMI_EXE), env=env)
    try:
        os.makedirs(HOME_DIR, exist_ok=True)
        open(KIMI_PID_FILE, "w").write(str(p.pid))
    except OSError:
        pass
    print(f"已启动 Kimi Code Canary（HTTPS_PROXY=http://127.0.0.1:{PORT}）")
    log(f"kimi started pid={p.pid}")


def status():
    print("port listening:", port_listening())
    task = run(["tasklist", "/FI", "IMAGENAME eq concord.exe", "/NH"]).stdout
    print("concord.exe:", "concord.exe" in task)
    if port_listening():
        print("api:", api("/version").strip()[:100])
        import json, urllib.parse
        try:
            d = json.loads(api("/proxies/" + urllib.parse.quote("节点选择")))
            print("节点选择:", d.get("now"))
        except Exception:
            pass


def stop():
    run(["taskkill", "/IM", "concord.exe", "/F"])
    print("已停止 concord.exe")
    log("stop")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "start":
        ensure_kernel()
        start_kimi()
    elif cmd == "kernel":
        ensure_kernel()
    elif cmd == "regen":
        gen_config()
    elif cmd == "regen-restart":
        gen_config()
        stop()
        ensure_kernel()
        print("配置已重新生成并重启内核")
    elif cmd == "restart":
        stop()
        ensure_kernel()
        print("内核已重启")
    elif cmd == "status":
        status()
    elif cmd == "stop":
        stop()
    else:
        print(__doc__)
