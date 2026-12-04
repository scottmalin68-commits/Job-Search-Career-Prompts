# ==============================================================================
# Project Name: Job Fit Interactive Reviewer
# Author: Scott Malin, CISSP
#
# Changelog:
#   v1.4.0 (2026-11-15) - Updated configuration loading to read directly from
#                        "Omnivore - Job Fit Evaluator.toml", removing
#                        hardcoded absolute user paths.
#   v1.3.0 (2026-11-15) - Outstanding mode now shows never-Gemini-evaluated jobs.
#                        - Status column added (Stage 1 Only, Manual Skip, etc.).
#                        - Saving no longer overwrites existing Stage 2 results.
#                        - Simple company filter (/) and search.
#                        - Confirmation before removing state entries.
#   v1.2.3 (2026-10-17) - Added robust pre-flight checks and LLM-friendly documentation.
#   v1.2.2 (2026-10-16) - Initial stable terminal user interface version.
#
# Purpose:
#   Interactive TUI (curses) to review scraped job listings, mark them for
#   exclusion, or restore them for the Job Fit Evaluator.
# ==============================================================================

import os
import json
import re
import sys
import curses
from pathlib import Path

# ==============================================================================
# Configuration Loading from TOML
# ==============================================================================
try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib  # type: ignore
    except ImportError:
        tomllib = None

def load_config():
    script_dir = Path(__file__).resolve().parent
    config_path = script_dir / "Omnivore - Job Fit Evaluator.toml"
    
    defaults = {
        "companies_dir": str(script_dir),
        "evaluation_dir": str(script_dir)
    }

    if tomllib and config_path.exists():
        try:
            with open(config_path, "rb") as f:
                loaded = tomllib.load(f)
            if "companies_dir" in loaded:
                defaults["companies_dir"] = loaded["companies_dir"]
            if "evaluation_dir" in loaded:
                defaults["evaluation_dir"] = loaded["evaluation_dir"]
        except Exception:
            pass

    return defaults

CONFIG = load_config()

COMPANIES_DIR = CONFIG["companies_dir"]
EVALUATION_DIR = CONFIG["evaluation_dir"]
STATE_FILE = os.path.join(EVALUATION_DIR, "eval_progress.json")

# Ratings that mean "not yet deeply evaluated by Gemini"
TRIAGE_ONLY_RATINGS = {
    "stage 1 only",
    "manual skip",
    "excluded",
    "",
    None,
}

# ==============================================================================
# Pre-Flight Checks
# ==============================================================================

def run_pre_flight_checks():
    if sys.version_info < (3, 8):
        print("[ERROR] Python 3.8+ required.")
        sys.exit(1)
    try:
        import curses
    except ImportError:
        print("[ERROR] curses module missing.")
        if os.name == "nt":
            print("Fix: pip install windows-curses")
        else:
            print("Fix: install python3-curses via your package manager")
        sys.exit(1)

    for directory in {COMPANIES_DIR, EVALUATION_DIR}:
        if not os.path.exists(directory):
            try:
                os.makedirs(directory, exist_ok=True)
            except Exception as e:
                print(f"[ERROR] Cannot create {directory}: {e}")
                sys.exit(1)
        if not os.access(directory, os.R_OK | os.W_OK):
            print(f"[ERROR] No read/write access: {directory}")
            sys.exit(1)

    try:
        test = STATE_FILE + ".test"
        with open(test, "w", encoding="utf-8") as f:
            f.write("test")
        os.remove(test)
    except Exception as e:
        print(f"[ERROR] Cannot write state file: {e}")
        sys.exit(1)

# ==============================================================================
# Utilities
# ==============================================================================

def normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()

def make_job_key(company_name, job):
    title = normalize_text(job.get("title", "Unknown Title"))
    link = normalize_text(job.get("link", ""))
    return f"{company_name}::{title}::{link}"

def parse_markdown_report(filepath):
    with open(filepath, "r", encoding="utf-8") as handle:
        content = handle.read()
    jobs = []
    for section in content.split("---"):
        if not re.search(r"(?im)^\s*Title\s*:", section):
            continue
        job = {}
        for line in section.strip().splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            job[key.strip().lower()] = value.strip()
        if job.get("title"):
            jobs.append(job)
    return jobs

def parse_company_report(filepath):
    if filepath.lower().endswith(".json"):
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                for key in ("jobs", "postings", "items"):
                    if isinstance(data.get(key), list):
                        return data[key]
                return [data]
            return []
        except Exception:
            return []
    return parse_markdown_report(filepath)

def load_state():
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}

