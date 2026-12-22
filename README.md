# Password Locker

Keep all your passwords in one place, encrypted on your own device. Works fully offline.

## Install it as an app (one time)

You need Python, which is already on Mac and Linux. On Windows, get it from python.org.

1. Run the launcher. On Windows, double-click `start-windows.bat`. On Mac or Linux, run `./start-mac-linux.sh`.
2. Your browser opens Password Locker. In Chrome or Edge, click the **Install** icon at the right of the address bar.
3. Close the launcher window. From now on, open **Password Locker** from your Start menu, Dock or desktop like any other app. It works without internet.

The app's data lives in the browser profile where you installed it. Use **Settings → Download backup** regularly.

Don't want to install? Double-click `index.html` to use it in a browser tab, offline. That copy keeps its own separate data, though.

## Import from your browser

Export your saved passwords from Chrome, Edge, Firefox or Safari as a CSV file. Then go to **Settings → Import from your browser → Import CSV file…**. The app shows what's new and what's already saved before importing anything. **Delete the CSV file afterwards**, because it isn't encrypted.

## Security

- Passwords are encrypted with AES-256-GCM. The key comes from your master password through PBKDF2-SHA256 with 600,000 iterations.
- Nothing is ever sent over the network. The page's security policy blocks outside connections.
- **A forgotten master password can't be recovered.** No one can reset it.
- Locks itself when idle (default 5 minutes). Copied passwords are cleared from the clipboard after 30 seconds.
- Backups stay encrypted. To restore, you need the master password the backup was made with.
