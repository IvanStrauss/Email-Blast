# MailBlast

A simple desktop app for sending HTML emails with attachments to multiple recipients.

## Features

- HTML or plain-text body with preview
- Multiple recipients (type, paste, or load from a .txt/.csv)
- File attachments
- Gmail support (app password required)

## Run

    python "Automation Email.py"

## Notes

- Gmail requires an App Password (2-Step Verification must be on).
- Outlook.com and Microsoft 365 password login is blocked by Microsoft.
- Credentials are never saved by the app.

========================================================================================================================================================================

How to get the App password for your email.

Get the App Password (required):

Sign in as testphasetest43@gmail.com(the email account you are using)
Go to myaccount.google.com/security and turn on 2-Step Verification(Need this 2-step Verification to turn on)
Go to myaccount.google.com/apppasswords
Name it Python Email and click Create
Copy the 16-character code Google shows
Run the script, and right-click in the terminal to paste it at the prompt, then press Enter(use this App Password as your passowrd in this code.)

=======================================================================================================================================================================

How to create a .bat file

1. Create the file

Open Notepad, paste this, and save it as Run Email Sender.bat in the same folder as your script. In the Save dialog, set Save as type to All files so it doesn't become .bat.txt.

bat
@echo off
cd /d "%~dp0"
start "" pythonw "Automation Email.py"
cd /d "%~dp0" switches to the folder the .bat is in, so it works no matter where you launch it from.
pythonw runs the app without leaving a black console window open.
Change Automation Email.py if your script has a different name.

2. Double-click it to launch the app

3. Put it on your desktop (optional)

Right-click Run Email Sender.bat, choose Show more options → Send to → Desktop (create shortcut). Keep the original .bat in the script's folder, because the shortcut points to it. Move the .bat itself instead of copying it, or it will look for the script in the wrong place.

If you want the .bat to work from anywhere, use full paths instead:

bat
@echo off
cd /d "C:\Users\Ivan\Desktop\Automation Email"
start "" pythonw "Automation Email.py"

If nothing opens, use this version, which keeps the window open so you can read any error:

bat
@echo off
cd /d "%~dp0"
python "Automation Email.py"
pause

If it says python or pythonw is not recognized, Python isn't on your PATH. Run where python in PowerShell and put the full path it prints in front of the command, for example "C:\Users\Ivan\AppData\Local\Programs\Python\Python313\pythonw.exe" "Automation Email.py".

Custom icon: a .bat can't have its own icon, but the shortcut you create can. Right-click the shortcut, choose Properties → Change Icon, and pick one.

=======================================================================================================================================================================

Sending through Multiple emails

What changed:

The To field is now a multi-line box. Put one address per line, or separate them with commas or semicolons. You can paste a whole list at once.
Live counter next to the box, for example 15 recipients. It turns red and shows (2 invalid) if an address looks wrong. Duplicates are removed automatically.
Load from file... reads a .txt or .csv file and pulls out every email address in it.
Send mode dropdown:
Send individually (default): each person gets their own email, and nobody sees the other addresses. It waits 1 second between emails, so 20 recipients take about 20 seconds.
BCC: one email goes out, and recipients can't see each other.
To: one email where everyone sees all the addresses.
Progress: the status line shows Sending 7 of 15: name@example.com.
Confirmation: before sending to more than one person, it asks you to confirm the number of recipients.
Failures: if some addresses fail, it reports how many were sent and which ones failed, instead of stopping silently.

Things to know:

Gmail limits personal accounts to roughly 500 recipients per day, so 10 to 20 is fine.
Sending the same message to many people from a new account raises the chance of landing in spam. Individual mode with a real subject and a few full sentences helps, and so does asking recipients to click Not spam.
Replace your existing Automation Email.py with this file. The .bat launcher doesn't need to change.
