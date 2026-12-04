# Omnivore — Installation & Setup Guide

Omnivore is an automated job discovery, screening, and evaluation pipeline built for Python 3.10+. It uses local LLM triage via Ollama alongside cloud models to filter and score career opportunities against candidate profiles.
Author: Scott Malin, CISSP
Version 1.2.0

---

## What Omnivore Is

Omnivore is a personal job-search pipeline that scrapes targeted company career boards, filters for relevant cybersecurity roles, and scores them against a detailed candidate profile using a hybrid local + cloud LLM approach.

It is built for high-volume, high-signal screening: reduce the manual effort of checking dozens of ATS pages every day while still applying rigorous, profile-specific evaluation instead of generic keyword matching.

### Pipeline Overview

1. **Targeting (optional)**  
   `Omnivore - Job Board Target.md` helps identify which company boards are worth monitoring for remote or local cybersecurity roles.

2. **ATS Discovery (optional)**  
   `Omnivore - ATS Config Discovery.py` probes Workday and similar platforms to locate the correct API endpoints or site slugs, and can automatically append them to your scraper config.

3. **Scraping & Filtering**  
   `Omnivore - Job Board Scraper.py` pulls listings from a configurable list of company boards (Workday, Greenhouse, and others). It applies title and keyword filters, drops excluded titles, normalizes the data, and maintains a rolling 30-day JSON history per company.

4. **Two-Stage Evaluation**  
   `Omnivore - Job Fit Evaluator.py` reads the scraped jobs and the candidate profile:
   - **Stage 1 (local)**: Ollama performs a fast triage score.
   - **Stage 2 (cloud)**: Promising roles are sent to Gemini for a deeper, structured evaluation against the full career profile. Results include category scores, overall fit, deal-breakers, and a summary.

5. **Interactive Review**  
   `Omnivore - Interactive Reviewer.py` provides a terminal UI (curses) for browsing the scored results, inspecting details, and deciding next actions.

---

## Changelog

### v1.2.0
- Updated configuration instructions to reflect the new TOML-based external configuration system (`Omnivore - Job Board Scraper.config` and `Omnivore - Job Fit Evaluator.toml`).
- Added documentation for automated endpoint appending in the ATS Discovery utility.

---

## System Requirements

1. Python 3.10 or higher
Verify your version:
python --version
2. Ollama (for Stage 1 Local Triage)
- Download and install from ollama.com.
- Pull the recommended local triage model:
ollama pull llama3.1
- Ensure the Ollama service is running locally (http://localhost:11434).

---

## 1. Environment Setup

Clone the repository and set up a Python virtual environment:

Create virtual environment:
python -m venv venv

Activate on Windows (PowerShell):
.\venv\Scripts\Activate.ps1

Activate on Linux / macOS:
source venv/bin/activate

---

## 2. Install Required Dependencies

Create a file named requirements.txt in your project root with the package contents shown below, then install the package requirements:

scrapling>=0.2.0
curl_cffi>=0.7.0
patchright>=0.1.4
openai>=1.0.0
windows-curses>=2.4.0; sys_platform == 'win32'
tomli>=2.0.0; python_version < '3.11'

Run the installation command:

pip install -r requirements.txt

Note: windows-curses is required on Windows systems for Omnivore - Interactive Reviewer.py.

---

## 3. Install Browser Binaries

Install Chromium binaries required for JavaScript-rendered ATS pages and fallback scraping:

python -m patchright install chromium

---

## 4. Configuration

Omnivore uses modular TOML configuration files to manage settings, API keys, paths, and filters cleanly without editing source code.

1. **Gemini API Keys:**
   - Get your keys from Google AI Studio (https://aistudio.google.com).
   - Add your keys into the `gemini_api_keys` array inside `Omnivore - Job Fit Evaluator.toml`.

2. **Email Reporting Setup (Optional):**
   - Open `Omnivore - Job Fit Evaluator.toml` and locate the Email Summary Settings section.
   - Fill in your `mail_from`, `mail_to`, and `app_password` (use a Google App Password if using Gmail).

3. **Target URLs & Keywords:**
   - Open `Omnivore - Job Board Scraper.config` to update target company boards, search keywords, and exclusion terms. Alternatively, use the ATS Discovery utility to automatically populate new targets.

4. **Career Profile:**
   - Ensure your master candidate skills summary markdown file path is correctly set in `Omnivore - Job Fit Evaluator.toml` under `resume_path`.

---

## 5. File Structure

Ensure all pipeline scripts, configuration files, prompts, and assets are in the same directory:

- requirements.txt
- Omnivore - Job Board Scraper.py
- Omnivore - Job Board Scraper.config
- Omnivore - Job Fit Evaluator.py
- Omnivore - Job Fit Evaluator.toml
- Omnivore - Interactive Reviewer.py
- Omnivore - ATS Config Discovery.py
- Omnivore - Job Board Target.md
- Lite Job Fit Evaluation Prompt - API Call.md
- Universal Job Fit Evaluation Prompt - API Call.md

---

## Execution Order

1. Generate targeting strategy (optional):
   - Review `Omnivore - Job Board Target.md` to discover potential remote and local target boards.
2. Discover ATS endpoints (optional):
python "Omnivore - ATS Config Discovery.py"
3. Run the Scraper:
python "Omnivore - Job Board Scraper.py"
4. Run the Evaluator:
python "Omnivore - Job Fit Evaluator.py"
   - Once completed, the evaluator generates a summary report and sends an HTML summary email if configured.
5. Review Results in Terminal UI:
python "Omnivore - Interactive Reviewer.py"