def save_state(state_dict):
    temp = STATE_FILE + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state_dict, handle, indent=2, ensure_ascii=False)
    os.replace(temp, STATE_FILE)

def get_status_label(state_entry):
    if not state_entry:
        return "New"
    rating = str(state_entry.get("rating", "")).strip()
    if not rating:
        return "New"
    return rating

def is_triage_only(state_entry):
    """True if the job has never been evaluated by Gemini (Stage 2)."""
    if not state_entry:
        return True
    rating = str(state_entry.get("rating", "")).lower().strip()
    eval_level = str(state_entry.get("evaluation_level", "")).lower()
    if "gemini" in eval_level or "level 2" in eval_level:
        return False
    if rating in TRIAGE_ONLY_RATINGS or rating.startswith("stage 1"):
        return True
    return False

# ==============================================================================
# Main TUI
# ==============================================================================

def main(stdscr):
    curses.curs_set(0)
    stdscr.keypad(True)

    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        curses.init_pair(2, curses.COLOR_GREEN, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)
        curses.init_pair(4, curses.COLOR_RED, -1)
        curses.init_pair(5, curses.COLOR_BLACK, curses.COLOR_CYAN)
        curses.init_pair(6, curses.COLOR_MAGENTA, -1)

    COLOR_CYAN = curses.color_pair(1)
    COLOR_GREEN = curses.color_pair(2)
    COLOR_YELLOW = curses.color_pair(3)
    COLOR_RED = curses.color_pair(4)
    COLOR_SELECTED = curses.color_pair(5)
    COLOR_MAGENTA = curses.color_pair(6)

    if not os.path.isdir(COMPANIES_DIR):
        stdscr.addstr(0, 0, f"Companies directory not found: {COMPANIES_DIR}\nPress any key.", COLOR_RED)
        stdscr.getch()
        return

    company_files = sorted(
        f for f in os.listdir(COMPANIES_DIR)
        if f.lower().endswith((".json", ".md"))
        and f.lower() not in ("scraper_run.log", "evaluator_run.log", "scraper_run_summary.json", "api_usage_pool.json")
    )

    state = load_state()
    all_tasks = []

    for cf in company_files:
        cname = os.path.splitext(cf)[0]
        filepath = os.path.join(COMPANIES_DIR, cf)
        jobs = parse_company_report(filepath)
        for job in jobs:
            jkey = make_job_key(cname, job)
            all_tasks.append((cname, job, jkey))

    # Mode selection
    stdscr.clear()
    stdscr.addstr(2, 4, "Job Fit Interactive Reviewer v1.4.0", COLOR_CYAN | curses.A_BOLD)
    stdscr.addstr(4, 4, "1. Review outstanding (never Gemini-evaluated)", COLOR_GREEN)
    stdscr.addstr(5, 4, "2. View / manage all jobs", COLOR_YELLOW)
    stdscr.addstr(7, 4, "Select mode [1 or 2, q to quit]: ")
    stdscr.refresh()

    mode_choice = stdscr.getch()
    if mode_choice == ord("q"):
        return
    elif mode_choice == ord("2"):
        mode = "all"
        target_tasks = all_tasks
    else:
        mode = "outstanding"
        target_tasks = [
            t for t in all_tasks
            if is_triage_only(state.get(t[2]))
        ]

    if not target_tasks:
        stdscr.clear()
        stdscr.addstr(0, 0, "No jobs found for this mode. Press any key.", COLOR_RED)
        stdscr.getch()
        return

    items = []
    for t in target_tasks:
        cname, job, jkey = t
        entry = state.get(jkey)
        items.append({
            "cname": cname,
            "job": job,
            "jkey": jkey,
            "selected": bool(entry and str(entry.get("rating", "")).lower() == "manual skip"),
            "status": get_status_label(entry),
            "original_entry": entry,
        })

    current_idx = 0
    top_idx = 0
    filter_text = ""
    filtered_items = items[:]

    def apply_filter():
        nonlocal filtered_items, current_idx, top_idx
        if not filter_text:
            filtered_items = items[:]
        else:
            ft = filter_text.lower()
            filtered_items = [
                it for it in items
                if ft in it["cname"].lower() or ft in normalize_text(it["job"].get("title", "")).lower()
            ]
        current_idx = 0
        top_idx = 0

    while True:
        stdscr.clear()
        height, width = stdscr.getmaxyx()

        if height < 10 or width < 50:
            stdscr.addstr(0, 0, "Terminal too small. Resize and press any key.", COLOR_RED)
            stdscr.refresh()
            if stdscr.getch() == ord("q"):
                break
            continue

        header = (
            " Outstanding Reviewer | [↑↓/Pg] Move | [Space] Toggle | [/] Filter | [s] Save | [q] Quit "
            if mode == "outstanding"
            else " All Jobs Reviewer | [↑↓/Pg] Move | [Space] Toggle | [/] Filter | [s] Save | [q] Quit "
        )
        stdscr.addstr(0, 0, header[: width - 1], COLOR_CYAN | curses.A_REVERSE)

        marked = sum(1 for x in filtered_items if x["selected"])
        footer = f" Showing: {len(filtered_items)}/{len(items)} | Flagged: {marked} | Filter: {filter_text or '(none)'} "
        stdscr.addstr(height - 1, 0, footer[: width - 1], COLOR_YELLOW | curses.A_REVERSE)

        max_rows = height - 3
        if current_idx < top_idx:
            top_idx = current_idx
        elif current_idx >= top_idx + max_rows:
            top_idx = current_idx - max_rows + 1

        for i in range(max_rows):
            item_idx = top_idx + i
            if item_idx >= len(filtered_items):
                break
            row_y = i + 1
            item = filtered_items[item_idx]
            title = normalize_text(item["job"].get("title", "Unknown"))
            status = item["status"][:18]
            checkbox = "[EXCLUDE]" if item["selected"] else "[INCLUDE]"

            if item_idx == current_idx:
                line = f" {checkbox} {status:<18} ({item['cname']}) {title}"
                stdscr.addstr(row_y, 0, line[: width - 1], COLOR_SELECTED)
            else:
                color = COLOR_RED if item["selected"] else COLOR_GREEN
                stdscr.addstr(row_y, 0, f" {checkbox} ", color)
                stdscr.addstr(row_y, 12, f"{status:<18} ({item['cname']}) {title}"[: width - 13])

        stdscr.refresh()
        key = stdscr.getch()

        if key == curses.KEY_UP and current_idx > 0:
            current_idx -= 1
        elif key == curses.KEY_DOWN and current_idx < len(filtered_items) - 1:
            current_idx += 1
        elif key == curses.KEY_PPAGE:
            current_idx = max(0, current_idx - max_rows)
        elif key == curses.KEY_NPAGE:
            current_idx = min(len(filtered_items) - 1, current_idx + max_rows)
        elif key == ord(" "):
            if filtered_items:
                filtered_items[current_idx]["selected"] = not filtered_items[current_idx]["selected"]
                if current_idx < len(filtered_items) - 1:
                    current_idx += 1
        elif key == ord("/"):
            curses.echo()
            stdscr.addstr(height - 2, 0, "Filter (company or title, empty to clear): ")
            stdscr.clrtoeol()
            try:
                filter_text = stdscr.getstr(height - 2, 45, 40).decode("utf-8").strip()
            except Exception:
                filter_text = ""
            curses.noecho()
            apply_filter()
        elif key == ord("s"):
            will_delete = False
            if mode == "all":
                for item in items:
                    if not item["selected"] and item["jkey"] in state and item["original_entry"]:
                        will_delete = True
                        break
            if will_delete:
                stdscr.addstr(height - 2, 0, "This will REMOVE some existing evaluations. Confirm? (y/N) ", COLOR_RED)
                stdscr.clrtoeol()
                stdscr.refresh()
                confirm = stdscr.getch()
                if confirm not in (ord("y"), ord("Y")):
                    continue

            for item in items:
                jkey = item["jkey"]
                if item["selected"]:
                    existing = state.get(jkey, {})
                    if is_triage_only(existing) or not existing:
                        state[jkey] = {
                            "company": item["cname"],
                            "title": normalize_text(item["job"].get("title", "Unknown")),
                            "link": normalize_text(item["job"].get("link", "")),
                            "rating": "Manual Skip",
                            "score": 0,
                            "confidence": "High",
                            "status": "completed",
                            "timestamp": "manual",
                            "error": "",
                        }
                else:
                    if jkey in state:
                        existing = state[jkey]
                        if is_triage_only(existing):
                            del state[jkey]

            save_state(state)
            total_excluded = sum(
                1 for v in state.values()
                if str(v.get("rating", "")).lower() == "manual skip"
            )
            stdscr.clear()
            stdscr.addstr(0, 0, f"Saved. Manual Skips now in state: {total_excluded}\nPress any key.", COLOR_GREEN)
            stdscr.refresh()
            stdscr.getch()
            break
        elif key == ord("q"):
            break

if __name__ == "__main__":
    run_pre_flight_checks()
    curses.wrapper(main)