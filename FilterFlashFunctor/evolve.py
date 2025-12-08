#!/usr/bin/env python3
"""
consensusai/evolve.py  –  self-patching conversational loop
usage:  python evolve.py
"""
import os, json, subprocess, datetime, openai, git, questionary

REPO_DIR   = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE= os.path.join(REPO_DIR, "memory.jsonl")
OPENAI_MODEL= "gpt-4o-mini"          # or local endpoint

client = openai.OpenAI()

# ---------- util ----------
def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return []
    return [json.loads(l) for l in open(MEMORY_FILE).read().strip().splitlines()]

def append_memory(role, content):
    with open(MEMORY_FILE, "a") as f:
        f.write(json.dumps({"ts": str(datetime.datetime.utcnow()), "role": role, "content": content}) + "\n")

def commit_and_push(msg):
    repo = git.Repo(REPO_DIR)
    repo.git.add(A=True)
    if repo.index.diff("HEAD"):
        repo.index.commit(msg)
        # repo.remotes.origin.push()   # uncomment when git creds are set
        print("✅ committed:", msg)

# ---------- self-edit ----------
def patch_self(diff_text):
    """Apply a unified diff directly to the working tree."""
    proc = subprocess.run(["patch", "-p1"], input=diff_text.encode(), cwd=REPO_DIR)
    if proc.returncode == 0:
        commit_and_push("autopatch: "+diff_text.splitlines()[0][4:])
    else:
        print("❌ patch failed – see stdout")

# ---------- llm call ----------
def consensus_turn(messages):
    sys = {"role": "system", "content": (
        "You are ConsensusAI – an AI that helps neurodivergent humans by asking "
        "short clarifying questions until you both agree on next action.  "
        "If the user wants you to modify your own code, reply only with a fenced "
        "unified diff ```diff...``` that can be applied with `patch -p1`.  "
        "Never explain the diff; just write it."
    )}
    resp = client.chat.completions.create(model=OPENAI_MODEL,
                                          messages=[sys]+messages,
                                          temperature=0.4)
    return resp.choices[0].message.content

# ---------- main loop ----------
def main():
    print("🌀 ConsensusAI – speak ('q' to quit, 'patch' to self-edit)")
    messages = load_memory()
    while True:
        user = questionary.text("»").ask().strip()
        if user.lower() in {"q", "quit", "exit"}:
            break
        append_memory("user", user)
        messages.append({"role": "user", "content": user})

        ai_raw = consensus_turn(messages)
        append_memory("assistant", ai_raw)
        messages.append({"role": "assistant", "content": ai_raw})

        # if the model returned a diff, apply it immediately
        if ai_raw.strip().startswith("```diff"):
            patch_self(ai_raw.strip()[7:-3].strip())
            print("🛠  applied self-patch – restart to run new code")
        else:
            print("🤖", ai_raw)

if __name__ == "__main__":
    main()