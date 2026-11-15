# ==============================================================================
# Project Name: Job Board Scraper & Filter Tool
# Author: Scott Malin, CISSP
# Version: 1.8.11
# Updated: 2026-11-15
#
# LLM ASSISTANT GUIDE (FOR EXTERNAL LLM USERS)
# ------------------------------------------------------------------------------
# Purpose: This script scrapes enterprise job boards (Workday, Greenhouse, etc.),
#   filters roles using keyword and title exclusion logic, restricts locations
#   to US/Remote, stores results in local JSON files with a 30-day rolling
#   history, and outputs run summaries.
#
# Configuration is loaded from the TOML file specified in CONFIG_FILENAME below.
# ==============================================================================

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from logging.handlers import RotatingFileHandler
import importlib.metadata
import importlib.util
import json
import logging
import os
import platform as python_platform
import random
import re
import sys
import time
import traceback
import warnings
from pathlib import Path

from urllib.parse import (
    urljoin,
    urlparse,
    urlunparse,
    parse_qsl,
    urlencode,
)

# ==============================================================================
# User Configuration Constants (Easily modify names and fallback paths here)
# ==============================================================================
CONFIG_FILENAME = "Omnivore - Job Board Scraper.config"
DEFAULT_COMPANIES_DIR = str(Path.home() / "Documents" / "Omnivore")

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), CONFIG_FILENAME)


# ==============================================================================
# Load Configuration from TOML Config File
# ==============================================================================

def load_config():
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            print("ERROR: TOML support required.")
            print("  - Python 3.11+ includes tomllib (no install needed)")
            print("  - On older Python: pip install tomli")
            sys.exit(1)

    if not os.path.exists(CONFIG_FILE):
        print(f"ERROR: Config file not found: {CONFIG_FILE}")
        print(f"Please create '{CONFIG_FILENAME}' in the same directory as this script.")
        sys.exit(1)

    try:
        with open(CONFIG_FILE, "rb") as f:
            return tomllib.load(f)
    except Exception as exc:
        print(f"ERROR: Failed to load or parse config file: {exc}")
        sys.exit(1)

config = load_config()

# Map config values to globals
VERSION = config.get("version", "1.8.11")
COMPANIES_DIR = os.getenv("JOB_SCRAPER_DIR", config.get("companies_dir", DEFAULT_COMPANIES_DIR))
MAX_AGE_DAYS = config.get("max_age_days", 30)
VERBOSE_DEBUG = config.get("verbose_debug", False)
REQUEST_TIMEOUT = config.get("request_timeout", 30)
BROWSER_TIMEOUT_MS = config.get("browser_timeout_ms", 60000)
BROWSER_WAIT_MS = config.get("browser_wait_ms", 5000)
MIN_REQUEST_DELAY = config.get("min_request_delay", 2.5)
MAX_REQUEST_DELAY = config.get("max_request_delay", 5.0)
WORKDAY_PAGE_SIZE = config.get("workday_page_size", 20)
WORKDAY_MAX_PAGES = config.get("workday_max_pages", 25)
MAX_DESCRIPTION_LENGTH = config.get("max_description_length", 5000)
ALLOW_EMPTY_LOCATION = config.get("allow_empty_location", False)
ENABLE_WORKDAY_DETAILS = config.get("enable_workday_details", True)
MAX_WORKDAY_DETAIL_FETCHES = config.get("max_workday_detail_fetches", 40)
DIAGNOSTIC_MODE = config.get("diagnostic_mode", False)
DIAGNOSTIC_OUTPUT_DIR = config.get("diagnostic_output_dir", "diagnostics")
ALLOW_DESCRIPTION_MATCH = config.get("allow_description_match", True)

KEYWORDS = config.get("keywords", [])
SECURITY_TITLE_TERMS = config.get("security_title_terms", [])
EXCLUDED_TITLE_TERMS = tuple(config.get("excluded_title_terms", []))
US_STATE_ABBRS = set(config.get("us_state_abbrs", []))
TARGET_URLS = config.get("target_urls", {})
WORKDAY_SLUG_OVERRIDES = config.get("workday_slug_overrides", {})


