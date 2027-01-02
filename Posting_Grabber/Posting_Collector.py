#!/usr/bin/env python3
"""Grab a job posting and drop it into the Job Posting Intelligence Engine prompt.

Just run it:  py Posting_Collector.py   (opens a window)

UI dependency: py -m pip install ttkbootstrap
Other dependencies: scrapling[fetchers], keyring, and the engine_llm module.

CHANGELOG
v3.3.0 (2027-01-01)
  - Restored screenshot reading and the Check JSON button
  - Compact top sections so the posting preview stays visible
  - One startup check lists everything missing, including engine_llm.py
  - File renamed to Posting_Collector.py (no version in the name)
v3.2.0 (2027-01-01)
  - Added ttkbootstrap and the Flatly theme
  - Rebuilt the main window as a dashboard-style workspace
  - Added a compact settings strip, focused URL capture panel and clearer review area
  - Improved action hierarchy, status visibility, spacing and editor presentation
  - Preserved the existing scraping, prompt, AI and JSON workflows
v3.1.0 (2027-01-01)
  - Screenshots to text (optional: Tesseract and Pillow), for LinkedIn/Indeed
  - Check JSON file button, for records made by hand in a chat AI
v3.0.1 (2027-01-01)
  - One dependency check at startup that lists everything missing
v3.0.0 (2027-01-01)
  - Builds the JSON record with an AI (Gemini, OpenAI-compatible or Ollama)
  - Several keys, tried in order; keys kept in Windows Credential Manager
  - Strict schema check; a record that fails is never saved
  - Engine version comes from the prompt's VERSION line
  - Cleans "Career Site" out of company names
v2.1.1 (2027-01-01)
  - Stopped forcing US English (suspected cause of "job no longer available")
  - Fixed "Site" showing up in the company name
  - Says so when the site returns a "job not available" page
v2.1.0 (2027-01-01)
  - Skips popups, cookie banners, hidden boxes and "similar jobs" blocks
  - Cuts trailing page junk and shows it on a "Removed" tab
  - Asked sites for US English (removed in 2.1.1)
  - Checklist for duties, requirements, pay, location and date
v2.0.0
  - Window interface, auto-filled company and position
v1.1.0
  - Questions instead of command line switches, saved settings,
    LinkedIn/Indeed decline, filename matches the engine prompt
v1.0.0
  - First version
"""
import sys

import importlib
from pathlib import Path

# Check dependencies before doing anything else.
if sys.version_info < (3, 10):
    sys.exit("This needs Python 3.10 or newer.")

NEEDED = {  # module to import: how to get it
    "tkinter": "Re-run the Python installer and include tcl/tk",
    "scrapling.fetchers": 'py -m pip install "scrapling[fetchers]"   then: scrapling install',
    "keyring": "py -m pip install keyring",
    "ttkbootstrap": "py -m pip install ttkbootstrap",
    "engine_llm": "Put engine_llm.py in the same folder as Posting_Collector.py",
}


def check_dependencies():
    missing = []
    for module, fix in NEEDED.items():
        try:
            importlib.import_module(module)
        except ImportError as exc:
            missing.append(f"{module}: {fix}\n    ({exc})")
    if not missing:
        return
    message = "Something is missing:\n\n" + "\n\n".join(missing)
    try:  # also show a popup, in case it was double-clicked
        from tkinter import Tk, messagebox
        Tk().withdraw()
        messagebox.showerror("Missing dependencies", message)
    except Exception:
        pass
    sys.exit(message)


check_dependencies()

import ttkbootstrap as tb
from scrapling.fetchers import Fetcher, StealthyFetcher

import datetime
import html
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import tkinter as tk
from html.parser import HTMLParser
from tkinter import filedialog, messagebox, scrolledtext

# ttkbootstrap provides themed ttk-compatible widgets. Keep the existing
# widget API so the application workflow remains unchanged.
ttk = tb
from urllib.parse import urlparse
import uuid

import keyring  # stores API keys in Windows Credential Manager

import engine_llm

import lxml.etree
import lxml.html  # installed with Scrapling

VERSION = "3.3.0"
CONFIG = Path.home() / ".grab_posting.json"
BLOCKED_MSG = ("WARNING: We can't pull from LinkedIn or Indeed. Their terms ban "
               "scraping and your account could get flagged.")
START = "# INPUT VARIABLES (RUNTIME DATA)"
END = "# INPUT HANDLING RULES"


class TextOnly(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "svg", "form"}
    BLOCK = {"p", "div", "li", "br", "ul", "ol", "tr", "section", "h1", "h2", "h3", "h4"}

    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def clean_company(name):
    name = re.sub(r"(?i)\b(careers?( site)?|jobs?)\b\s*$", "", str(name or ""))
    return " ".join(name.split()).strip(" -|")


def to_text(markup):
    parser = TextOnly()
    parser.feed(markup)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line and line != "-")


