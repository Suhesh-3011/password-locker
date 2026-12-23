# Password Locker

A desktop app for Windows, Mac and Linux that keeps all your passwords in one place, encrypted on your own device. It is a native app: no browser, no server, no account, and no internet connection needed.

## Get the app

Every push builds the app for all three systems. Open the **Actions** tab on GitHub, pick the latest successful **Build** run, and download your system's version under **Artifacts** (you need to be signed in to GitHub). Versions tagged `v…` are also on the **Releases** page.

- **Windows:** unzip and double-click `Password-Locker-Windows.exe`.
- **Mac (Apple silicon):** unzip and drag **Password Locker** to Applications.
- **Linux:** unpack and run `password-locker`.

The app isn't code-signed, so Windows and Mac warn you the first time. On Windows choose **More info → Run anyway**. On Mac, try to open it once, then go to **System Settings → Privacy & Security → Open Anyway**.

**Or run it from source.** With Python 3.10 or newer installed, double-click `start-windows.bat` or run `./start-mac-linux.sh`. The first run downloads what it needs.

## Move from the old web version

The old version kept your passwords inside your browser, where this app can't reach them. Move them once:

1. Open the old version and unlock it. If you installed it as an app or already have it open, use that. If you used `index.html` directly, open `legacy-web/index.html` in the same browser.
2. Go to **Settings → Download backup**.
3. In the new app, click **Restore from backup…** and pick that file. Your master password stays the same.
4. When everything is there, delete the locker from the old version.

If the old version comes up empty, stop and don't delete anything: you may be in a different browser from the one you used. If you moved the old `index.html`, some browsers also need it back in its original place. `git show 516f145:index.html` recovers it.

## What it does

- Search, categories and favorites.
- Shows weak and reused passwords, checked on your device.
- Keeps an entry's last 10 passwords when you change it.
- Password generator.
- Imports passwords exported from Chrome, Edge, Firefox and Safari (**Settings → Import and backup**), and offers to delete the unencrypted export afterwards.

| Shortcut (⌘ on Mac) | |
| --- | --- |
| Ctrl+N / Ctrl+E | Add / edit |
| Ctrl+F | Search |
| Ctrl+Shift+C / Ctrl+B | Copy password / username |
| Ctrl+G | Generator |
| Ctrl+L | Lock |

## Security

- Passwords are encrypted with AES-256-GCM. The key comes from your master password through PBKDF2-SHA256 with 600,000 iterations.
- The app makes no network connections. **Open** hands a website address to your browser.
- **A forgotten master password can't be recovered.** No one can reset it.
- It locks itself when idle (5 minutes by default), and that includes time your computer was asleep.
- Copied passwords are cleared from the clipboard after 30 seconds, and when you lock or close the app.
- Backups stay encrypted. To restore one, you need the master password it was made with.

Your locker is one encrypted file, `locker.json`. **Settings → General** shows where it is. Save a backup regularly: if you lose that file, you lose your passwords.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
pyinstaller packaging/password-locker.spec
```