# ==============================================================================
# Robust Prerequisites Check
# ==============================================================================

def check_prerequisites():
    errors = []

    if sys.version_info < (3, 8):
        errors.append(
            f"Python version 3.8 or higher is required. Current version: {python_platform.python_version()}\n"
            f"  Fix: Upgrade Python from python.org."
        )

    required_modules = ["scrapling", "curl_cffi", "patchright"]
    missing_modules = [m for m in required_modules if importlib.util.find_spec(m) is None]
    if missing_modules:
        errors.append(
            f"Missing required Python packages: {', '.join(missing_modules)}\n"
            f"  Fix: Run 'pip install scrapling curl_cffi patchright'"
        )

    try:
        os.makedirs(COMPANIES_DIR, exist_ok=True)
        test_file = os.path.join(COMPANIES_DIR, ".write_test")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("test")
        os.remove(test_file)
    except Exception as exc:
        errors.append(
            f"Target directory is not writable: {COMPANIES_DIR}\n"
            f"  Error: {exc}\n"
            f"  Fix: Check path existence and folder write permissions."
        )

    if errors:
        print("=" * 70)
        print("PREREQUISITES CHECK FAILED")
        print("=" * 70)
        for err in errors:
            print(f"\n[!] {err}")
        print("\n" + "=" * 70)
        sys.exit(1)


check_prerequisites()

warnings.filterwarnings("ignore", category=DeprecationWarning)

from scrapling import StealthyFetcher
from curl_cffi import requests as cffi_requests
from patchright.sync_api import sync_playwright


# ==============================================================================
# Terminal Colors Utility
# ==============================================================================

class C:
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    RESET = "\033[0m"


# ==============================================================================
# Logging Configuration
# ==============================================================================

LOG_FILE = os.path.join(COMPANIES_DIR, "scraper_run.log")

logger = logging.getLogger("job_scraper")
logger.setLevel(logging.DEBUG if VERBOSE_DEBUG else logging.INFO)
logger.propagate = False

if not logger.handlers:
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    )
    logger.addHandler(file_handler)


# ==============================================================================
# Core Utility Functions
# ==============================================================================

def utc_now():
    """Returns current UTC ISO-formatted timestamp string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def today_string():
    """Returns current local date in YYYY-MM-DD format."""
    return datetime.now().date().isoformat()

def normalize_text(value):
    """Cleans whitespace from strings and handles null values safely."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()

def normalize_date(value):
    """Parses various date formats into standardized YYYY-MM-DD strings."""
    if not value:
        return None
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return None

def extract_location(item):
    """Extracts location string from various platform payload formats."""
    loc = item.get("location") or item.get("locations") or item.get("offices")
    if isinstance(loc, list):
        parts = []
        for l in loc:
            if isinstance(l, dict):
                parts.append(l.get("descriptor") or l.get("name") or str(l))
            elif isinstance(l, str):
                parts.append(l)
        return ", ".join(parts)
    elif isinstance(loc, dict):
        return loc.get("name") or loc.get("city") or ""
    elif isinstance(loc, str):
        return loc
    for key in ("city", "country", "primary_location"):
        val = item.get(key)
        if val:
            return str(val)
    return ""

def is_valid_us_or_remote_location(location_str):
    """Validates that a location is explicitly US-based or remote."""
    loc_lower = normalize_text(location_str).lower()
    if not loc_lower:
        return ALLOW_EMPTY_LOCATION

    if re.search(r"\bremote\b", loc_lower):
        return True

    if re.search(r"\b(united states|u\.s\.|usa)\b", loc_lower) or re.search(r"\bus\b", loc_lower):
        return True

    words = re.findall(r"\b[a-z]{2}\b", loc_lower)
    for word in words:
        if word in US_STATE_ABBRS:
            return True

    non_us_indicators = [
        "canada", "united kingdom", "uk", "india", "germany", "france",
        "australia", "japan", "singapore", "brazil", "mexico", "ireland",
        "poland", "romania", "spain", "italy", "china", "philippines"
    ]
    for term in non_us_indicators:
        if re.search(r"\b" + re.escape(term) + r"\b", loc_lower):
            return False

    return True

