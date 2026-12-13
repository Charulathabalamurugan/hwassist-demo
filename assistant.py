import json, os, re, urllib.request
from tools import TOOLS, available

CACHE = {}

def get(name):
    if name not in CACHE: CACHE[name] = TOOLS[name]()
    return CACHE[name]

ROUTES = {r"upgrade|add .*ram|more ram|slot": ["memory", "memory_slots"], r"\bram\b|memory": ["memory"],
          r"ssd|nvme|hdd|disk|storage|drive": ["disks"], r"gpu|graphics|video card": ["gpu"], r"cpu|processor|cores?\b": ["cpu"]}

def pick(question, last):
    ql = question.lower()
    for rx, names in ROUTES.items():
        if re.search(rx, ql): return names
    return last if re.search(r"\b(it|that|those|again)\b", ql) else []

def render(name, d):
    if d.get("error"): return f"I don't know: {d['error']}."
    if name == "cpu": return f"CPU: {d['model'] or 'unknown'}, {d['cores'] or 'unknown'} cores, {d['logical_cpus'] or 'unknown'} logical CPUs."
    if name == "memory": return f"Usable RAM: {d['usable_ram_gb']} GB." if d["usable_ram_gb"] else "I don't know your RAM size."
    if name == "gpu": return "GPU: " + ("; ".join(d["gpus"]) or "none found on the PCI bus") + "."
    if name == "disks": return "\n".join(f"{x['name']}: {x['type']}, {x['size_gb']} GB, {x['model']}" for x in d["disks"]) or "No disks found."
    free = d["slots_total"] - d["slots_used"]
    return (f"{d['installed_gb']} GB installed, {d['slots_used']} of {d['slots_total']} slots used ({free} free). Speed: {', '.join(d['speeds']) or 'unknown'}. "
            f"Board reports a maximum of {d['board_max_gb'] or 'unknown'} GB. Check the laptop manual: soldered RAM and firmware data can mislead.")

def chat(messages, tools=True):
    body = {"model": os.environ["OLLAMA_MODEL"], "messages": messages, "stream": False, "options": {"temperature": 0}}
    if tools: body["tools"] = [{"type": "function", "function": {"name": n, "description": f"Read {n} info", "parameters": {"type": "object", "properties": {}}}} for n in available()]
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=120))["message"]

def llm_answer(question, history):
    msgs = [{"role": "system", "content": "Answer only from tool results. Call tools first. If data is missing say you don't know."}, *history, {"role": "user", "content": question}]
    first = chat(msgs)
    calls = [c["function"]["name"] for c in first.get("tool_calls") or []]
    calls = [c for c in calls if c in TOOLS]  # allow-list; model arguments are ignored
    if not calls: return None
    data = {c: get(c) for c in calls}
    msgs += [first] + [{"role": "tool", "content": json.dumps(data[c])} for c in calls]
    text = chat(msgs, tools=False)["content"]
    nums = lambda s: set(re.findall(r"\d+(?:\.\d+)?", s))
    return text if text and nums(text) <= nums(json.dumps(data) + question) else None  # grounding check

def answer(question, state):
    names = pick(question, state["last"])
    text = None
    if os.getenv("OLLAMA_MODEL"):
        try: text = llm_answer(question, state["history"][-6:])
        except Exception: pass
    if not text:
        text = "\n".join(render(n, get(n)) for n in names) or "I don't know. Ask about CPU, RAM, upgrades, disks or GPU."
    state["last"] = names or state["last"]
    state["history"] += [{"role": "user", "content": question}, {"role": "assistant", "content": text}]
    return text

def main():
    state = {"last": [], "history": []}
    print("Hardware assistant. Type 'exit' to quit.")
    while True:
        try: question = input("> ").strip()
        except (EOFError, KeyboardInterrupt): break
        if question.lower() in ("exit", "quit"): break
        if question: print(answer(question, state))

if __name__ == "__main__": main()
