"""Windows backend: constant, read-only PowerShell queries. No user or model text is ever passed in."""
import json, os, subprocess

QUERIES = {
    "cpu": "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors",
    "memory": "Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory",
    "modules": "Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity,Speed",
    "arrays": "Get-CimInstance Win32_PhysicalMemoryArray | Select-Object MemoryDevices,MaxCapacity,MaxCapacityEx",
    "disks": "Get-PhysicalDisk | Select-Object FriendlyName,MediaType,BusType,Size",
    "gpu": "Get-CimInstance Win32_VideoController | Select-Object Name",
}

def query(key):
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    try:
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", QUERIES[key] + " | ConvertTo-Json -Compress"],
                           capture_output=True, text=True, errors="replace", timeout=30)
        data = json.loads(r.stdout)
        return data if isinstance(data, list) else [data]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []

def gb(b): return round(int(b) / 1024**3, 1)

def cpu():
    d = query("cpu")
    if not d: return {"error": "Windows did not return CPU data"}
    return {"model": d[0]["Name"].strip(), "cores": sum(x["NumberOfCores"] for x in d), "logical_cpus": sum(x["NumberOfLogicalProcessors"] for x in d)}

def memory():
    d = query("memory")
    return {"usable_ram_gb": gb(d[0]["TotalPhysicalMemory"])} if d else {"error": "Windows did not return memory data"}

def memory_slots():
    mods, arrays = query("modules"), query("arrays")
    if not mods or not arrays: return {"error": "Windows did not report memory slot data"}
    max_kb = sum(int(a.get("MaxCapacityEx") or a.get("MaxCapacity") or 0) for a in arrays)
    return {"speeds": sorted({f"{m['Speed']} MT/s" for m in mods if m.get("Speed")}),
            "slots_total": sum(a["MemoryDevices"] for a in arrays), "slots_used": len(mods),
            "installed_gb": round(sum(int(m["Capacity"]) for m in mods) / 1024**3),
            "board_max_gb": round(max_kb / 1024**2) or None}

def disks():
    d = query("disks")
    if not d: return {"error": "Windows did not return disk data"}
    res = []
    for i, x in enumerate(d):
        bus, media = str(x.get("BusType")), str(x.get("MediaType"))
        kind = "NVMe SSD" if bus == "NVMe" else "USB drive" if bus == "USB" else media if media in ("SSD", "HDD") else "unknown type"
        res.append({"name": f"Disk {i}", "type": kind, "size_gb": gb(x["Size"]), "model": str(x.get("FriendlyName") or "unknown")})
    return {"disks": res}

def gpu():
    d = query("gpu")
    return {"gpus": [x["Name"] for x in d]} if d else {"error": "Windows did not return GPU data"}

TOOLS = {"cpu": cpu, "memory": memory, "memory_slots": memory_slots, "disks": disks, "gpu": gpu}