def canonical_url(url):
    """Strips tracking parameters and normalizes URLs for duplicate detection."""
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return ""
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname.lower()
        if parsed.port:
            default_port = (
                (scheme == "http" and parsed.port == 80)
                or (scheme == "https" and parsed.port == 443)
            )
            if not default_port:
                hostname = f"{hostname}:{parsed.port}"
        path = parsed.path.rstrip("/") or "/"
        tracking_prefixes = ("utm_", "pk_")
        tracking_names = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}
        query_items = []
        for key, value in parse_qsl(parsed.query, keep_blank_values=True):
            key_lower = key.lower()
            if key_lower in tracking_names or key_lower.startswith(tracking_prefixes):
                continue
            query_items.append((key, value))
        return urlunparse((scheme, hostname, path, "", urlencode(query_items, doseq=True), ""))
    except (ValueError, TypeError):
        return ""

def resolve_job_url(base_url, href):
    """Resolves relative job listing hrefs against the base career portal URL."""
    if not href:
        return ""
    try:
        resolved = urljoin(base_url, str(href).strip())
        parsed = urlparse(resolved)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return ""
        return resolved
    except (ValueError, TypeError):
        return ""

def detect_platform(url):
    """Inspects target URL domain to determine scraper dispatch handler."""
    domain = urlparse(url).netloc.lower()
    if "greenhouse.io" in domain:
        return "greenhouse"
    if "lever.co" in domain:
        return "lever"
    if "myworkdayjobs.com" in domain:
        return "workday"
    if "apply." in domain or "phenompeople" in domain or "csod.com" in domain:
        return "phenom"
    if "dayforcehcm.com" in domain:
        return "dayforce"
    if "cocc.com" in domain:
        return "cocc"
    return "custom"

def evaluate_job_relevance(title, description="", location=""):
    """Evaluates job title, description, and location against exclusion lists and target keywords."""
    title_norm = normalize_text(title).lower()
    desc_norm = normalize_text(description).lower()
    loc_norm = normalize_text(location)

    if not title_norm:
        return False, "missing_title"

    if loc_norm and not is_valid_us_or_remote_location(loc_norm):
        return False, "non_us_location"
    if not loc_norm and not ALLOW_EMPTY_LOCATION:
        return False, "missing_location"

    for term in EXCLUDED_TITLE_TERMS:
        if re.search(r"\b" + re.escape(term) + r"\b", title_norm):
            return False, f"excluded_title_term:{term}"

    combined = f"{title_norm} {desc_norm}"

    if any(re.search(r"\b" + re.escape(term) + r"\b", title_norm) for term in SECURITY_TITLE_TERMS):
        return True, "matched_security_title"

    if any(re.search(r"\b" + re.escape(kw.lower()) + r"\b", title_norm) for kw in KEYWORDS):
        return True, "matched_title_keyword"

    if ALLOW_DESCRIPTION_MATCH and desc_norm:
        if any(re.search(r"\b" + re.escape(kw.lower()) + r"\b", combined) for kw in KEYWORDS):
            return True, "matched_description_keyword"
        if any(re.search(r"\b" + re.escape(term) + r"\b", desc_norm) for term in SECURITY_TITLE_TERMS):
            return True, "matched_description_security_term"
        return False, "failed_description_criteria"

    return False, "failed_title_criteria"

def should_keep_job(title, description="", location=""):
    """Boolean wrapper for job relevance evaluation."""
    kept, _ = evaluate_job_relevance(title, description, location)
    return kept

