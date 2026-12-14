# Google Drive backup (encrypted)

Important documents from Google Drive (IDs, insurance, medical records, deeds, wills, and so on),
copied to the prepper drive and **encrypted with a password**. If the drive is lost, nobody
can read them without the password.

| What | |
|---|---|
| `encrypted/` | The backup. File names and contents are both encrypted, so it looks like random names |
| `.old/` (inside the backup) | Earlier versions of changed files, and files deleted from Google Drive, by date |
| `LAST-SYNC.txt` | When the last backup ran |
| `open-documents.command` | **Mac / Linux:** asks for the password, then shows the documents in a browser |
| `open-documents.bat` | **Windows:** the same |
| `scripts/sync_gdrive.py` | Makes and updates the backup (runs on the Mac) |
| `scripts/folders.txt` | Which Google Drive folders to back up |

## Reading the documents (offline, any computer)

1. Double-click `open-documents.command` (Mac/Linux) or `open-documents.bat` (Windows).
2. Type the backup password.
3. Press Enter. The documents open in the browser at http://127.0.0.1:47082/. Click a file to open
   or download it. Close the window when you're done.

- **Copy everything out decrypted** (e.g. onto a new computer): type `c` instead of pressing
  Enter, and choose a folder. Old versions in `.old/` are left out.
- **Nothing decrypted is saved** while browsing. Files you download from the browser are saved
  wherever the browser puts them, unencrypted.
- Only that computer can see the documents. The page isn't shared to the network, unlike the
  map and Wikipedia.
- The program that does the decrypting (rclone) is kept on the drive for each platform in
  `tools/apps/`, so no internet is needed.
- Google Docs, Sheets and Slides are saved as **PDF**, so they open anywhere but can't be edited.
  Uploaded files (scans, Word files, photos) are saved as they are.

> **The password can't be recovered.** Without it the backup is unreadable. Keep it in your
> password manager, and somewhere family members can find it (with the will, in a safe).

## Setting it up (on the Mac, once)

```bash
brew install rclone
python3 gdrive/scripts/sync_gdrive.py setup
```

1. **Sign in:** a browser window opens to sign in to Google and allow **read-only** access. The
   script can't change or delete anything in Google Drive. The sign-in is saved in rclone's
   config file (`~/.config/rclone/rclone.conf`).
2. **Choose the backup password:** it's saved in the Mac's Keychain (item `prepper-vault`,
   account `gdrive-backup`), so backups run without asking.
3. **Choose folders:** list them with `python3 gdrive/scripts/sync_gdrive.py list` (and
   `list "Folder"` to look inside one). Add their paths to [`scripts/folders.txt`](scripts/folders.txt),
   one per line.
4. **Back up:**
   ```bash
   python3 gdrive/scripts/sync_gdrive.py --dry-run    # what would be copied
   python3 gdrive/scripts/sync_gdrive.py              # do it
   ```

## Keeping it up to date

Run `python3 gdrive/scripts/sync_gdrive.py` with the drive plugged in. It also runs as part of
`python3 tools/sync-to-drive.py fetch`. Each run:
- copies new and changed files,
- moves the previous version of a changed file, and any file deleted from Google Drive, to
  `.old/<date and time>/` inside the backup. Nothing is ever really lost.

`.old/` grows over time. To prune it, open the documents, copy out anything you want from
`.old/`, then on the Mac (with the drive plugged in) delete old dates. This command lists them first:

```bash
python3 gdrive/scripts/sync_gdrive.py list    # (Google side)
# Backup side, using the Keychain password:
RCLONE_CRYPT_REMOTE="/Volumes/SSK Drive/gdrive/encrypted" \
RCLONE_CRYPT_PASSWORD="$(security find-generic-password -s prepper-vault -a gdrive-backup -w | rclone obscure -)" \
  rclone lsf :crypt:.old/
# then:  ... rclone purge ":crypt:.old/2026-12-07_0830"
```

## Notes

- **Shared with you, not owned by you:** in Google Drive, right-click it → Organize → Add shortcut →
  My Drive, then list the shortcut's path in `folders.txt`.
- **Long file names:** encrypted names are longer, and the drive (exFAT) allows 255 characters. Names
  over about 140 characters fail with an error. Rename them in Google Drive.
- **Very large Google Docs** (over about 10 MB when exported) can fail to export. Google limits this.
- **`folders.txt` is copied to the drive unencrypted**, so its folder names can be read.
- **Changing the password:** make a new backup. Rename `encrypted/` to `encrypted-old/`, change the
  Keychain item, run the sync, then delete `encrypted-old/`.
- **Encryption:** rclone crypt (XSalsa20-Poly1305 contents, EME names), with the password run through scrypt.
  See https://rclone.org/crypt/.