def find_jobposting(node):
    """Find a schema.org JobPosting anywhere inside parsed JSON-LD."""
    if isinstance(node, dict):
        kind = node.get("@type")
        if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
            return node
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            found = find_jobposting(item)
            if found:
                return found
    return None


def from_jsonld(page_html):
    pattern = r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>"
    for block in re.findall(pattern, page_html, re.S | re.I):
        try:
            job = find_jobposting(json.loads(block.strip(), strict=False))
        except json.JSONDecodeError:
            continue
        if not job:
            continue
        org = job.get("hiringOrganization")
        fields = {
            "Title": job.get("title"),
            "Company": clean_company(org.get("name") if isinstance(org, dict) else org),
            "Date posted": job.get("datePosted"),
            "Job ID": job.get("identifier"),
            "Location": job.get("jobLocation"),
            "Location type": job.get("jobLocationType"),
            "Employment type": job.get("employmentType"),
            "Salary": job.get("baseSalary"),
        }
        head = [f"{k}: {v if isinstance(v, str) else json.dumps(v)}"
                for k, v in fields.items() if v]
        body = to_text(html.unescape(str(job.get("description", ""))))
        if body:
            return "\n".join(head) + "\n\n" + body
    return None


JUNK = re.compile(r"cookie|consent|modal|popup|similar-?jobs|related-?jobs|onetrust", re.I)
END_LINES = re.compile(
    r"(similar|related|recommended) (jobs|positions|openings)\W*|more jobs like this\W*|"
    r"cookie (preferences?|settings|policy)\W*|your cookie choices.*|are you still with us\W*", re.I)
NOISE_LINES = re.compile(r"(skip to (main )?content|view more jobs|apply now|see more jobs)\W*", re.I)


def is_junk(el):
    a = el.attrib
    style = a.get("style", "").replace(" ", "").lower()
    return ("hidden" in a or a.get("aria-hidden") == "true"
            or a.get("role") in ("dialog", "alertdialog")
            or "display:none" in style
            or bool(JUNK.search(a.get("class", "") + " " + a.get("id", ""))))


def strip_junk(page_html):
    """Drop popups and hidden boxes. Returns (cleaned html, removed text)."""
    try:
        root = lxml.html.document_fromstring(page_html.encode("utf-8"),
                                             parser=lxml.html.HTMLParser(encoding="utf-8"))
    except (ValueError, lxml.etree.ParserError):
        return page_html, ""
    total = len(root.text_content())
    removed = []
    for el in list(root.iter(lxml.etree.Element)):
        if el.tag in ("html", "body", "main", "head") or el.getparent() is None:
            continue
        # never drop a box that holds most of the page
        if is_junk(el) and len(el.text_content()) < total * 0.5:
            text = to_text(lxml.html.tostring(el, encoding="unicode", with_tail=False))
            if text:
                removed.append(text)
            el.drop_tree()
    return lxml.html.tostring(root, encoding="unicode"), "\n".join(removed)


def trim(text):
    """Cut everything after the posting ends. Returns (kept, removed)."""
    kept, removed, size = [], [], 0
    lines = text.splitlines()
    for i, line in enumerate(lines):
        # only cut once we already have a real chunk of posting
        if size > 800 and END_LINES.fullmatch(line.strip()):
            removed += lines[i:]
            break
        if NOISE_LINES.fullmatch(line.strip()):
            removed.append(line)
        else:
            kept.append(line)
            size += len(line)
    return "\n".join(kept), "\n".join(removed)


def checklist(text):
    checks = {
        "Duties": r"responsibilit|what you.ll do|you will|duties",
        "Requirements": r"requirement|qualification|what you.ll need|you have|to be successful",
        "Pay": r"[$\u00a3\u20ac]\s?\d|salary range|per hour",
        "Location": r"location|remote|hybrid|on-?site",
        "Date": r"posted|posting date",
    }
    return "   ".join(f"{chr(0x2714) if re.search(rx, text, re.I) else chr(0x2718)} {name}"
                      for name, rx in checks.items())


def is_blocked(url):
    host = (urlparse(url).hostname or "").lower()
    return host == "lnkd.in" or bool({"linkedin", "indeed"} & set(host.split(".")))


class Meta(HTMLParser):
    """Collects the page title, first headings and meta tags."""
    def __init__(self):
        super().__init__()
        self.found, self.tag = {}, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key and a.get("content"):
                self.found.setdefault(key.lower(), a["content"])
        elif tag in ("title", "h1"):
            self.tag = tag

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.tag = None

    def handle_data(self, data):
        if self.tag and data.strip():
            self.found.setdefault(self.tag, data.strip())