def get_job_identity(job):
    """Generates a unique composite key for duplicate tracking."""
    company = normalize_text(job.get("company", "")).lower()
    job_id = normalize_text(job.get("job_id", ""))
    if job_id:
        return f"{company}|id:{job_id.lower()}"
    link = canonical_url(job.get("link", ""))
    if link:
        return f"{company}|url:{link}"
    title = normalize_text(job.get("title", "")).lower()
    return f"{company}|title:{title}"

def normalize_job(company_name, platform, item):
    """Maps raw platform job payloads into standard dictionary structure."""
    if not isinstance(item, dict):
        return None
    title = normalize_text(item.get("title") or item.get("JobTitle"))
    if not title:
        return None
    raw_url = item.get("link") or item.get("url") or item.get("absolute_url") or ""
    link = resolve_job_url(TARGET_URLS.get(company_name, ""), raw_url) if raw_url else ""
    description = normalize_text(item.get("description", "") or item.get("content", ""))
    job_id = normalize_text(item.get("job_id") or item.get("jobId") or item.get("jobPostingId") or item.get("id") or "")
    posted_date = normalize_date(item.get("posted_date") or item.get("postedOn") or item.get("postedDate") or item.get("updated_at"))
    location = extract_location(item)
    
    raw_data = {str(k): v for k, v in item.items()}

    return {
        "company": company_name,
        "title": title,
        "job_id": job_id,
        "platform": platform,
        "link": link,
        "location": location,
        "description": description[:MAX_DESCRIPTION_LENGTH],
        "posted_date": posted_date,
        "status": "active",
        "raw_data": raw_data,
    }

def deduplicate_jobs(jobs):
    """Deduplicates a list of job dictionaries, retaining the most detailed records."""
    unique = {}
    missing_counter = 0
    for job in jobs:
        if not job:
            continue
        identity = get_job_identity(job)
        if identity.endswith("|title:"):
            missing_counter += 1
            identity += f"|invalid:{missing_counter}"
        if identity not in unique:
            unique[identity] = job
        elif len(job.get("description", "")) > len(unique[identity].get("description", "")):
            unique[identity] = job
    return list(unique.values())


# ==============================================================================
# Historical JSON Storage Functions
# ==============================================================================

def load_existing_jobs(filepath, company_name):
    """Loads rolling job history from company JSON files."""
    json_path = filepath.rsplit(".", 1)[0] + ".json"
    if not os.path.exists(json_path):
        md_path = filepath.rsplit(".", 1)[0] + ".md"
        if os.path.exists(md_path):
            try:
                os.remove(md_path)
            except OSError:
                pass
        return []

    try:
        with open(json_path, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, list):
                return data
    except Exception as exc:
        logger.error("%s: unable to read json history file: %s", company_name, exc)
    return []

def record_is_within_retention(job, today):
    """Evaluates whether a job record falls within the maximum age retention window."""
    date_value = job.get("first_seen") or job.get("captured") or job.get("last_seen")
    record_date = normalize_date(date_value)
    if not record_date:
        return True
    parsed_date = datetime.strptime(record_date, "%Y-%m-%d").date()
    age_days = (today - parsed_date).days
    if age_days < 0:
        return True
    return age_days <= MAX_AGE_DAYS

def save_jobs(company_name, jobs):
    """Saves active jobs to JSON history atomically, enforcing retention limits."""
    filepath = os.path.join(COMPANIES_DIR, f"{company_name}.json")
    today = datetime.now().date()
    active_jobs = [job for job in jobs if record_is_within_retention(job, today)]
    pruned = len(jobs) - len(active_jobs)

    if pruned:
        logger.info("%s: pruned %s jobs older than %s days", company_name, pruned, MAX_AGE_DAYS)

    temp_filepath = filepath + ".tmp"
    try:
        with open(temp_filepath, "w", encoding="utf-8") as file:
            json.dump(active_jobs, file, indent=2, ensure_ascii=False)
        os.replace(temp_filepath, filepath)
    except OSError as exc:
        logger.error("%s: failed to save json history: %s", company_name, exc)
        try:
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
        except OSError:
            pass
        raise
    return len(active_jobs), pruned


