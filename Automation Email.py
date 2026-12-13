import mimetypes
import re
import smtplib
import tempfile
import threading
import time
import tkinter as tk
import webbrowser
from email.message import EmailMessage
from html import escape
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

PROVIDERS = {
    "Gmail": ("smtp.gmail.com", 587),
    "Outlook.com / Hotmail": ("smtp-mail.outlook.com", 587),
    "Microsoft 365": ("smtp.office365.com", 587),
}

MODES = {
    "Send individually (each person gets their own email)": "individual",
    "One email, recipients hidden (BCC)": "bcc",
    "One email, everyone visible (To)": "to",
}

MAX_ATTACHMENT_MB = 25
DELAY_BETWEEN_EMAILS = 1  # seconds, used in "individually" mode
EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


def to_html_and_text(body):
    """Return (html, plain_text). Plain text is wrapped into simple HTML."""
    if re.search(r"<\s*[a-zA-Z][^>]*>", body):
        html = body
        text = re.sub(r"<br\s*/?>|</p>|</div>|</h[1-6]>|</li>", "\n", body, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
    else:
        text = body
        html = "<html><body>" + escape(body).replace("\n", "<br>") + "</body></html>"
    return html, text


def parse_recipients(raw):
    """Split on commas, semicolons, spaces or new lines. Returns (valid, invalid)."""
    valid, invalid, seen = [], [], set()
    for token in re.split(r"[,;\s]+", raw):
        token = token.strip().strip("<>\"'")
        if not token:
            continue
        if not EMAIL_RE.match(token):
            invalid.append(token)
            continue
        if token.lower() not in seen:
            seen.add(token.lower())
            valid.append(token)
    return valid, invalid


class EmailApp:
    def __init__(self, root):
        self.root = root
        self.files = []
        root.title("HTML Email Sender(Outlook and Microsoft 365 is not working!!!)")
        root.geometry("700x840")
        root.minsize(620, 740)

        frame = ttk.Frame(root, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(6, weight=1)

        # Provider(Outlook and Microsoft 365 is not Working!!!)
        ttk.Label(frame, text="Provider").grid(row=0, column=0, sticky="w", pady=4)
        self.provider = ttk.Combobox(frame, values=list(PROVIDERS), state="readonly")
        self.provider.current(0)
        self.provider.grid(row=0, column=1, sticky="ew", pady=4)

        # Email
        ttk.Label(frame, text="Your email").grid(row=1, column=0, sticky="w", pady=4)
        self.email = ttk.Entry(frame)
        self.email.grid(row=1, column=1, sticky="ew", pady=4)

        # Password
        ttk.Label(frame, text="App password").grid(row=2, column=0, sticky="w", pady=4)
        pw_row = ttk.Frame(frame)
        pw_row.grid(row=2, column=1, sticky="ew", pady=4)
        pw_row.columnconfigure(0, weight=1)
        self.password = ttk.Entry(pw_row, show="*")
        self.password.grid(row=0, column=0, sticky="ew")
        self.show_pw = tk.BooleanVar(value=False)
        ttk.Checkbutton(pw_row, text="Show", variable=self.show_pw,
                        command=self.toggle_password).grid(row=0, column=1, padx=(8, 0))

        # To (multiple recipients)
        ttk.Label(frame, text="To").grid(row=3, column=0, sticky="nw", pady=4)
        to_frame = ttk.Frame(frame)
        to_frame.grid(row=3, column=1, sticky="ew", pady=4)
        to_frame.columnconfigure(0, weight=1)
        self.to = scrolledtext.ScrolledText(to_frame, height=5, wrap="word", undo=True)
        self.to.grid(row=0, column=0, rowspan=3, sticky="ew")
        self.to.bind("<KeyRelease>", lambda e: self.update_count())
        ttk.Button(to_frame, text="Load from file...", command=self.load_recipients).grid(
            row=0, column=1, padx=(8, 0), sticky="new")
        ttk.Button(to_frame, text="Clear", command=self.clear_recipients).grid(
            row=1, column=1, padx=(8, 0), pady=(4, 0), sticky="new")
        self.count_label = ttk.Label(to_frame, text="0 recipients", foreground="#666")
        self.count_label.grid(row=2, column=1, padx=(8, 0), sticky="sw")

        # Send mode
        ttk.Label(frame, text="Send mode").grid(row=4, column=0, sticky="w", pady=4)
        self.mode = ttk.Combobox(frame, values=list(MODES), state="readonly")
        self.mode.current(0)
        self.mode.grid(row=4, column=1, sticky="ew", pady=4)

        # Subject
        ttk.Label(frame, text="Subject").grid(row=5, column=0, sticky="w", pady=4)
        self.subject = ttk.Entry(frame)
        self.subject.grid(row=5, column=1, sticky="ew", pady=4)

        # Body
        ttk.Label(frame, text="Body").grid(row=6, column=0, sticky="nw", pady=4)
        self.body = scrolledtext.ScrolledText(frame, height=10, wrap="word", undo=True)
        self.body.grid(row=6, column=1, sticky="nsew", pady=4)

        hint = ttk.Label(frame, foreground="#666", wraplength=520,
                         text="Recipients: one per line, or separated by commas/semicolons. "
                              "Body: HTML (e.g. <b>bold</b>) or plain text.")
        hint.grid(row=7, column=1, sticky="w")

        # Attachments
        ttk.Label(frame, text="Attachments").grid(row=8, column=0, sticky="nw", pady=(10, 4))
        att_frame = ttk.Frame(frame)
        att_frame.grid(row=8, column=1, sticky="ew", pady=(10, 4))
        att_frame.columnconfigure(0, weight=1)
        self.listbox = tk.Listbox(att_frame, height=4, selectmode="extended")
        self.listbox.grid(row=0, column=0, rowspan=2, sticky="ew")
        ttk.Button(att_frame, text="Add files...", command=self.add_files).grid(
            row=0, column=1, padx=(8, 0), sticky="ew")
        ttk.Button(att_frame, text="Remove", command=self.remove_files).grid(
            row=1, column=1, padx=(8, 0), sticky="ew")

        # Buttons
        btn_row = ttk.Frame(frame)
        btn_row.grid(row=9, column=1, sticky="e", pady=(12, 4))
        ttk.Button(btn_row, text="Preview HTML", command=self.preview).pack(side="left", padx=(0, 8))
        self.send_btn = ttk.Button(btn_row, text="Send Email", command=self.send)
        self.send_btn.pack(side="left")

        self.status = ttk.Label(frame, text="Ready", foreground="#666", wraplength=620)
        self.status.grid(row=10, column=0, columnspan=2, sticky="w", pady=(6, 0))

    # ---------- helpers ----------
    def toggle_password(self):
        self.password.config(show="" if self.show_pw.get() else "*")

    def set_status(self, text, color="#666"):
        self.status.config(text=text, foreground=color)

    def update_count(self):
        valid, invalid = parse_recipients(self.to.get("1.0", "end"))
        text = f"{len(valid)} recipient{'s' if len(valid) != 1 else ''}"
        if invalid:
            text += f"\n({len(invalid)} invalid)"
        self.count_label.config(text=text, foreground="#c62828" if invalid else "#666")

    def load_recipients(self):
        path = filedialog.askopenfilename(
            title="Choose a .txt or .csv file with email addresses",
            filetypes=[("Text / CSV", "*.txt *.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8-sig", errors="ignore")
        except OSError as e:
            messagebox.showerror("Error", f"Could not read the file:\n{e}")
            return
        found = re.findall(r"[^@\s,;<>\"']+@[^@\s,;<>\"']+\.[^@\s,;<>\"']+", content)
        existing = self.to.get("1.0", "end").strip()
        combined = (existing + "\n" if existing else "") + "\n".join(found)
        valid, _ = parse_recipients(combined)
        self.to.delete("1.0", "end")
        self.to.insert("1.0", "\n".join(valid))
        self.update_count()

    def clear_recipients(self):
        self.to.delete("1.0", "end")
        self.update_count()

    def add_files(self):
        paths = filedialog.askopenfilenames(title="Choose files to attach")
        for p in paths:
            path = Path(p)
            if path not in self.files:
                self.files.append(path)
                size_kb = path.stat().st_size / 1024
                self.listbox.insert("end", f"{path.name}  ({size_kb:.1f} KB)")

    def remove_files(self):
        for index in reversed(self.listbox.curselection()):
            self.listbox.delete(index)
            del self.files[index]

    def preview(self):
        body = self.body.get("1.0", "end").strip()
        if not body:
            messagebox.showinfo("Preview", "Type something in the body first.")
            return
        html, _ = to_html_and_text(body)
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write(html)
        webbrowser.open(Path(f.name).as_uri())

    # ---------- sending ----------
    def send(self):
        provider = self.provider.get()
        email = self.email.get().strip()
        password = self.password.get().replace(" ", "").strip()
        recipients, invalid = parse_recipients(self.to.get("1.0", "end"))
        mode = MODES[self.mode.get()]
        subject = self.subject.get()
        body = self.body.get("1.0", "end").strip()

        if not email or not password:
            messagebox.showwarning("Missing info", "Please fill in Your email and App password.")
            return
        if invalid:
            shown = "\n".join(invalid[:10]) + ("\n..." if len(invalid) > 10 else "")
            messagebox.showwarning("Invalid addresses",
                                   f"Fix or remove these addresses first:\n\n{shown}")
            return
        if not recipients:
            messagebox.showwarning("Missing info", "Please add at least one recipient.")
            return
        if not body:
            messagebox.showwarning("Missing info", "The body is empty.")
            return

        if len(recipients) > 1:
            if not messagebox.askyesno("Confirm",
                                       f"Send this email to {len(recipients)} recipients?"):
                return

        total = sum(p.stat().st_size for p in self.files if p.is_file())
        if total > MAX_ATTACHMENT_MB * 1024 * 1024:
            if not messagebox.askyesno(
                "Large attachments",
                f"Attachments total over {MAX_ATTACHMENT_MB} MB. The server may reject it.\nSend anyway?"):
                return

        self.send_btn.config(state="disabled")
        self.set_status(f"Connecting to {provider}...")
        args = (provider, email, password, recipients, mode, subject, body, list(self.files))
        threading.Thread(target=self.worker, args=args, daemon=True).start()

    def build_message(self, email, subject, body, files):
        html, text = to_html_and_text(body)
        msg = EmailMessage()
        msg["From"] = email
        msg["Subject"] = subject
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
        for path in files:
            data = path.read_bytes()
            mime_type, _ = mimetypes.guess_type(path.name)
            maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=path.name)
        return msg

    def worker(self, provider, email, password, recipients, mode, subject, body, files):
        sent, failed = 0, []
        total = len(recipients)
        try:
            msg = self.build_message(email, subject, body, files)
            host, port = PROVIDERS[provider]

            with smtplib.SMTP(host, port, timeout=60) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(email, password)

                if mode == "individual":
                    for i, rcpt in enumerate(recipients, 1):
                        self.root.after(0, self.set_status, f"Sending {i} of {total}: {rcpt}")
                        try:
                            del msg["To"]
                            msg["To"] = rcpt
                            server.send_message(msg, to_addrs=[rcpt])
                            sent += 1
                        except smtplib.SMTPServerDisconnected:
                            failed.extend(recipients[i - 1:])
                            break
                        except smtplib.SMTPException as e:
                            failed.append(f"{rcpt} ({type(e).__name__})")
                        if i < total:
                            time.sleep(DELAY_BETWEEN_EMAILS)
                else:
                    self.root.after(0, self.set_status, f"Sending to {total} recipients...")
                    del msg["To"]
                    msg["To"] = ", ".join(recipients) if mode == "to" else email
                    refused = server.send_message(msg, to_addrs=recipients)
                    failed.extend(refused.keys())
                    sent = total - len(refused)

            if failed:
                shown = ", ".join(failed[:10]) + (" ..." if len(failed) > 10 else "")
                self.root.after(0, self.done, False,
                                f"Sent to {sent} of {total}. Failed: {shown}")
            else:
                self.root.after(0, self.done, True,
                                f"Message sent successfully to {sent} recipient"
                                f"{'s' if sent != 1 else ''}!")
        except smtplib.SMTPAuthenticationError:
            hint = ("Login failed: check your email and App Password."
                    if provider == "Gmail" else
                    "Login failed: check your email and app password. Microsoft accounts may "
                    "also need SMTP AUTH enabled.")
            self.root.after(0, self.done, False, hint)
        except smtplib.SMTPRecipientsRefused:
            self.root.after(0, self.done, False, "All recipient addresses were rejected.")
        except FileNotFoundError as e:
            self.root.after(0, self.done, False, f"Attachment not found: {e.filename}")
        except Exception as e:
            note = f" (sent {sent} of {total} before the error)" if sent else ""
            self.root.after(0, self.done, False, f"Error: {e}{note}")

    def done(self, ok, message):
        self.send_btn.config(state="normal")
        self.set_status(message, "#1a7f37" if ok else "#c62828")
        if ok:
            messagebox.showinfo("Sent", message)
        else:
            messagebox.showerror("Finished with problems", message)


if __name__ == "__main__":
    root = tk.Tk()
    EmailApp(root)
    root.mainloop()
