import asyncio
from Jarvis_window_CTRL import open_app, folder_file

async def main():
    print(await open_app("start menu"))
    print(await open_app("settings"))
    print(await folder_file("open folder Documents"))
    print(await folder_file("open folder Downloads"))

asyncio.run(main())