# ==============================================================================
# HTTP Helpers & Scraping Handlers
# ==============================================================================

def create_http_session():
    """Creates a curl_cffi HTTP session impersonating Chrome for browser parity."""
    return cffi_requests.Session(
        impersonate="chrome",
        timeout=REQUEST_TIMEOUT,
    )

def get_json_response(response):
    """Safely extracts JSON dictionary payloads from HTTP responses."""
    if response is None:
        return None
    try:
        data = response.json()
    except (ValueError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None

def fetch_page_with_scrapling(url):
    """Fetches complex HTML pages using Scrapling StealthyFetcher."""
    try:
        fetcher = StealthyFetcher()
        response = fetcher.fetch(url, headless=True)
        if response.status != 200:
            logger.warning("Scrapling returned HTTP %s for %s", response.status, url)
            return None
        return response
    except Exception:
        logger.exception("Scrapling request failed for %s", url)
        return None

def extract_anchor_jobs(response, base_url, description):
    """Extracts job candidates from HTML anchor links as a fallback scraper."""
    jobs = []
    for link_element in response.css("a"):
        title = normalize_text(link_element.text)
        href = link_element.attrib.get("href", "")
        if not title or len(title) < 7:
            continue
        job_url = resolve_job_url(base_url, href)
        if not job_url:
            continue
        jobs.append({
            "title": title,
            "link": job_url,
            "description": description,
        })
    return deduplicate_jobs(jobs)

def scrape_greenhouse(company_name, url):
    """Placeholder for Greenhouse scraper handler."""
    return []

def scrape_workday(company_name, url):
    """Placeholder for Workday scraper handler."""
    return []

def scrape_phenom(company_name, url):
    parsed = urlparse(url)
    api_url = f"{parsed.scheme}://{parsed.netloc}/api/v1/jobs?limit=50&sortBy=relevance"
    session = create_http_session()
    try:
        response = session.get(api_url, headers={"Accept": "application/json"})
        if response.status_code == 200:
            data = get_json_response(response)
            if isinstance(data, dict) and isinstance(data.get("jobs"), list):
                raw_items = []
                for item in data["jobs"]:
                    if not isinstance(item, dict):
                        continue
                    job_data = item.get("job", item)
                    if not isinstance(job_data, dict):
                        continue
                    raw_items.append(job_data)
                return deduplicate_jobs(raw_items)
    finally:
        session.close()

    response = fetch_page_with_scrapling(url)
    if response is None:
        return []
    return extract_anchor_jobs(response, url, "Description unavailable from Phenom fallback.")

def scrape_dayforce(company_name, url):
    parsed = urlparse(url)
    path_parts = [part for part in parsed.path.split("/") if part]
    if len(path_parts) < 2:
        return []
    client_code = path_parts[1].lower()
    api_url = f"{parsed.scheme}://{parsed.netloc}/api/v1/jobs"
    session = create_http_session()
    try:
        response = session.get(api_url, params={"clientCode": client_code, "country": "US", "limit": 100}, headers={"Accept": "application/json"})
        if response.status_code == 200:
            data = get_json_response(response)
            if isinstance(data, dict) and isinstance(data.get("Jobs"), list):
                return deduplicate_jobs(data["Jobs"])
    finally:
        session.close()

    response = fetch_page_with_scrapling(url)
    if response is None:
        return []
    return extract_anchor_jobs(response, url, "Description unavailable from Dayforce fallback.")

def scrape_cocc(company_name, url):
    response = fetch_page_with_scrapling(url)
    if response is None:
        return []
    items = []
    for element in response.css("a"):
        title = normalize_text(element.text)
        href = element.attrib.get("href", "")
        if not title or len(title) < 6:
            continue
        if not any(term in href.lower() for term in ("job", "career", "employment")):
            continue
        link = resolve_job_url(url, href)
        if not link:
            continue
        items.append({
            "title": title,
            "link": link,
            "description": "Description unavailable from COCC listing page.",
        })
    return deduplicate_jobs(items)

def scrape_generic(company_name, url):
    response = fetch_page_with_scrapling(url)
    if response is None:
        return []
    return extract_anchor_jobs(response, url, "Description unavailable from generic listing fallback.")


# ==============================================================================
# Platform Dispatch & Company Processing with Telemetry
# ==============================================================================

def scrape_company_platform(company_name, url, platform):
    handlers = {
        "greenhouse": scrape_greenhouse,
        "workday": scrape_workday,
        "phenom": scrape_phenom,
        "dayforce": scrape_dayforce,
        "cocc": scrape_cocc,
        "custom": scrape_generic,
    }
    handler = handlers.get(platform, scrape_generic)
    return handler(company_name, url)

def scrape_company(company_name, url):
    started = time.monotonic()
    platform = detect_platform(url)
    filepath = os.path.join(COMPANIES_DIR, f"{company_name}.json")

    print(f"{C.CYAN}[+] Scraping {C.BOLD}{company_name}{C.RESET}{C.CYAN} via {platform}...{C.RESET}")
    logger.info("Starting collection: company=%s platform=%s url=%s", company_name, platform, url)

    existing_jobs = load_existing_jobs(filepath, company_name)
    existing_by_identity = {}
    for job in existing_jobs:
        identity = get_job_identity(job)
        if identity not in existing_by_identity:
            existing_by_identity[identity] = job
        elif len(job.get("description", "")) > len(existing_by_identity[identity].get("description", "")):
            existing_by_identity[identity] = job

    try:
        raw_items = scrape_company_platform(company_name, url, platform)
    except Exception as exc:
        logger.exception("%s: collection failed due to exception: %s", company_name, exc)
        elapsed = time.monotonic() - started
        print(f"{C.RED}[!] Collection failed for {company_name}: {exc}. Existing history preserved.{C.RESET}\n")
        return {
            "company": company_name,
            "platform": platform,
            "new": 0,
            "updated": 0,
            "active": len(existing_jobs),
            "pruned": 0,
            "returned": 0,
            "filtered": 0,
            "status": "FAILED",
            "duration_seconds": round(elapsed, 2),
        }

    if raw_items is None:
        raw_items = []

    normalized_items = []
    for item in raw_items:
        normalized = normalize_job(company_name, platform, item)
        if normalized:
            normalized_items.append(normalized)

    normalized_items = deduplicate_jobs(normalized_items)

    filtered_items = []
    exclusion_counts = {}
    for item in normalized_items:
        kept, reason = evaluate_job_relevance(item.get("title", ""), item.get("description", ""), item.get("location", ""))
        if kept:
            filtered_items.append(item)
        else:
            exclusion_counts[reason] = exclusion_counts.get(reason, 0) + 1

    if exclusion_counts:
        logger.debug("%s: filtering exclusions breakdown: %s", company_name, exclusion_counts)

    today = today_string()
    new_count = 0
    updated_count = 0

    for item in filtered_items:
        identity = get_job_identity(item)
        existing = existing_by_identity.get(identity)
        if existing:
            existing["last_seen"] = today
            existing["status"] = "active"
            existing["raw_data"] = item["raw_data"]
            for field in ("job_id", "link", "location", "description", "posted_date", "platform"):
                if item.get(field):
                    existing[field] = item[field]
            if item.get("title"):
                existing["title"] = item["title"]
            updated_count += 1
        else:
            item["first_seen"] = today
            item["last_seen"] = today
            item["captured"] = today
            item["status"] = "active"
            existing_by_identity[identity] = item
            new_count += 1

    combined_jobs = list(existing_by_identity.values())

    try:
        total_active, pruned_count = save_jobs(company_name, combined_jobs)
    except Exception:
        logger.exception("%s: history save failed", company_name)
        return {
            "company": company_name,
            "platform": platform,
            "new": new_count,
            "updated": updated_count,
            "active": len(existing_jobs),
            "pruned": 0,
            "returned": len(normalized_items),
            "filtered": len(filtered_items),
            "status": "FAILED",
            "duration_seconds": round(time.monotonic() - started, 2),
        }

    if not normalized_items:
        status = "SUCCESS_EMPTY"
    elif not filtered_items:
        status = "SUCCESS_NO_MATCHES"
    else:
        status = "SUCCESS"

    elapsed = time.monotonic() - started
    logger.info(
        "%s: status=%s returned=%s filtered=%s new=%s updated=%s retained=%s pruned=%s duration=%.2fs",
        company_name, status, len(normalized_items), len(filtered_items), new_count, updated_count, total_active, pruned_count, elapsed,
    )

    print(f"{C.GREEN}[✓] Done. New: {new_count} | Updated: {updated_count} | History: {total_active} | Pruned: {pruned_count} | Status: {status}{C.RESET}\n")
    time.sleep(random.uniform(MIN_REQUEST_DELAY, MAX_REQUEST_DELAY))

    return {
        "company": company_name,
        "platform": platform,
        "new": new_count,
        "updated": updated_count,
        "active": total_active,
        "pruned": pruned_count,
        "returned": len(normalized_items),
        "filtered": len(filtered_items),
        "status": status,
        "duration_seconds": round(elapsed, 2),
    }


# ==============================================================================
# Main Execution Loop & Reporting
# ==============================================================================

def main():
    if os.name == "nt":
        os.system("cls")
    else:
        os.system("clear")

    print(f"{C.BOLD}{C.GREEN}" + "=" * 75 + f"{C.RESET}")
    print(f"{C.BOLD}{C.CYAN}JOB SCRAPER v{VERSION} STARTING{C.RESET}")
    print(f"Target Sites: {len(TARGET_URLS)}")
    print(f"Keywords: {KEYWORDS}")
    print(f"Security Title Terms: {len(SECURITY_TITLE_TERMS)}")
    print(f"Maximum History Age: {MAX_AGE_DAYS} days")
    print(f"Workday Page Size: {WORKDAY_PAGE_SIZE}")
    print(f"Workday Maximum Pages: {WORKDAY_MAX_PAGES}")
    print(f"Allow Empty Location: {ALLOW_EMPTY_LOCATION}")
    print(f"Workday Detail Fetches Cap: {MAX_WORKDAY_DETAIL_FETCHES}")
    print(f"{C.BOLD}{C.GREEN}" + "=" * 75 + f"{C.RESET}\n")

    run_started = utc_now()
    logger.info("Run started: version=%s targets=%s", VERSION, len(TARGET_URLS))

    summary_stats = {}
    for name, target_url in TARGET_URLS.items():
        try:
            result = scrape_company(name, target_url)
        except Exception:
            logger.exception("%s: uncaught company processing error", name)
            result = {
                "company": name,
                "platform": detect_platform(target_url),
                "new": 0,
                "updated": 0,
                "active": 0,
                "pruned": 0,
                "returned": 0,
                "filtered": 0,
                "status": "FAILED",
                "duration_seconds": 0,
            }
        summary_stats[name] = result

    total_new = sum(item["new"] for item in summary_stats.values())
    total_updated = sum(item["updated"] for item in summary_stats.values())
    total_returned = sum(item["returned"] for item in summary_stats.values())
    total_filtered = sum(item["filtered"] for item in summary_stats.values())
    total_pruned = sum(item.get("pruned", 0) for item in summary_stats.values())
    successful_runs = sum(item["status"] in ("SUCCESS", "SUCCESS_EMPTY", "SUCCESS_NO_MATCHES") for item in summary_stats.values())
    failed_runs = sum(item["status"] == "FAILED" for item in summary_stats.values())

    print(f"\n{C.BOLD}{C.GREEN}" + "=" * 75 + f"{C.RESET}")
    print(f"{C.BOLD}{C.CYAN}SCRAPE RUN COMPLETE — SUMMARY STATS{C.RESET}")
    print(f"{C.BOLD}{C.GREEN}" + "=" * 75 + f"{C.RESET}")
    print(f"New Roles: {C.BOLD}{C.GREEN}{total_new}{C.RESET}")
    print(f"Updated Existing Roles: {total_updated}")
    print(f"Pruned by Age: {total_pruned}")
    print(f"Collected Candidates: {total_returned}")
    print(f"Candidates Passing Filter: {total_filtered}")
    print(f"Successful Company Runs: {successful_runs}")
    print(f"Failed Company Runs: {failed_runs}")
    print("-" * 110)
    print(f"{'Company':<24} | {'New':<5} | {'Updated':<7} | {'History':<7} | {'Pruned':<6} | {'Status':<20}")
    print("-" * 110)

    for name, stats in summary_stats.items():
        status = stats["status"]
        if status == "FAILED":
            status_color = C.RED
        elif status in ("SUCCESS_EMPTY", "SUCCESS_NO_MATCHES"):
            status_color = C.YELLOW
        else:
            status_color = C.GREEN

        print(
            f"{name[:24]:<24} | "
            f"{stats['new']:<5} | "
            f"{stats['updated']:<7} | "
            f"{stats['active']:<7} | "
            f"{stats.get('pruned', 0):<6} | "
            f"{status_color}{status:<20}{C.RESET}"
        )

    total_history = sum(item["active"] for item in summary_stats.values())
    print("-" * 110)
    print(
        f"{C.BOLD}{'TOTAL':<24}{C.RESET} | "
        f"{C.BOLD}{total_new:<5}{C.RESET} | "
        f"{C.BOLD}{total_updated:<7}{C.RESET} | "
        f"{C.BOLD}{total_history:<7}{C.RESET} | "
        f"{C.BOLD}{total_pruned:<6}{C.RESET} | "
        f"{C.BOLD}{successful_runs} OK / {failed_runs} FAIL{C.RESET}"
    )

    print(f"{C.BOLD}{C.GREEN}" + "=" * 110 + f"{C.RESET}\n")

    run_completed = utc_now()
    logger.info(
        "Run completed: new=%s updated=%s returned=%s filtered=%s pruned=%s successful=%s failed=%s",
        total_new, total_updated, total_returned, total_filtered, total_pruned, successful_runs, failed_runs,
    )

    summary_json = os.path.join(COMPANIES_DIR, "scraper_run_summary.json")
    summary_payload = {
        "version": VERSION,
        "started_at": run_started,
        "completed_at": run_completed,
        "totals": {
            "new": total_new,
            "updated": total_updated,
            "returned": total_returned,
            "filtered": total_filtered,
            "pruned": total_pruned,
            "successful_companies": successful_runs,
            "failed_companies": failed_runs,
        },
        "companies": summary_stats,
    }

    try:
        with open(summary_json, "w", encoding="utf-8") as file:
            json.dump(summary_payload, file, indent=2, ensure_ascii=False)
        print(f"{C.CYAN}[-] JSON summary written to {summary_json}{C.RESET}")
    except OSError:
        logger.exception("Failed to write JSON summary")

    print(f"{C.CYAN}[-] Diagnostic log: {LOG_FILE}{C.RESET}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.warning("Run interrupted by user.")
        print(f"\n{C.YELLOW}[!] Run interrupted by user.{C.RESET}")
        sys.exit(130)
    except Exception:
        logger.exception("Fatal application error")
        print(f"{C.RED}[!] Fatal application error. Check the diagnostic log.{C.RESET}")
        sys.exit(1)