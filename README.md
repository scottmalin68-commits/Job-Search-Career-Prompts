<p align="center">
  <img src="BANNER_Job-Search-Career-Prompts.png" width="85%" alt="Job Search and Career Prompts banner">
</p>

<h1 align="center">Job Search & Career Development</h1>
<h3 align="center">Prompts, Intelligence Tools & Automation</h3>
<h3 align="center">By Scott Malin — Cybersecurity & Automation</h3>

<p align="center">
A collection of practical prompts, structured workflows, and automation tools for making job-search and career decisions with better evidence, consistency, and control.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge">
  <img src="https://img.shields.io/badge/Focus-Career_Intelligence-purple?style=for-the-badge">
  <img src="https://img.shields.io/badge/Includes-Prompts_+_Automation-orange?style=for-the-badge">
  <img src="https://img.shields.io/badge/README_Upgraded-Dec_28_2026-blue?style=for-the-badge">
</p>

---

## About this repository

This repository brings together tools for different stages of a job search and longer-term career development. It includes individual prompts, multi-step analysis engines, structured-data workflows, and local automation.

The intended audience includes job seekers, experienced professionals evaluating a career move, and people who want a more systematic way to organize career information and assess opportunities.

You do not need to adopt the entire workflow. Most resources can be used independently, while others are designed to work together.

## Guiding principles

The tools are built around a few consistent ideas:

- **Evidence before claims:** Career materials should be grounded in documented experience, not invented achievements or inflated proficiency.
- **Traceability:** Keep source information distinct from analysis, interpretation, and generated content.
- **Useful structure:** Use repeatable workflows and structured outputs where they make results easier to review, compare, or automate.
- **Decision support, not decision replacement:** Analysis can identify signals, gaps, and risks; the person using it remains responsible for the decision.
- **Security-minded handling:** Treat job postings, employer information, personal career data, and model inputs with appropriate care.

The goal is not to game hiring systems. It is to help people present their actual experience clearly and make more informed career decisions.

## Featured tools

A selection of tools that illustrate the repository's different approaches. Versions are shown where they are defined in the source files.

### Job discovery and posting intelligence

- **[Omnivore — direct job-board collection and evaluation](omnivore-and-overwatch/omnivore/)** — Local Python tooling for collecting postings from company career sites and evaluating captured opportunities. The folder includes the scraper, target/keyword generator, evaluator, configuration, and install guide. Current source versions: scraper **1.8.11**, target generator **1.2.0**, evaluator **1.9.12**.
- **[Job Posting Intelligence Engine — JSON Branch](Job%20Posting%20Intelligence%20Engine%20-%20JSON%20Branch.md)** (**2.1.10**) — Structured analysis of a posting, including role fit, evidence quality, technical requirements, risk signals, and a machine-readable result.
- **[Job Posting Snapshot & Preservation Engine](Job%20Posting%20Snapshot%20%26%20Preservation%20Engine.md)** — Supports retaining a record of a posting and its source details for later review.

### Employer research and candidate fit

- **[Unified Posting Investigation Engine — JSON](The%20Unified%20Posting%20Investigation%20Engine%20-%20JSON.md)** (**1.4.1**) — A modular investigation workflow for examining employer and posting signals.
- **[Competency Signal Fit Engine](Competency%20Signal%20Fit%20Engine.md)** (**1.4.3**) — Evidence-weighted comparison of a candidate's documented competencies with role requirements.
- **[Universal Job Fit Evaluation Prompt](Universal%20Job%20Fit%20Evaluation%20Prompt.md)** — General-purpose job-fit evaluation, with separate JSON and API-oriented variants also available in the repository.

### Interview preparation and career materials

- **[OSINT JSON → Interview Prep Renderer](OSINT%20JSON%20-%20Interview%20Prep%20Renderer.md)** (**1.3.1**) — Converts investigation findings and candidate context into a concise interview-preparation brief.
- **[The Final Questions](interview_tools/The%20Final%20Questions.md)** (**1.3.1**) — Produces role-appropriate questions for the end of an interview.
- **[CV Landmines](CV%20Landmines.md)** (**1.1.3**) — Adversarial quality checks for potential weaknesses and inconsistencies in resumes and related materials.
- **[Professional Identity Discovery Engine](Professional%20Identity%20Discovery%20Engine.md)** and **[Technology Depth Discovery Engine](Technology%20Depth%20Discovery%20Engine.md)** — Evidence-based career narrative and technology-proficiency analysis.

