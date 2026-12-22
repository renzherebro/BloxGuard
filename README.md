# 🛡️ BloxGuard

A lightweight Windows parental control app for Roblox. Block specific games or set daily playtime limits for each game using their Roblox Place IDs.

> ✅ **Status:** Tested on Windows and working.

## 🎮 Features

- 🚫 **Game Blocking** – Automatically closes Roblox when a blocked game is detected.
- ⏱️ **Daily Time Limits** – Set a separate daily playtime limit for each game.
- 🔔 **Time Warnings** – Get warnings when 10 or 5 minutes remain, and when time is up.
- 🛑 **Automatic Blocking** – Closes Roblox when a game's time limit is reached and prevents rejoining that game for the rest of the day.
- 🌙 **Daily Reset** – Playtime automatically resets at midnight using your computer's local time.
- 📊 **Playtime Tracking** – See how much time has been spent playing each game today.
- 📥 **System Tray** – Runs quietly in the background without staying on your taskbar.
- 🚀 **Windows Startup** – Optionally starts automatically when you turn on your PC.
- 🔐 **Password Protection** – Requires a password to manage games, stop monitoring or exit the application.

## 📸 Screenshots

<img width="858" height="609" alt="image" src="https://github.com/user-attachments/assets/cbd32009-b5b4-443c-937a-f88167b8cb3d" />


<img width="853" height="602" alt="image" src="https://github.com/user-attachments/assets/5d66c276-4efc-45cf-8951-226e8986be11" />


<img width="854" height="605" alt="image" src="https://github.com/user-attachments/assets/b910d01d-8c44-4036-8b54-e5f8abc1888f" />




## 📦 Installation & Build

**Requirements:**
- Windows
- Python 3
- Internet connection for building.

### Steps

1. Download and extract the project.
2. Move it to a simple folder, such as `C:\BloxGuard`.
3. Run `Build_EXE.bat`.
4. Once the build finishes, open `dist\BloxGuard.exe`.

## 🚀 How to Use

1. Launch BloxGuard.
2. Create a password on first launch.
3. Open **Game Management**.
4. Click **+ Add Game**.
5. Enter the Roblox game's name and Place ID.
6. Set a daily time limit in minutes, or leave it empty to block the game.
7. Close the window. BloxGuard will continue monitoring Roblox from the system tray.

### 🔎 Finding a Game's Place ID

Open the Roblox game page and look at its URL.

Example:

`https://www.roblox.com/games/123456/Example-Game`

The Place ID is `123456`.

For games with multiple areas, you can add multiple Place IDs separated by commas.

Use **Edit**, **Block/Unblock** or **Remove** to manage your games.

## ⚠️ Limitations

- Game detection relies on Roblox log files, so a game may start loading before Roblox closes.
- Roblox updates could potentially affect game detection.
- Someone with sufficient access to Windows can end the application through Task Manager or change the computer's clock.
- Windows may display an unknown publisher warning because the application is not digitally signed.

## ⭐ Support BloxGuard

If you find BloxGuard useful, consider giving the project a **star ⭐ on GitHub**!

Your support helps the project gain visibility and motivates further development.

- 🐛 **Found a bug?** Open an issue and report it.
- 💡 **Have an idea?** Feature suggestions and improvements are always welcome.
- ❤️ **Enjoying BloxGuard?** Give it a star to show your support!

**Thanks for supporting BloxGuard!**

---

<sub>BloxGuard is an independent project and is not affiliated with, endorsed by, or sponsored by Roblox Corporation.</sub>
