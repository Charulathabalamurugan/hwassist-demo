"""Read-only, allow-listed inspection tools. No shell, no user-supplied arguments."""
import json, os, re, shutil, subprocess

def run(cmd):
    if not shutil.which(cmd[0]): return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"})
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired): return None

def read(path):
    try:
        with open(path) as f: return f.read()
    except OSError: return None

def gb(b): return round(b / 1024**3, 1)

def cpu():
    text = read("/proc/cpuinfo") or ""
    m = re.search(r"model name\s*:\s*(.+)", text)
    n = len(re.findall(r"^processor", text, re.M))
    c = re.search(r"Core\(s\) per socket:\s+(\d+)", run(["lscpu"]) or "")
    s = re.search(r"Socket\(s\):\s+(\d+)", run(["lscpu"]) or "")
    return {"cores": int(c.group(1)) * int(s.group(1)) if c and s else None, "model": m.group(1) if m else None, "logical_cpus": n or None}

def memory():
    m = re.search(r"MemTotal:\s+(\d+)", read("/proc/meminfo") or "")
    return {"usable_ram_gb": gb(int(m.group(1)) * 1024) if m else None}

def parse_size(s):
    m = re.match(r"(\d+) (MB|GB|TB)", s)
    return int(m.group(1)) * {"MB": 1/1024, "GB": 1, "TB": 1024}[m.group(2)] if m else 0

def parse_dmi(out):
    cap = re.search(r"Maximum Capacity: (.+)", out)
    sizes = [parse_size(s) for s in re.findall(r"^\s+Size: (.+)$", out, re.M)]
    used = [s for s in sizes if s]
    return {"speeds": sorted(set(re.findall(r"^\s+Speed: (\d+ MT/s)", out, re.M))), "slots_total": len(sizes), "slots_used": len(used), "installed_gb": round(sum(used)),
            "board_max_gb": round(parse_size(cap.group(1))) if cap else None}

def memory_slots():
    out = run(["dmidecode", "-t", "memory"]) or run(["sudo", "-n", "dmidecode", "-t", "memory"])
    if not out or "Memory Device" not in out:
        model = (read("/sys/class/dmi/id/product_name") or "unknown").strip()
        return {"error": f"slot data needs root and dmidecode (see README). Laptop model: {model}"}
    return parse_dmi(out)

def disks():
    out = run(["lsblk", "-J", "-b", "-d", "-o", "NAME,TYPE,TRAN,ROTA,SIZE,MODEL"])
    if not out: return {"error": "lsblk unavailable"}
    res = []
    for d in json.loads(out)["blockdevices"]:
        if d["type"] != "disk" or d["name"].startswith(("zram", "ram")): continue
        rota = d["rota"] in (True, "1", 1)
        kind = "NVMe SSD" if d["name"].startswith("nvme") else "USB drive" if d["tran"] == "usb" else "HDD (or virtual disk)" if rota else "non-rotating (SSD/flash)"
        res.append({"name": d["name"], "type": kind, "size_gb": gb(int(d["size"])), "model": (d["model"] or "unknown").strip()})
    return {"disks": res}

def gpu():
    out = run(["lspci"])
    if out is None: return {"error": "lspci unavailable (install pciutils)"}
    return {"gpus": [l.split(": ", 1)[1] for l in out.splitlines() if re.search("VGA|3D controller|Display", l)]}

TOOLS = {"cpu": cpu, "memory": memory, "memory_slots": memory_slots, "disks": disks, "gpu": gpu}
NEEDS = {"disks": "lsblk", "gpu": "lspci", "memory_slots": "dmidecode"}

def available():
    path = "/usr/sbin:/usr/bin:/sbin:/bin"
    return [n for n in TOOLS if n not in NEEDS or shutil.which(NEEDS[n], path=path)]

if os.name == "nt":  # Windows: swap in the PowerShell backend
    from tools_win import TOOLS
    def available(): return list(TOOLS)
