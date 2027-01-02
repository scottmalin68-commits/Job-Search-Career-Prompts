# Posting Collector

A local tool for capturing job postings and converting them into structured JSON records for use with the **Job Posting Intelligence Engine (JPIE)**.

Posting Collector helps preserve the contents of a job opportunity in a consistent format so the posting can be reviewed and analyzed later, even if the original listing changes or disappears.

## What it does

The collector accepts job-posting information supplied as:

- A job-posting URL
- Screenshots of the posting
- Copied posting text

It then guides you through a capture workflow and produces a JSON record aligned with the JPIE schema.

The project documentation describes two processing paths:

| Path | API key | Purpose |
| --- | --- | --- |
| Local/browser-assisted capture | No | Capture and structure posting information without requiring an external model API key. |
| AI-assisted processing | Yes | Use an API-backed workflow to help process the supplied posting information. |

The exact available options and steps are described in the User Manual.

## Repository contents

| File | Purpose |
| --- | --- |
| `Posting_Collector_v3.2.0.py` | Main Python application. |
| `Posting Collector Get Started Guide.md` | Windows-oriented setup and first-run instructions. |
| `Posting Collector User Manual.md` | Detailed usage and workflow reference. |

## Requirements

- Windows (the supplied Get Started Guide uses PowerShell).
- A supported Python installation.
- The Python packages listed or installed by the setup instructions.
- An API key only if you choose the API-assisted processing path.

The application uses `ttkbootstrap` for its graphical interface. Install it in the Python environment used to run the collector:

```powershell
py -m pip install ttkbootstrap
```

## Getting started

1. Open PowerShell.
2. Follow **[Posting Collector Get Started Guide](Posting%20Collector%20Get%20Started%20Guide.md)** for setup.
3. Launch `Posting_Collector_v3.2.0.py` using the Python command specified in the guide.
4. Provide a posting URL, screenshots, or copied text.
5. Follow the selected capture/processing path.
6. Save the resulting JSON record and retain it with the source posting information as appropriate.

For complete operating instructions, see the **[Posting Collector User Manual](Posting%20Collector%20User%20Manual.md)**.

## Where it fits in the job-search workflow

Posting Collector is the **capture and normalization layer**. It is intended to turn source material into a structured posting record; it is not a replacement for the downstream job analysis process.

A typical workflow is:

1. **Capture:** Preserve the posting and its available source information with Posting Collector.
2. **Analyze:** Use the resulting JSON with the Job Posting Intelligence Engine.
3. **Investigate and evaluate:** Use the repository's employer-investigation and candidate-fit tools to examine the opportunity in greater depth.

Keeping capture separate from analysis makes it easier to preserve the original job information and reuse the structured record across downstream tools.

## Documentation and version notes

- [Get Started Guide](Posting%20Collector%20Get%20Started%20Guide.md)
- [User Manual](Posting%20Collector%20User%20Manual.md)

The main application currently present in this directory is named `Posting_Collector_v3.2.0.py`. The accompanying documentation identifies itself as version 3.1.0; check the application and guide when following version-specific instructions, and keep the documentation aligned as the tool evolves.

---

**Part of the [Job Search & Career Development repository](../README.md).**
