# Personio Clock Bot

Automatically clicks **Clock In at 9:00** and **Clock Out at 17:30** on working days (Mon–Fri).

Powered by **macOS launchd** — wakes the Mac from sleep at the right time.

---

## Installation

### 1. Install dependencies (already done)

```bash
cd your_folder
pip3 install -r requirements.txt
python3 -m playwright install chromium
```

### 2. First run — save the session

```bash
python3 clock_bot.py login
```

A browser window will open — log in to Personio, then press Enter in the terminal.  
The session is saved in `browser_session/` and won't be needed again.

### 3. Register launchd jobs

```bash
cp your_folder/com.user.personio.clockin.plist  ~/Library/LaunchAgents/
cp your_folder/com.user.personio.clockout.plist ~/Library/LaunchAgents/

launchctl load ~/Library/LaunchAgents/com.user.personio.clockin.plist
launchctl load ~/Library/LaunchAgents/com.user.personio.clockout.plist
```

> **Note:** launchd with `StartCalendarInterval` **wakes the Mac from sleep** automatically.  
> Jobs missed while the Mac was fully **powered off** are skipped — they only run on schedule.

### 4. Allow wake from sleep (if it doesn't work)

```bash
sudo pmset -a womp 1
```

---

## Managing the service

```bash
# Check status
launchctl list | grep personio

# Stop
launchctl unload ~/Library/LaunchAgents/com.user.personio.clockin.plist
launchctl unload ~/Library/LaunchAgents/com.user.personio.clockout.plist

# Restart (after changes)
launchctl unload ~/Library/LaunchAgents/com.user.personio.clockin.plist
launchctl load  ~/Library/LaunchAgents/com.user.personio.clockin.plist

# Run manually (for testing)
python3 your_folder/clock_bot.py in
python3 your_folder/clock_bot.py out
```

---

## Logs

| File | Description |
|---|---|
| `clock_bot.log` | Main bot log |
| `clockin_out.log` / `clockout_out.log` | launchd stdout |
| `clockin_err.log` / `clockout_err.log` | launchd stderr |
| `error_in_*.png` / `error_out_*.png` | Screenshots on failure |

---

## Changing the schedule

Edit `com.user.personio.clockin.plist` or `com.user.personio.clockout.plist`, then reload:

```bash
launchctl unload ~/Library/LaunchAgents/com.user.personio.clockin.plist
launchctl load  ~/Library/LaunchAgents/com.user.personio.clockin.plist
```

---

## If the session expires

The bot will open the browser and wait 2 minutes for you to log in manually.  
Or reset the session entirely:

```bash
rm -rf your_folder/browser_session
python3 clock_bot.py login
```