def company_from_url(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = [x for x in parsed.path.split("/") if x]
    if any(d in host for d in ("greenhouse.io", "lever.co", "ashbyhq.com")):
        name = path[0] if path else ""
    else:
        parts = host.split(".")
        if "myworkdayjobs" in parts:
            name = parts[0]
        else:
            name = parts[-2] if len(parts) > 1 and not parts[-1].isdigit() else ""
    return name.replace("-", " ").title()


def guess_names(page_html, url):
    """Best guess at (title, company). The user can fix it in the window."""
    meta = Meta()
    meta.feed(page_html)
    found = meta.found
    site = re.sub(r"(?i)\b(careers?( site)?|jobs?)\b", "", found.get("og:site_name", "")).strip(" -|")
    site = " ".join(site.split())
    company = site or company_from_url(url)
    title = ""
    for key in ("og:title", "twitter:title", "h1", "title"):
        value = re.split(r"\s+[|\u2013\u2014]\s+", found.get(key, "").strip())[0]
        if company:
            value = re.sub(rf"(?i)\s+(-|at|@)\s+{re.escape(company)}.*$", "", value)
        generic = r"(?i)(careers?|jobs?|job search|job details|home|apply)"
        if value and value.lower() != company.lower() and not re.fullmatch(generic, value):
            title = value
            break
    return title, company


def extract(page, url):
    page_html = page.body
    if isinstance(page_html, bytes):
        page_html = page_html.decode(page.encoding or "utf-8", errors="replace")
    title, company = guess_names(page_html, url)
    structured = from_jsonld(page_html)
    if structured:  # the site's own job data beats our guess
        t = re.search(r"^Title: (.+)$", structured, re.M)
        c = re.search(r"^Company: (.+)$", structured, re.M)
        title, company = t.group(1) if t else title, c.group(1) if c else company
    if structured:
        text, removed = trim(structured)
    else:
        cleaned, popped = strip_junk(page_html)
        text, removed = trim(to_text(cleaned))
        removed = "\n".join(x for x in (popped, removed) if x)
        if problem_with(text) and not problem_with(to_text(page_html)):
            text, removed = to_text(page_html), ""  # cleanup went too far
    return text, title, company, removed


def problem_with(text):
    """Return why the text looks unusable, or None if it looks OK."""
    if len(text) < 800:
        return f"only {len(text)} characters"
    duties = r"responsibilit|what you.ll do|you will|duties|the role"
    needs = r"requirement|qualification|experience|skills|what you.ll need|you have"
    if not re.search(duties, text, re.I):
        return "no duties found"
    if not re.search(needs, text, re.I):
        return "no requirements found"
    return None


# ---------- screenshots (optional feature) ----------
OCR_HELP = ("Screenshot reading needs Tesseract.\n\n"
            "1. winget install UB-Mannheim.TesseractOCR\n"
            "2. Restart this app.")


def find_tesseract():
    usual = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR/tesseract.exe"
    return shutil.which("tesseract") or (str(usual) if usual.is_file() else None)


def read_image(path):
    exe = find_tesseract()
    if not exe:
        raise RuntimeError(OCR_HELP)
    with tempfile.TemporaryDirectory() as folder:
        try:  # bigger images read better; works without Pillow too
            from PIL import Image
            bigger = Path(folder) / "big.png"
            with Image.open(path) as img:
                img.convert("L").resize((img.width * 2, img.height * 2)).save(bigger)
            path = bigger
        except ImportError:
            pass
        done = subprocess.run([exe, str(path), "stdout"], capture_output=True, timeout=120)
    if done.returncode:
        raise RuntimeError(done.stderr.decode(errors="replace")[:300])
    lines = done.stdout.decode("utf-8", errors="replace").splitlines()
    return "\n".join(line.strip() for line in lines if line.strip())


def join_captures(old, new):
    """Add new text, dropping lines repeated where two screenshots overlap."""
    a, b = old.splitlines(), new.splitlines()
    for size in range(min(len(a), len(b)), 0, -1):
        if [x.strip() for x in a[-size:]] == [x.strip() for x in b[:size]]:
            b = b[size:]
            break
    return "\n".join(a + b)


def check_landing(page):
    """A short link can redirect to a blocked site."""
    if is_blocked(str(page.url)):
        raise RuntimeError(BLOCKED_MSG)


def grab(url):
    try:
        page = Fetcher.get(url, stealthy_headers=True, timeout=30)
        check_landing(page)
        if page.status == 200:
            result = extract(page, str(page.url))
            if not problem_with(result[0]):
                return result
        print("Plain request wasn't enough. Trying the browser...")
    except RuntimeError:
        raise
    except Exception as exc:
        print(f"Plain request failed ({exc}). Trying the browser...")
    try:
        page = StealthyFetcher.fetch(url, headless=True, network_idle=True, timeout=60000)
    except Exception as exc:
        raise RuntimeError(f"Browser fetch failed: {exc}\nDid you run 'scrapling install'?")
    check_landing(page)
    if page.status >= 400:
        raise RuntimeError(f"The site returned HTTP {page.status}.")
    return extract(page, str(page.url))


def read(path):
    text = Path(path).read_text(encoding="utf-8-sig").strip()
    if not text or "\x00" in text:
        raise ValueError("file is empty or not plain text")
    return text


def fill(prompt, values):
    start, end = prompt.find(START), prompt.find(END)
    if start < 0 or end < start:
        raise ValueError("That prompt file has no INPUT VARIABLES section.")
    block = "\n\n".join(f"[{name}]\n{value}".rstrip() for name, value in values.items())
    return f"{prompt[:start]}{START}\n{block}\n\n{prompt[end:]}"


def clean_name(name):
    """Same filename cleanup rule as the engine prompt."""
    name = re.sub(r'[/\\:*?"<>|,\x00-\x1f]', "", name.strip())
    return re.sub(r"\s+", "-", name.strip()).rstrip(".")[:80]


BG, CARD, NAVY, BLUE, MUTED = "#eef1f7", "#ffffff", "#14213d", "#2563eb", "#64748b"


class App:
    def __init__(self, root):
        self.root, self.results = root, queue.Queue()
        try:
            self.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.config = {}
        root.title(f"Posting Collector v{VERSION}")
        scale = max(1.0, root.winfo_fpixels("1i") / 96)
        width = min(int(1180 * scale), root.winfo_screenwidth() - 40)
        height = min(int(900 * scale), root.winfo_screenheight() - 70)
        root.geometry(f"{width}x{height}")
        if os.name == "nt":
            root.state("zoomed")
        root.configure(bg=BG)
        self.style()

        # Application masthead
        head = tk.Frame(root, bg=NAVY, padx=20, pady=5)
        head.pack(fill="x")
        brand = tk.Frame(head, bg=NAVY)
        brand.pack(side="left", fill="x", expand=True)
        tk.Label(brand, text="Posting Collector", bg=NAVY, fg="white",
                 font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(brand, text="JOB CAPTURE  /  REVIEW  /  INTELLIGENCE JSON",
                 bg=NAVY, fg="#b9c7df", font=("Segoe UI", 8, "bold")).pack(side="left", padx=16)
        tk.Label(head, text=f"VERSION {VERSION}", bg="#243653", fg="#dbeafe",
                 font=("Segoe UI", 9, "bold"), padx=10, pady=3).pack(side="right")

        body = tk.Frame(root, bg=BG, padx=14, pady=6)
        body.pack(fill="both", expand=True)

        # Configuration overview: compact tiles rather than a settings form.
        settings = self.card(body, "01", "WORKSPACE SETTINGS", "Files and defaults used by this workflow")
        self.labels = {}
        settings_grid = tk.Frame(settings, bg=CARD)
        settings_grid.pack(fill="x", pady=(4, 3))
        setting_specs = (("prompt", "ENGINE PROMPT"), ("profile", "RESUME / PROFILE"), ("out", "OUTPUT FOLDER"))
        for col, (key, caption) in enumerate(setting_specs):
            tile = tk.Frame(settings_grid, bg="#f5f8fc", padx=10, pady=3,
                            highlightthickness=1, highlightbackground="#e2e8f0")
            tile.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 7, 0))
            tk.Label(tile, text=caption, bg="#f5f8fc", fg=MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w")
            line = tk.Frame(tile, bg="#f5f8fc")
            line.pack(fill="x")
            self.labels[key] = tk.Label(line, text="", bg="#f5f8fc", fg=NAVY,
                                        font=("Segoe UI", 9), anchor="w", justify="left")
            self.labels[key].pack(side="left", fill="x", expand=True)
            ttk.Button(line, text="Browse", command=lambda k=key: self.pick(k),
                       style="Small.TButton").pack(side="right", padx=(6, 0))
            settings_grid.columnconfigure(col, weight=1, uniform="settings")
        home_line = tk.Frame(settings, bg=CARD)
        home_line.pack(fill="x", pady=(4, 0))
        tk.Label(home_line, text="HOME AREA", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 14))
        self.home = tk.StringVar(value=self.config.get("home_area", ""))
        ttk.Entry(home_line, textvariable=self.home, style="Slim.TEntry").pack(side="left", fill="x", expand=True)
        self.show_settings()

        # Capture panel: primary interaction is intentionally prominent.
        capture = self.card(body, "02", "CAPTURE A JOB POSTING", "Paste a public job URL or load a saved text file")
        warning = tk.Frame(capture, bg="#fff7e6", padx=10, pady=1)
        warning.pack(fill="x", pady=4)
        tk.Label(warning, text="!", bg="#fff7e6", fg="#9a6700",
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 9))
        tk.Label(warning, text="LinkedIn and Indeed are intentionally excluded. Their terms prohibit scraping and may put your account at risk.",
                 bg="#fff7e6", fg="#805b16", font=("Segoe UI", 9), anchor="w",
                 justify="left", wraplength=900).pack(side="left", fill="x", expand=True)
        capture_row = tk.Frame(capture, bg=CARD)
        capture_row.pack(fill="x")
        self.url = tk.StringVar()
        entry = ttk.Entry(capture_row, textvariable=self.url, font=("Segoe UI", 12))
        entry.pack(side="left", fill="x", expand=True, ipady=1)
        entry.bind("<Return>", lambda e: self.start())
        entry.focus()
        self.grab_btn = ttk.Button(capture_row, text="Grab posting", style="Primary.TButton", command=self.start)
        self.grab_btn.pack(side="left", padx=(10, 7))
        ttk.Button(capture_row, text="Open text file", style="Secondary.TButton",
                   command=self.open_file).pack(side="left")
        self.bar = ttk.Progressbar(capture, mode="indeterminate", style="Capture.Horizontal.TProgressbar")
        self.bar.pack(fill="x", pady=(4, 0))

        extra = tk.Frame(capture, bg=CARD)
        extra.pack(fill="x", pady=(5, 0))
        tk.Label(extra, text="LinkedIn or Indeed? Use screenshots:", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        for label, action in (("Paste screenshot", self.paste_shot), ("Add image files", self.image_files)):
            ttk.Button(extra, text=label, style="Small.TButton", command=action).pack(side="left", padx=(8, 0))
        ttk.Button(extra, text="Check JSON file", style="Small.TButton",
                   command=self.check_json).pack(side="right")

        # Review workspace
        review = self.card(body, "03", "REVIEW & PREPARE", "Check the extracted content before saving the prompt or building JSON", grow=True)
        identity = tk.Frame(review, bg=CARD)
        identity.pack(fill="x", pady=(4, 4))
        self.company, self.position = tk.StringVar(), tk.StringVar()
        for col, (name, var, weight) in enumerate((("COMPANY", self.company, 1), ("POSITION TITLE", self.position, 2))):
            field = tk.Frame(identity, bg=CARD)
            field.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 10, 0))
            tk.Label(field, text=name, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w")
            ttk.Entry(field, textvariable=var, font=("Segoe UI", 10),
                      style="Slim.TEntry").pack(fill="x")
            identity.columnconfigure(col, weight=weight)
        self.checks = tk.Label(review, text="", bg="#f0f6ff", fg="#34527b",
                               font=("Segoe UI", 9), anchor="w", justify="left", padx=10, pady=1)
        self.checks.pack(fill="x", pady=(0, 4))
        editor_frame = tk.Frame(review, bg=CARD)
        editor_frame.pack(fill="both", expand=True)
        tabs = ttk.Notebook(editor_frame, style="Review.TNotebook")
        tabs.pack(fill="both", expand=True)
        self.text, self.removed = (scrolledtext.ScrolledText(
            tabs, height=4, wrap="word", undo=True, relief="flat", bd=0,
            font=("Segoe UI", 10), padx=14, pady=12, background="#fbfdff",
            foreground="#1e293b", insertbackground=NAVY, selectbackground="#cfe2ff")
            for _ in range(2))
        tabs.add(self.text, text="  POSTING CONTENT  ")
        tabs.add(self.removed, text="  REMOVED CONTENT  ")
        self.text.bind("<KeyRelease>", lambda e: self.recheck())
        self.text.bind("<<Paste>>", lambda e: self.root.after(50, self.recheck))

        # Bottom command bar remains visible regardless of editor size.
        foot = tk.Frame(root, bg="#ffffff", padx=14, pady=5,
                        highlightthickness=1, highlightbackground="#dbe3ee")
        # Pack the footer before the expanding body in Tk's packing order.
        # Otherwise the body can claim all remaining height and squeeze the
        # bottom action buttons out of view on some window sizes.
        foot.pack(side="bottom", fill="x", before=body)
        self.status = tk.Label(foot, bg="#ffffff", fg=MUTED, anchor="w", justify="left",
                               wraplength=650, text="Ready — paste a job posting URL to begin.",
                               font=("Segoe UI", 9))
        self.status.pack(side="left", fill="x", expand=True)
        actions = tk.Frame(foot, bg="#ffffff")
        actions.pack(side="right")
        ttk.Button(actions, text="Clear", style="Secondary.TButton", command=self.clear).pack(side="left", padx=4)
        ttk.Button(actions, text="AI keys", style="Secondary.TButton", command=self.keys).pack(side="left", padx=4)
        ttk.Button(actions, text="Save prompt", style="Secondary.TButton", command=self.save).pack(side="left", padx=4)
        self.build_btn = ttk.Button(actions, text="Build JSON  →", style="Primary.TButton", command=self.build)
        self.build_btn.pack(side="left", padx=(8, 0))

    def recheck(self):
        text = self.text.get("1.0", "end").strip()
        self.checks.config(text=checklist(text) if text else "")

    def style(self):
        st = ttk.Style()
        st.configure(".", font=("Segoe UI", 10))
        st.configure("TEntry", padding=(8, 3), fieldbackground="#ffffff")
        st.configure("Slim.TEntry", padding=(8, 2))
        st.configure("TButton", padding=(10, 3), font=("Segoe UI", 9))
        st.configure("Primary.TButton", padding=(14, 4), font=("Segoe UI", 10, "bold"),
                     foreground="#ffffff", background="#2563eb")
        st.map("Primary.TButton", background=[("active", "#1d4ed8"), ("disabled", "#94a3b8")],
               foreground=[("disabled", "#f8fafc")])
        st.configure("Secondary.TButton", padding=(10, 4), font=("Segoe UI", 9))
        st.configure("Small.TButton", padding=(8, 1), font=("Segoe UI", 8))
        st.configure("Review.TNotebook", tabmargins=(0, 0, 0, 0))
        st.configure("Review.TNotebook.Tab", padding=(12, 3), font=("Segoe UI", 9, "bold"))
        st.configure("Capture.Horizontal.TProgressbar", background="#2563eb", troughcolor="#e8eef7")

    def card(self, parent, number, title, subtitle="", grow=False):
        outer = tk.Frame(parent, bg=CARD, padx=12, pady=5,
                         highlightthickness=1, highlightbackground="#dfe6ef")
        outer.pack(fill="both" if grow else "x", expand=grow, pady=(0, 6))
        heading = tk.Frame(outer, bg=CARD)
        heading.pack(fill="x")
        tk.Label(heading, text=number, bg="#eaf1ff", fg="#2454a6",
                 font=("Segoe UI", 9, "bold"), padx=6, pady=0).pack(side="left", padx=(0, 10))
        title_box = tk.Frame(heading, bg=CARD)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(title_box, text=title, bg=CARD, fg=NAVY,
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        if subtitle:
            tk.Label(title_box, text=subtitle, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 8)).pack(side="left", padx=10)
        inner = tk.Frame(outer, bg=CARD)
        inner.pack(fill="both", expand=True)
        return inner

    def show_settings(self):
        for key, label in self.labels.items():
            value = self.config.get(key, "")
            if key == "out":
                label.config(text=value or os.getcwd())
            else:
                label.config(text="\u2714  " + Path(value).name if value else "Not picked yet")

    def pick(self, key):
        if key == "out":
            path = filedialog.askdirectory()
        else:
            path = filedialog.askopenfilename(filetypes=[("All files", "*.*")])
        if not path:
            return
        if key != "out":
            try:
                read(path)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Can't use that file", f"{exc}\nUse a text or markdown file.")
                return
        self.config[key] = path
        self.remember()
        self.show_settings()

    def remember(self):
        self.config["home_area"] = self.home.get().strip()
        try:
            CONFIG.write_text(json.dumps(self.config, indent=2), encoding="utf-8")
        except OSError as exc:
            self.say(f"Couldn't save settings: {exc}")

    def say(self, message):
        self.status.config(text=message)

    def clear(self):
        for var in (self.url, self.company, self.position):
            var.set("")
        self.text.delete("1.0", "end")
        self.removed.delete("1.0", "end")
        self.recheck()
        self.say("Paste a link to start.")

    def show(self, text, title, company, removed=""):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.removed.delete("1.0", "end")
        self.removed.insert("1.0", removed)
        self.recheck()
        self.position.set(title)
        self.company.set(company)
        self.say("Got it. Check the company, position and text, then save.")

    def start(self):
        url = self.url.get().strip()
        if str(self.grab_btn["state"]) == "disabled":
            return
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            messagebox.showwarning("Check the link", "Enter a web address starting with https://")
            return
        if is_blocked(url):
            messagebox.showwarning("Can't pull from that site", BLOCKED_MSG)
            return
        self.clear()
        self.url.set(url)
        self.grab_btn.state(["disabled"])
        self.bar.start(12)
        self.say("Grabbing the posting. This can take a minute...")
        threading.Thread(target=self.work, args=(url,), daemon=True).start()
        self.root.after(200, self.check)

    def work(self, url):
        try:
            text, title, company, removed = grab(url)
            self.results.put((None, f"Source URL: {url}\n\n{text}", title, company, removed))
        except Exception as exc:
            self.results.put((str(exc), "", "", "", ""))

    def check(self):
        try:
            error, text, title, company, removed = self.results.get_nowait()
        except queue.Empty:
            self.root.after(200, self.check)
            return
        self.bar.stop()
        self.grab_btn.state(["!disabled"])
        if error:
            self.say("That didn't work. You can paste the posting into the big box.")
            messagebox.showerror("Couldn't grab it", error)
            return
        self.show(text, title, company, removed)
        why = problem_with(text)
        if why and re.search(r"no longer (available|accepting)|position has been filled", text, re.I):
            self.say("The site sent back a 'job not available' page. If it loads in your "
                     "browser, copy the posting and paste it into the box.")
        elif why:
            self.say(f"This may not be the posting ({why}). Paste the text into the box instead.")

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("Text", "*.txt *.md"), ("All files", "*.*")])
        if not path:
            return
        try:
            self.show(read(path), "", "")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Can't read that file", str(exc))

    def add_images(self, paths):
        self.root.config(cursor="watch")
        self.say("Reading the image...")
        self.root.update()
        try:
            for path in paths:
                new = read_image(path)
                if not new:
                    raise RuntimeError(f"No text found in {Path(path).name}.")
                old = self.text.get("1.0", "end").strip()
                self.text.delete("1.0", "end")
                self.text.insert("1.0", join_captures(old, new))
            self.recheck()
            self.say("Added. Fix any misreads and fill in company and position.")
        except Exception as exc:
            self.say("Couldn't read that image.")
            messagebox.showerror("Screenshot", str(exc))
        finally:
            self.root.config(cursor="")

    def paste_shot(self):
        try:
            from PIL import Image, ImageGrab
        except ImportError:
            messagebox.showinfo("Screenshot", "Pasting needs Pillow:\n  py -m pip install pillow")
            return
        try:
            clip = ImageGrab.grabclipboard()
        except Exception as exc:
            messagebox.showerror("Screenshot", str(exc))
            return
        if isinstance(clip, list):  # image files copied in Explorer
            self.add_images(clip)
        elif isinstance(clip, Image.Image):
            with tempfile.TemporaryDirectory() as folder:
                shot = Path(folder) / "shot.png"
                clip.save(shot)
                self.add_images([shot])
        else:
            messagebox.showinfo("Screenshot", "No picture on the clipboard. Press Win+Shift+S first.")

    def image_files(self):
        # file names from Win+Shift+S sort in the order they were taken
        paths = filedialog.askopenfilenames(
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.tif"), ("All files", "*.*")])
        if paths:
            self.add_images(sorted(paths))

    def check_json(self):
        if not self.config.get("prompt"):
            messagebox.showwarning("Check JSON", "Pick your engine prompt file first.")
            return
        path = filedialog.askopenfilename(
            filetypes=[("JSON or text", "*.json *.txt *.md"), ("All files", "*.*")])
        if not path:
            return
        try:
            rules = engine_llm.load_rules(read(self.config["prompt"]))
            record = engine_llm.parse_reply(read(path))
            errors = []
            engine_llm.check(record, rules[0], "record", rules, errors)
            if not errors and record["metadata"]["engine_version"] != rules[3]:
                errors.append(f"engine_version is {record['metadata']['engine_version']}, "
                              f"your prompt is {rules[3]}")
        except (OSError, ValueError, RuntimeError) as exc:
            errors = [str(exc)]
        if errors:
            messagebox.showerror("Check JSON", f"{len(errors)} problem(s):\n\n"
                                 + "\n".join(errors[:20]))
        else:
            messagebox.showinfo("Check JSON", "Passed. It matches the schema.")

    def filled_prompt(self, extra=None):
        """Returns the filled prompt, or None after telling the user why not."""
        self.remember()
        text = self.text.get("1.0", "end").strip()
        why = problem_with(text)
        if why:
            messagebox.showwarning("Not ready", f"The posting text looks off: {why}.")
            return None
        if not self.config.get("prompt"):
            messagebox.showwarning("Not ready", "Pick your engine prompt file first.")
            return None
        today = datetime.date.today()
        try:
            profile = self.config.get("profile")
            filled = fill(read(self.config["prompt"]), {
                "CURRENT_DATE": today.isoformat(),
                "CANDIDATE_PROFILE": read(profile) if profile else "",
                "JOB_DESCRIPTION_OR_BASELINE": text,
                "TARGET_POSITION_NAME_OVERRIDE": self.position.get().strip(),
                "DELTA_INTELLIGENCE": (f"Current company name: {self.company.get().strip()}"
                                       if self.company.get().strip() else ""),
                "PUBLIC_INTEL": "",
                "HOME_AREA": self.config["home_area"],
                "BAN_LIST": "",
                "APPROVED_TRANSLATIONS": "",
                "EXCLUDE_MANAGEMENT": "",
                "DATA_QUALITY_THRESHOLD": "",
            })
        except (OSError, ValueError) as exc:
            messagebox.showerror("Not ready", str(exc))
            return None
        return filled

    def write(self, name, content):
        folder = Path(self.config.get("out") or os.getcwd())
        target, n = folder / name, 2
        while target.exists():
            target, n = folder / f"{Path(name).stem}-{n}{Path(name).suffix}", n + 1
        target.write_text(content, encoding="utf-8")
        self.say(f"\u2714  Saved {target.resolve()}")

    def save(self):
        filled = self.filled_prompt()
        if not filled:
            return
        company = clean_name(self.company.get()) or "UNKNOWN_COMPANY"
        position = clean_name(self.position.get()) or "UNKNOWN_POSITION"
        try:
            self.write(f"Posting-{company}-{position}-{datetime.date.today():%Y%m%d}-prompt.txt",
                       filled)
        except OSError as exc:
            messagebox.showerror("Not saved", str(exc))

    def build(self):
        providers = list(self.config.get("providers", []))
        if not providers:
            messagebox.showinfo("AI keys", "Add at least one AI entry first.")
            self.keys()
            return
        filled = self.filled_prompt()
        if not filled:
            return
        if any(p["kind"] != "ollama" for p in providers) and not messagebox.askokcancel(
                "Send to AI?", "Your resume and this posting will be sent to your online AI. "
                "Free tiers may use it to improve their models."):
            return
        names = (self.company.get().strip(), self.position.get().strip())
        self.build_btn.state(["disabled"])
        self.bar.start(12)
        self.messages = queue.Queue()

        def work():
            try:
                record, name = engine_llm.build_record(
                    providers, lambda i: keyring.get_password("grab_posting", i) or "",
                    filled, datetime.date.today(), clean_name, names,
                    lambda m: self.messages.put(("log", m)))
                self.messages.put(("done", (record, name)))
            except Exception as exc:
                self.messages.put(("error", str(exc)))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(300, self.watch)

    def watch(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "log":
                self.say(value)
                continue
            self.bar.stop()
            self.build_btn.state(["!disabled"])
            try:
                if kind == "error":
                    raise RuntimeError(value)
                record, name = value
                self.write(name, json.dumps(record, indent=2, ensure_ascii=False))
                verdict = record["section_0_executive_fit_summary"]["verdict_status"]
                self.say(f"{self.status['text']}   Verdict: {verdict}")
            except (OSError, RuntimeError) as exc:
                self.say("No JSON saved.")
                messagebox.showerror("No JSON saved", str(exc)[:1500])
            return
        self.root.after(300, self.watch)

    def keys(self):
        win = tk.Toplevel(self.root, bg=CARD, padx=14, pady=12)
        win.title("AI keys (tried top to bottom)")
        win.transient(self.root)
        entries = self.config.setdefault("providers", [])
        box = tk.Listbox(win, width=70, height=6)
        box.grid(row=0, column=0, columnspan=2, sticky="we")

        def refresh():
            box.delete(0, "end")
            for e in entries:
                box.insert("end", f"{e['name']}:  {e['kind']} / {e['model']}")

        fields = {k: tk.StringVar() for k in ("name", "kind", "model", "base_url", "key")}
        labels = ("Name", "Type", "Model", "Base URL", "API key")
        for row, (key, label) in enumerate(zip(fields, labels), 1):
            ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", pady=2)
            if key == "kind":
                widget = ttk.Combobox(win, textvariable=fields[key], state="readonly",
                                      values=list(engine_llm.PROVIDERS))
                widget.bind("<<ComboboxSelected>>", lambda e: defaults())
            else:
                widget = ttk.Entry(win, textvariable=fields[key], show="*" if key == "key" else "")
            widget.grid(row=row, column=1, sticky="we")

        def defaults():
            model, url = engine_llm.PROVIDERS[fields["kind"].get()]
            fields["model"].set(model)
            fields["base_url"].set(url)

        def add():
            new = {k: v.get().strip() for k, v in fields.items()}
            secret = new.pop("key")
            if not (new["model"] and new["base_url"]) or (new["kind"] != "ollama" and not secret):
                messagebox.showwarning("Missing info", "Fill in model, URL and key.", parent=win)
                return
            new["name"] = new["name"] or f"key {len(entries) + 1}"
            new["id"] = uuid.uuid4().hex
            if secret:
                keyring.set_password("grab_posting", new["id"], secret)
            entries.append(new)
            self.remember()
            refresh()
            fields["key"].set("")

        def remove():
            if box.curselection():
                gone = entries.pop(box.curselection()[0])
                try:
                    keyring.delete_password("grab_posting", gone["id"])
                except keyring.errors.PasswordDeleteError:
                    pass
                self.remember()
                refresh()

        def up():
            if box.curselection() and box.curselection()[0] > 0:
                i = box.curselection()[0]
                entries[i - 1], entries[i] = entries[i], entries[i - 1]
                self.remember()
                refresh()

        bar = tk.Frame(win, bg=CARD)
        bar.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        for label, action in (("Add", add), ("Move up", up), ("Remove", remove),
                              ("Close", win.destroy)):
            ttk.Button(bar, text=label, command=action).pack(side="left", padx=4)
        fields["kind"].set("gemini")
        defaults()
        refresh()
        win.grab_set()


def main():
    if os.name == "nt":  # sharp text on high-res Windows screens
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tb.Window(themename="flatly")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