## Showcase & Demonstrations

The following companion pages provide an introduction to selected prompts, including their intended workflows, capabilities, examples, and usage guidance. The GitHub repository remains the authoritative source for the prompt files and their current versions.

### Job Discovery and Investigation
- [Job Posting Intelligence Engine](https://sites.google.com/view/job-posting-intel-engine/home) — Structured job-posting analysis and evaluation.
- [Hiring Manager Detective](https://sites.google.com/view/hiringmanagerdetective/home) — Research and analysis of hiring contacts.

### Resume Preparation and Screening
- [Resume Customization Prompt](https://sites.google.com/view/resume-customization-prompt/home) — Evidence-based resume customization.
- [ATS Resume Scanner Simulator](https://sites.google.com/view/ats-resume-scanner-simulator/home) — Resume screening and ATS-oriented evaluation.

### Interview Preparation
- [Interview Confidence & Fit](https://sites.google.com/view/interview-confidence-fit/home) — Interview preparation and candidate-role alignment.
- [Pre-Interview Quick Reference](https://sites.google.com/view/pre-interviewquickref/home) — Preparation of concise interview reference material.
- [The Final Questions](https://sites.google.com/view/finalquestions/home) — Develops role-appropriate questions to ask at the end of an interview.

## Core career-data workflow

<p align="center">
  <img src="Workflow.png" width="85%" alt="Core career data workflow">
</p>

A recurring theme across the repository is the value of maintaining a reliable source of career information before generating resumes, interview materials, or fit assessments.

1. **Capture:** [Career Interview Data Collector](Career%20Interview%20Data%20Collector.md) gathers responsibilities, accomplishments, metrics, tools, leadership examples, and interview stories.
2. **Consolidate:** [Master Skills & Experience Summary Generator](Master%20Skills%20%26%20Experience%20Summary%20Generator.md) organizes that information into a reusable career reference.
3. **Maintain and improve:** [Career Data Enhancer](Career%20Data%20Enhancer.md) and [Master Summary Maintenance Engine](Master_Summary_Maintenance_Engine.md) help identify missing detail and keep the reference current.

This foundation can then support fit analysis, employer research, resume development, and interview preparation.

## Quick start

For a guided path through the collection, see the [Job Seeker's Playbook v2.2](Job_Seekers_Playbook_v2.2.docx). It is intended as a map of the resources, not a requirement to run every tool.

A practical sequence is:

1. **Govern your career data** — establish and maintain a reliable career summary.
2. **Find opportunities** — optionally use Omnivore to collect postings from selected company career sites.
3. **Investigate postings and employers** — use the posting intelligence and investigation tools to examine requirements, evidence, and risk signals.
4. **Assess fit** — use a fit engine to compare documented experience with the role.
5. **Prepare materials** — develop role-specific application materials and run quality checks.
6. **Prepare for interviews** — convert research into a concise brief and develop questions for the interview.
7. **Learn and adjust** — use post-interview, rejection-analysis, and career-maintenance resources where appropriate.

The sequence is flexible. Start with the resource that addresses the problem you are trying to solve.

## Repository guide

The collection is organized around these areas. File names are shown as they appear in the repository; some related resources are grouped together to make discovery easier.

### Career discovery and positioning
- Master Skills & Experience Summary Generator
- Career Profile Discovery Engine, Career Profile Distiller, and Career Profile Gap Analysis Engine
- Professional Identity Discovery Engine and Technology Depth Discovery Engine
- Senior Positioning & Credibility Engine
- Overqualification Narrative Architect
- Role-Based Market Skill Expansion Advisor
- Career Gap Analysis & Skills Enrichment Prompt

### Application materials and professional branding
- The Total Resume Architect
- Strategic Integrity Resume Engine and resume customization resources
- Resume Redline and Resume Quality Reviewer
- ATS Resume Scanner Simulator and related ATS tools
- Proof-of-Work Extractor and First-Pass Impact Optimizer
- Cover Letter Quality Reviewer
- CV Landmines
- Career Landing Page Engine and operational guide

### Job search, intelligence, and risk analysis
- Job Posting Intelligence Engine — JSON Branch
- Unified Posting Investigation Engine
- Universal Job Fit Evaluation Prompt and related variants
- AI Job Scout & Fit Evaluator
- Job posting red-flag analysis
- Job Posting Snapshot & Preservation Engine and supporting utilities
- Dead Job Posting Recovery Engine
- Customizable Job Scanner and Personal Labor Market Intelligence System
- Target Employer Intelligence Engine and Company Technical Intelligence Engine
- Omnivore job-board collection and evaluation tools

### Interview preparation and follow-through
- The Final Questions
- OSINT JSON interview-preparation and NotebookLM renderers
- Interview Confidence & Fit Prompt and Proactive Interview Mastery Coach
- Interview and Technical Interview Pressure Simulators
- Behavioral Interview Story Distillation and diagnostic tools
- Interview Intelligence, Pre-Interview Intelligence Dossier, and Interviewer Intelligence
- Recruiter Screening Interview Prep
- Universal Interview Architect and usage guide
- Post-Interview Rapid Recall, Thank You Note, and Signal & Follow-Up tools
- AI Voice Interview Suite

### Career data governance and enhancement
- Career Interview Data Collector
- Career Data Enhancer
- Career Signal Integrity Engine
- Master Summary Maintenance Engine
- Competency Signal Fit Engine

### LinkedIn and networking
- LinkedIn Profile Surgeon and positioning resources
- LinkedIn/Resume Conflict Checker and Canonical Mirror Engine
- Connection Request Note Generator
- Hiring Manager Outreach Engine
- Mentor Recommendation Outreach Generator
- Contacts Collector and Reference Auditor
- LinkedIn Referral & Investigative Engine
- LinkedIn Authority Signal and profile-analysis tools

### Negotiation, resilience, and career momentum
- Safe Offer Negotiation Assistant
- Rejection Intelligence & Action Advisory Engine
- Daily Momentum Engine
- Elevator Pitch Generator
- Career Transition Announcement Builder

### Automation and market intelligence
- **[Omnivore](omnivore-and-overwatch/omnivore/)** — direct company-board collection and local job-fit evaluation.
- **[OverWatch](omnivore-and-overwatch/overwatch/)** — OSINT search and investigation utilities, including query generation, hunt execution, and report processing.
- Career Calibration Engine
- Opportunity Intelligence & Positioning Engine
- Hiring Intent Intelligence Engine
- Hiring Manager KPI Mapper and Hiring Manager Detective
- PowerShell helpers and orchestration resources

Additional career-workflow tooling is in development. Details will be shared as those projects are ready to be introduced.

## Version history

The repository evolves as individual prompts and tools are revised. For authoritative version information, consult the version and changelog headers inside each resource; those may be newer than this repository-level summary.

- **v5.2 — December 2026:** README refresh and showcase updates, including the addition of The Final Questions showcase, improved resource navigation, and an updated README revision badge.
- **v5.1 — October 2026:** Previous repository-level release summary, including the Omnivore addition, API fit-prompt updates, and Playbook v2.2.
- **v5.0 — September 2026:** Expanded posting intelligence, interview-closing questions, competency fit analysis, and prompt hardening.
- **v4.0 — August 2026:** Expanded employer/posting investigation and interview-preparation workflows.
- **v3.0 — June 2026:** Broader career-workflow expansion, including resilience, post-interview recall, and ATS-oriented resources.
- **v2.0 — March 2026:** Added the integrity and security-first philosophy and expanded the core toolkit.

Earlier changes are available in the repository's commit history.

## README changelog

- **December 28, 2026:** Added a README-upgraded date badge and updated the revision history to reflect the December repository README refresh.
- **December 27, 2026:** Added the The Final Questions showcase and refined featured-resource references.
- **December 26, 2026:** Updated showcase references and refined repository navigation.

## Related repositories

- [Cybersecurity Prompts](https://github.com/scottmalin68-commits/Cybersecurity-Prompts)
- [Cybersecurity Learning Prompts](https://github.com/scottmalin68-commits/Cybersecurity-Learning-Prompts)
- [Misc AI Prompts](https://github.com/scottmalin68-commits/Misc-AI-Prompts)
- [PowerShell Security & Automation](https://github.com/scottmalin68-commits/Powershell_Scripts)
- [GitHub Profile](https://github.com/scottmalin68-commits)

## Support

These resources are free and open source. If you find them useful, optional support is available through [Patreon](https://patreon.com/ScottMalin68).

## License

MIT License — see [LICENSE](LICENSE) for details.
