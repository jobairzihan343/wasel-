# test_memory.py
# এই file টা আপনার Jarvis folder-এ রাখুন এবং run করুন
# python test_memory.py

import json
import os
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(BASE_DIR, "commands.json")

def load_commands():
    if not os.path.exists(MEMORY_FILE):
        return {}
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_commands(commands):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(commands, f, indent=4, ensure_ascii=False)

def add_command(name, steps):
    commands = load_commands()
    commands[name.strip().lower()] = steps
    save_commands(commands)
    print(f"✅ Saved: '{name}' → {steps}")
    print(f"📁 File: {MEMORY_FILE}")

def list_commands():
    commands = load_commands()
    if not commands:
        print("❌ No commands saved.")
        return
    print(f"\n📋 Saved commands ({len(commands)}):")
    for name, steps in commands.items():
        print(f"  • '{name}':")
        for s in steps:
            print(f"      - {s}")

# ── Test ──────────────────────────────────────────
print("=== Jarvis Memory Test ===\n")

# Test 1: Save
add_command("open my web", [
    "open_start_menu",
    "open_chrome",
    "open_new_tab"
])

# Test 2: Save with URL
add_command("open youtube", [
    "open_start_menu",
    "open_chrome",
    "open_new_tab",
    "open_url:https://youtube.com"
])

# Test 3: List
list_commands()

# Test 4: File check
print(f"\n📁 commands.json exists: {os.path.exists(MEMORY_FILE)}")
print(f"📁 Location: {MEMORY_FILE}")