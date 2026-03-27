# keyboard_mouse_CTRL.py (Enhanced Version)
import pyautogui
import asyncio
import sys
from datetime import datetime
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController
from typing import List
from livekit.agents import function_tool
import pyperclip
import os

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

class SafeController:
    def __init__(self):
        self.active = False
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        self.valid_keys = set("abcdefghijklmnopqrstuvwxyz0123456789")
        self.special_keys = {
            "enter": Key.enter, "space": Key.space, "tab": Key.tab,
            "shift": Key.shift, "ctrl": Key.ctrl, "control": Key.ctrl,
            "alt": Key.alt, "esc": Key.esc, "backspace": Key.backspace,
            "delete": Key.delete, "up": Key.up, "down": Key.down,
            "left": Key.left, "right": Key.right, "caps_lock": Key.caps_lock,
            "cmd": Key.cmd, "win": Key.cmd, "home": Key.home, "end": Key.end,
            "page_up": Key.page_up, "page_down": Key.page_down,
            "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
            "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
            "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
            "insert": Key.insert, "print_screen": Key.print_screen
        }

    def resolve_key(self, key: str):
        k_lower = key.lower()
        if k_lower in self.special_keys:
            return self.special_keys[k_lower]
        elif k_lower in self.valid_keys:
            return k_lower
        else:
            raise ValueError(f"Invalid key: {key}")

    def log(self, action: str):
        with open("control_log.txt","a",encoding="utf-8") as f:
            f.write(f"{datetime.now()}: {action}\n")

    def activate(self, token=None):
        if token != "my_secret_token": return
        self.active = True
        self.log("Controller activated.")

    def deactivate(self):
        self.active = False
        self.log("Controller deactivated.")

    def is_active(self):
        return self.active

    # --------------- Mouse ----------------
    async def move_cursor(self, direction: str, distance: int = 100):
        if not self.is_active(): return "Controller inactive"
        x, y = self.mouse.position
        if direction=="left": self.mouse.position = (x-distance,y)
        elif direction=="right": self.mouse.position = (x+distance,y)
        elif direction=="up": self.mouse.position = (x,y-distance)
        elif direction=="down": self.mouse.position = (x,y+distance)
        await asyncio.sleep(0.2)
        self.log(f"Mouse moved {direction}")
        return f"Moved {direction}"

    async def mouse_click(self, button: str="left"):
        if not self.is_active(): return "Controller inactive"
        if button=="left": self.mouse.click(Button.left,1)
        elif button=="right": self.mouse.click(Button.right,1)
        elif button=="double": self.mouse.click(Button.left,2)
        await asyncio.sleep(0.2)
        self.log(f"Mouse click {button}")
        return f"{button} click"

    async def scroll_cursor(self, direction: str, amount: int=10):
        if not self.is_active(): return "Controller inactive"
        pyautogui.scroll(amount if direction=="up" else -amount)
        await asyncio.sleep(0.2)
        self.log(f"Scrolled {direction}")
        return f"Scrolled {direction}"

    # --------------- Typing ----------------
    async def type_text(self,text:str):
        if not self.is_active(): return "Controller inactive"
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl","v")
        await asyncio.sleep(0.2)
        self.log(f"Typed: {text}")
        return f"Typed: {text}"

    async def press_key(self,key:str):
        if not self.is_active(): return "Controller inactive"
        try:
            k = self.resolve_key(key)
            for attempt in range(2):  # retry once if failed
                try:
                    self.keyboard.press(k)
                    self.keyboard.release(k)
                    await asyncio.sleep(0.2)
                    self.log(f"Pressed {key}")
                    return f"Key {key} pressed"
                except: continue
        except ValueError:
            return f"Invalid key: {key}"

    async def press_hotkey(self, keys: List[str]):
        if not self.is_active(): return "Controller inactive"
        resolved = [self.resolve_key(k) for k in keys]
        for attempt in range(2):
            try:
                for k in resolved: self.keyboard.press(k)
                for k in reversed(resolved): self.keyboard.release(k)
                await asyncio.sleep(0.3)
                self.log(f"Hotkey {'+'.join(keys)} pressed")
                return f"Hotkey {'+'.join(keys)} pressed"
            except: continue
        return f"Hotkey {'+'.join(keys)} failed"

    # --------------- Volume ----------------
    async def control_volume(self, action:str):
        if not self.is_active(): return "Controller inactive"
        if action=="up": pyautogui.press("volumeup")
        elif action=="down": pyautogui.press("volumedown")
        elif action=="mute": pyautogui.press("volumemute")
        await asyncio.sleep(0.2)
        self.log(f"Volume {action}")
        return f"Volume {action}"

    # --------------- Swipe -----------------
    async def swipe_gesture(self,direction:str):
        if not self.is_active(): return "Controller inactive"
        w,h = pyautogui.size()
        x,y = w//2,h//2
        try:
            if direction=="up": pyautogui.dragTo(x,y-200,duration=0.4)
            elif direction=="down": pyautogui.dragTo(x,y+200,duration=0.4)
            elif direction=="left": pyautogui.dragTo(x-200,y,duration=0.4)
            elif direction=="right": pyautogui.dragTo(x+200,y,duration=0.4)
        except: pass
        await asyncio.sleep(0.3)
        self.log(f"Swipe {direction}")
        return f"Swipe {direction}"

    # --------------- Start Menu --------------
    async def open_start_menu(self):
        if not self.is_active(): return "Controller inactive"
        self.keyboard.press(Key.cmd)
        self.keyboard.release(Key.cmd)
        await asyncio.sleep(0.2)
        self.log("Opened Start Menu")
        return "Start Menu opened"

    # --------------- Minimize/Close All Windows --------------
    async def minimize_all_windows(self):
        if not self.is_active(): return "Controller inactive"
        pyautogui.hotkey("win","d")
        await asyncio.sleep(0.3)
        self.log("All windows minimized")
        return "All windows minimized"

    async def close_all_apps(self):
        if not self.is_active(): return "Controller inactive"
        pyautogui.hotkey("alt","f4")
        await asyncio.sleep(0.3)
        self.log("All apps closed")
        return "All apps closed"

# ----------------- Wrappers -----------------
controller = SafeController()

async def with_temp_activation(fn,*args,**kwargs):
    controller.activate("my_secret_token")
    result = await fn(*args,**kwargs)
    await asyncio.sleep(0.2)
    controller.deactivate()
    return result

@function_tool
async def move_cursor_tool(direction:str,distance:int=100): return await with_temp_activation(controller.move_cursor,direction,distance)
@function_tool
async def mouse_click_tool(button:str="left"): return await with_temp_activation(controller.mouse_click,button)
@function_tool
async def scroll_cursor_tool(direction:str,amount:int=10): return await with_temp_activation(controller.scroll_cursor,direction,amount)
@function_tool
async def type_text_tool(text:str): return await with_temp_activation(controller.type_text,text)
@function_tool
async def press_key_tool(key:str): return await with_temp_activation(controller.press_key,key)
@function_tool
async def press_hotkey_tool(keys:List[str]): return await with_temp_activation(controller.press_hotkey,keys)
@function_tool
async def control_volume_tool(action:str): return await with_temp_activation(controller.control_volume,action)
@function_tool
async def swipe_gesture_tool(direction:str): return await with_temp_activation(controller.swipe_gesture,direction)
@function_tool
async def open_start_menu_tool(): return await with_temp_activation(controller.open_start_menu)
@function_tool
async def minimize_all_windows_tool(): return await with_temp_activation(controller.minimize_all_windows)
@function_tool
async def close_all_apps_tool(): return await with_temp_activation(controller.close_all_apps)