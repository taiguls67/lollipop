# Lollipop

<p align="center">
  <img src="https://img.shields.io/github/v/release/taiguls67/lollipop?include_prereleases&label=release" alt="Latest release">
  <img src="https://img.shields.io/badge/platform-Windows-blue" alt="Platform: Windows">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/languages-6-brightgreen" alt="Available in 6 languages">
</p>

<p align="center">
  <strong>Organize · Upload · Download · Verify</strong>
</p>

Lollipop is a desktop file archive manager for Discord. It uploads files as
chunked Discord attachments, maintains a searchable local SQLite index, and
reconstructs and verifies downloaded files with SHA-256.

> [!IMPORTANT]
> Discord is not permanent storage. Keep the local database and message history:
> it maps archive entries to the Discord messages needed for downloads.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Usage](#usage)
- [Encryption](#encryption)
- [Files and privacy](#files-and-privacy)
- [Languages](#languages)
- [Run from source](#run-from-source)
- [Tests](#tests)

## Features

- Chunked uploads of files and complete folder hierarchies
- Resumable uploads with SHA-256 verification
- Searchable local archive index with tags and Discord channel details
- Nested folders, folder colors, file colors, rename, move, and delete actions
- Streaming downloads and folder exports
- Optional AES-256-GCM encryption for individual files
- Windows DPAPI-protected secret storage
- Upload history with status, progress, speed, and error details
- File, folder, and archive synchronization actions
- `Ctrl+F` quick search in both desktop interfaces

## Requirements

- Windows, Linux, or another Python-supported desktop environment
- Python 3.10 or later
- A Discord bot in a private server/channel
- A Discord bot token and target channel ID

The bot needs the following permissions:

- **View Channel**
- **Read Message History**
- **Send Messages**
- **Attach Files**
- **Manage Messages** for remote deletion

Discord attachment limits and Discord's service rules still apply. The 8 MiB
chunking feature does not provide unlimited or permanent storage.

## Installation

Clone the repository and install the project in editable mode:

```powershell
git clone https://github.com/taiguls67/lollipop.git
cd lollipop
python -m pip install -e .
python -m lollipop
```

The `PySide6-Essentials` Qt interface is installed automatically.

## Getting started

1. Create or select a Discord application and bot in the
   [Discord Developer Portal](https://discord.com/developers/applications).
2. Invite the bot to a private server and grant the permissions above.
3. Copy the bot token and target channel ID.
4. Open **Lollipop**, enter the credentials in **Bot settings**, and save them.
5. Upload files or folders, optionally choose encryption, and synchronize the
   archive from Discord.

Bot credentials can also be supplied through environment variables:

```powershell
$env:LOLLIPOP_DISCORD_TOKEN="your-bot-token"
$env:LOLLIPOP_CHANNEL_ID="your-channel-id"
python -m lollipop
```

Environment variables take precedence over saved credentials.

## Usage

- Use **Choose files** or **Choose folder**, then **Upload**.
- Add an optional tag to the upload batch.
- Choose a destination folder before or while uploading.
- Press `Ctrl+F` to focus archive search.
- Use **Sync archive** to rebuild the index from the configured Discord
  channel.
- Select a file and choose **Download selected** to reconstruct and verify it.
- Open a folder and use **Download folder** to export its complete hierarchy.
- Resume incomplete uploads when the original source file is available.
- Use **Upload history** to inspect progress and errors.
- Remove or clear the local index independently from Discord data.
- Delete remote Discord messages only after confirmation.

Right-click folders or files to rename, move, color, or manage archive entries.
Drag files and subfolders onto destination folders to move them. Folder sizes
include nested folders.

## Encryption

Lollipop can encrypt each selected file separately with AES-256-GCM and a
password-derived key using PBKDF2-HMAC-SHA256.

- Passwords are never inserted into Discord markers.
- On Windows, DPAPI can protect an explicitly saved password.
- Without Windows DPAPI or a session password, interrupted uploads cannot be
  resumed after the app closes.
- Keep the password or the original Windows account/database. A lost password
  cannot be recovered.

## Files and privacy

- **Windows:** `%LOCALAPPDATA%\Lollipop`
- **Other platforms:** `~/.local/share/Lollipop`

The local SQLite database stores file names, tags, hashes, Discord message IDs,
folder structure, colors, and paths. Persistent bot settings and saved passwords
are stored separately when supported.

Lollipop does not store uploaded file contents in the SQLite database.

## Languages

The interface supports:

- Italian
- English
- Spanish
- French
- German
- Portuguese

The selected language is saved and restored automatically.

## Run from source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -m lollipop
```

## Tests

Run the test suite from the project directory:

```powershell
python -m unittest discover -s tests -v
```
