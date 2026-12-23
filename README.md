# 🛡️ BloxGuard

A lightweight Windows parental control app for Roblox. Manage which games can be played, set daily time limits, control play schedules, and monitor Roblox activity — all from one simple application.

## ✨ Features

### 🎮 Game Blocking
- Block specific Roblox games using their Place IDs.
- Automatically detect when a blocked game is joined.
- Close Roblox when a blocked game is detected.
- Support multiple Place IDs for games with different areas or places.

### ⏳ Playtime Limits
- Set individual daily time limits for specific Roblox games.
- Set an overall daily Roblox time limit across all games.
- Automatically close Roblox when a time limit is reached.
- Prevent further play for the rest of the day after reaching a limit.
- Get warnings when 10 minutes and 5 minutes remain.
- View today's playtime for individual games.

### ⏰ Play Schedules
- Choose when Roblox is allowed to be played.
- Create multiple schedules with custom names.
- Select multiple days for each schedule.
- Set custom start and end times.
- Create different schedules for weekdays and weekends.
- Edit, enable, disable, or delete schedules.
- Automatically close Roblox outside allowed hours.

### 🎁 Extra Playtime
- Grant additional playtime without changing normal daily limits.
- Quick options for 15, 30, and 60 extra minutes.
- Set a custom amount of extra time.
- Grant extra time for all Roblox games or a specific game.
- Require the parent password before granting extra time.
- Extra allowances automatically reset at midnight.

### 🔒 Protection & Convenience
- Runs quietly in the Windows system tray.
- Option to start automatically with Windows.
- Password protection for important settings and actions.
- Background monitoring without needing to keep the main window open.

## 📸 Screenshots

<img width="1435" height="830" alt="image" src="https://github.com/user-attachments/assets/f9c5f9a3-4056-4faf-8d7c-a7f10e9fe2bf" />



<img width="1439" height="840" alt="image" src="https://github.com/user-attachments/assets/cf6fd7b8-c6b1-4a8a-98fb-a900cf05829c" />



<img width="1439" height="849" alt="image" src="https://github.com/user-attachments/assets/1cfb5613-23b4-4c41-b616-962ba8fcf8b4" />




## 🚀 Getting Started

1. Download the latest BloxGuard release.
2. Run `BloxGuard.exe`.
3. Configure your blocked games and time limits.
4. Set up your play schedules.
5. Let BloxGuard monitor Roblox in the background.

## 🎮 How to Find a Roblox Place ID

1. Open the Roblox game you want to manage.
2. Copy its URL.

Example:

`https://www.roblox.com/games/123456/Example-Game`

The Place ID is `123456`.

You can use multiple Place IDs separated by commas when a game has multiple areas.

## 🛠️ Building From Source

BloxGuard is built with Python 3.

To build the executable:

1. Download or clone this repository.
2. Open the project folder.
3. Run `Build_EXE.bat`.
4. Find the generated executable inside the `dist` folder.

## ⚠️ Limitations

- Game detection relies on Roblox log files.
- A game may begin loading before BloxGuard detects it and closes Roblox.
- Roblox updates may change its log format and affect detection.
- Like most software running on a user's Windows account, BloxGuard cannot guarantee tamper-proof enforcement.
- Windows may display an unknown publisher warning because the executable is not code-signed.
- BloxGuard is an independent project and is not affiliated with or endorsed by Roblox.

## ⭐ Support the Project

If you find BloxGuard useful, consider giving the repository a **star ⭐** on GitHub!

It helps support the project and encourages further development.

🐛 Found a bug? Open an issue.

💡 Have an idea? Suggest a feature.

Every bit of support is appreciated!

---

Made with ❤️ for safer Roblox gaming.
