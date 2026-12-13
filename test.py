import os
os.environ.pop("OLLAMA_MODEL", None)
from assistant import pick, answer
from tools import parse_dmi

sample = "Maximum Capacity: 64 GB\nMemory Device\n\tSize: 16 GB\nMemory Device\n\tSize: No Module Installed\n"
assert parse_dmi(sample) == {"speeds": [], "slots_total": 2, "slots_used": 1, "installed_gb": 16, "board_max_gb": 64}
assert pick("Can I add more RAM?", []) == ["memory", "memory_slots"]
assert pick("and what about the GPU?", ["memory"]) == ["gpu"]
state = {"last": [], "history": []}
for q in ["How much RAM do I have?", "Is my SSD NVMe?", "and what about the GPU?", "what is my CPU", "weather?"]:
    print(">", q); print(answer(q, state))
print("PASS")

# Parsers with sample command output
import json, tools, assistant
assert parse_dmi(sample)["slots_total"] == 2
tools.run = lambda c: {"lsblk": json.dumps({"blockdevices": [{"name": "nvme0n1", "type": "disk", "tran": "nvme", "rota": False, "size": 512110190592, "model": "Demo"}]}),
                       "lspci": "00:02.0 VGA compatible controller: Intel UHD Graphics"}.get(c[0])
assert tools.disks()["disks"][0]["type"] == "NVMe SSD"
assert tools.gpu()["gpus"] == ["Intel UHD Graphics"]
# LLM tool-calling path with a fake model
os.environ["OLLAMA_MODEL"] = "fake"
def fake(reply):
    assistant.chat = lambda m, tools=True: {"tool_calls": [{"function": {"name": "gpu"}}, {"function": {"name": "rm"}}]} if tools else {"content": reply}
    assistant.CACHE.clear()
    return assistant.answer("gpu?", {"last": [], "history": []})
assert fake("You have Intel UHD Graphics.") == "You have Intel UHD Graphics."
assert "9999" not in fake("You have 9999 GB of video memory.")
print("PASS: parsers, tool calling, grounding check")
# Windows parsers with sample PowerShell data
import tools_win
G = 1024**3
S = {"modules": [{"Capacity": 8*G, "Speed": 3200}], "arrays": [{"MemoryDevices": 2, "MaxCapacityEx": 32*1024**2}],
     "disks": [{"FriendlyName": "Demo", "MediaType": "SSD", "BusType": "NVMe", "Size": 512*G}]}
tools_win.query = lambda k: S.get(k, [])
w = tools_win.memory_slots()
assert (w["slots_total"], w["slots_used"], w["installed_gb"], w["board_max_gb"]) == (2, 1, 8, 32)
assert tools_win.disks()["disks"][0]["type"] == "NVMe SSD"
assert "error" in tools_win.gpu()
print("PASS: Windows parsers")
