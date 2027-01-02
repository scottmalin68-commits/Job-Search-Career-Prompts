# Posting Collector

<p align="center">
  <strong>Capture job postings. Preserve the details. Prepare structured records for analysis.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-3.3.0-2563EB?style=for-the-badge" alt="Version 3.3.0">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/platform-Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/interface-Desktop%20GUI-0F766E?style=for-the-badge" alt="Desktop GUI">
</p>

Posting Collector is a Windows desktop application that captures job-posting information and prepares it for use with the **Job Posting Intelligence Engine (JPIE)**. It helps preserve the details of an opportunity so they can be reviewed and analyzed later—even if the original posting changes or disappears.

## At a glance

- Capture postings from supported job-board and employer URLs.
- Use screenshots or pasted text when direct retrieval is unavailable.
- Review and correct the captured posting before processing.
- Generate a structured JSON record with an AI provider, or save a completed prompt for use in an AI chat.
- Check manually generated JSON against the selected engine prompt's schema.

## Application preview

The screenshot below shows the Posting Collector desktop interface and its posting-capture workflow.

<p align="center">
  <img src="Posting_Collector.jpeg" alt="Posting Collector desktop application interface" width="900">
</p>

## How it works

1. **Configure the workspace** — Select the JPIE engine prompt, optional resume/profile, output folder and home area.
2. **Capture a posting** — Paste a supported job URL, add screenshots, or paste/open posting text.
3. **Review the content** — Confirm the company and position, inspect the captured text, and correct any extraction errors.
4. **Choose an output path** — Build a validated JSON record with an AI provider, or save a filled prompt for an AI chat.
5. **Keep the result** — Save the JSON record or prompt output for downstream job analysis.

## Processing options

| Option | AI API key | Result |
| --- | --- | --- |
| **Build JSON** | Required for hosted providers; not required for Ollama | Generates a JSON record and checks it against the engine schema before saving. |
| **Save prompt** | Not required | Creates a filled prompt that can be submitted to an AI chat separately. |
| **Check JSON file** | Not required | Checks an existing JSON record against the selected engine prompt's schema. |

Supported AI provider types include Google Gemini, OpenAI-compatible services, and locally hosted Ollama models.

## Capture methods and limitations

| Method | Notes |
| --- | --- |
| Job-posting URL | Attempts to retrieve and extract the posting from supported sites. |
| Screenshots | Uses local OCR support through Pillow and Tesseract. |
| Pasted/opened text | Useful when a site blocks retrieval or when you already have the posting text. |

**LinkedIn and Indeed:** Posting Collector does not scrape these sites. Use screenshots or copied posting text instead. This avoids relying on automated retrieval from sites whose terms restrict scraping.

## Requirements

- Windows
- Python 3.10 or newer
- `scrapling[fetchers]`
- `keyring`
- `ttkbootstrap`
- `engine_llm.py` in the same directory as the main application

Optional screenshot support:
- `pillow`
- Tesseract OCR

An AI provider is optional if you use **Save prompt**. Hosted AI providers require their own API key; Ollama can run locally.

## Installation

Open PowerShell and install the required packages:

```powershell
py -m pip install "scrapling[fetchers]" keyring ttkbootstrap
scrapling install
```

For screenshot/OCR support:

```powershell
py -m pip install pillow
winget install UB-Mannheim.TesseractOCR
```

Run the application from its folder:

```powershell
py .\Posting_Collector.py
```

For complete setup instructions, see the **[Get Started Guide](Posting%20Collector%20Get%20Started%20Guide.md)**.

## Repository contents

| File | Description |
| --- | --- |
| [`Posting_Collector.py`](Posting_Collector.py) | Main desktop application. |
| [`engine_llm.py`](engine_llm.py) | AI-provider integration and JSON/schema processing. |
| [`Posting Collector Get Started Guide.md`](Posting%20Collector%20Get%20Started%20Guide.md) | Installation and first-run instructions. |
| [`Posting Collector User Manual.md`](Posting%20Collector%20User%20Manual.md) | Detailed operating instructions, workflows and troubleshooting. |
| `Posting_Collector.jpeg` | Application screenshot displayed above. |

## Where it fits in the job-search workflow

Posting Collector is the **capture and normalization layer**—not the final job-evaluation tool.

```text
Job posting
    |
    v
Posting Collector
    |
    v
Structured JSON record
    |
    v
Job Posting Intelligence Engine
    |
    v
Further company research and candidate-fit evaluation
```

Separating capture from analysis preserves a reusable record of the original opportunity and gives downstream tools a consistent input.

## Privacy and handling

- Your workspace settings are stored locally in `~/.grab_posting.json`.
- API keys are stored through Windows Credential Manager using `keyring`.
- When using a hosted AI provider, your resume/profile and job-posting content are sent to that provider for processing.
- Filled prompts can contain your resume/profile. Review them before sharing or committing them to a repository.

See the **[User Manual](Posting%20Collector%20User%20Manual.md)** for the full privacy notes, operating details and troubleshooting guidance.

---

**Part of the [Job Search & Career Development repository](../README.md).**
