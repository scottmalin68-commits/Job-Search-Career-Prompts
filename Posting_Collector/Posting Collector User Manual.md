# Posting Collector User Manual

Version 3.3.0 · January 2027

## What it does

Posting Collector turns a job posting into a JSON record that follows the Job Posting Intelligence Engine schema. You give it a link, screenshots or text. Then you pick one of two paths:

| Path | Needs an API key | What you get |
| --- | --- | --- |
| Build JSON | Yes (not for Ollama) | A checked `.json` file |
| Save prompt | No | A filled prompt to paste into an AI chat |

## What you need

- Windows with Python 3.10 or newer
- `Posting_Collector.py` and `engine_llm.py` in the same folder
- Your engine prompt file (text or Markdown)
- Your resume or profile (text or Markdown, optional). Word and PDF files won’t work.

## Install

Open PowerShell and run:

```
py -m pip install "scrapling[fetchers]" keyring ttkbootstrap
scrapling install
```

For screenshots (optional):

```
py -m pip install pillow
winget install UB-Mannheim.TesseractOCR
```

Then start it from the script folder:

```
py .\Posting_Collector.py
```

The app checks for required pieces at startup and lists anything missing. It can’t tell if you skipped `scrapling install`.

## First-time setup

In section 01, Workspace Settings, set these. They’re saved for next time. Use Browse to pick the files and folder.

- **Engine prompt:** required. The file needs a “# VERSION:” line near the top, which Build JSON and Check JSON file use.
- **Resume / profile:** without it, the record has no fit scores.
- **Output folder:** where output goes.
- **Home area:** for example, Hartford, CT. Used for the location check.

Leave your street address, phone number and ID numbers out of your resume file. It gets copied into every prompt.

## Get a posting

### From a link

Paste the link and click **Grab posting**. It tries a quick request first, then a hidden browser. This can take a minute.

### LinkedIn and Indeed

The app won’t pull from these sites. Their terms ban scraping and your account could get flagged. Use screenshots or copy and paste.

1. Open the posting and expand any “see more” parts.
2. Press Win+Shift+S and snip part of it.
3. Click **Paste screenshot**.
4. Scroll and repeat, top to bottom. Overlap a few lines. Exact repeated lines are removed.
5. Fix any misreads, then type the company and position.

You can also use **Add image files**. Files are read in name order. Screenshots are read on your PC.

### Text

Click in the big box and paste, or use **Open text file**.

## Check it before you build

- **Company and position:** these go in the filename and the record.
- **Checklist:** looks for words about duties, requirements, pay, location and date. A check mark doesn’t mean that part is complete.
- **Posting content tab:** edit anything that’s wrong.
- **Removed content tab:** what the cleanup cut. Copy back anything you need.

The app stops you if the text is under 800 characters or has no duties or requirements.

## Build the JSON with an API key

### Add a key

Click **AI keys**, fill in the fields and click **Add**.

| Type | Use it for | Key |
| --- | --- | --- |
| gemini | Google Gemini | Required |
| openai-compatible | OpenAI, Groq, OpenRouter, Mistral | Required |
| ollama | A model on your own PC | None |

For other services, change the base URL and model name to what that service lists.

Entries are tried top to bottom. Use **Move up** to change the order. If one fails, the next one is used. There’s no test button, so a typo shows up on your first build.

Gemini limits are per Google project, not per key. Extra keys in one project don’t help. Making extra accounts to get around limits may break a service’s terms.

For Ollama, set the `OLLAMA_CONTEXT_LENGTH` environment variable to 32768 or more and restart Ollama. Otherwise it may cut off the prompt.

### Build

Click **Build JSON**. The app checks the answer against the schema. If it fails, it asks the AI to fix it, up to 3 tries in total. A record that still fails isn’t saved.

## Build without a key

1. Click **Save prompt**.
2. Paste the whole file into an AI chat.
3. Save the JSON it gives you to a file.
4. Click **Check JSON file** and pick it.

The check reports problems but doesn’t fix them. Paste the errors back into the chat and ask for the full JSON again.

## What the schema check covers

It checks keys, value types, allowed values and list limits. It can’t tell if the AI’s facts, scores or GO / HOLD / NO\_GO are right. Read the record before you rely on it.

## Your files and privacy

| Item | Where it lives |
| --- | --- |
| Settings | `C:\Users\<you>\.grab_posting.json` |
| API keys | Windows Credential Manager, under `grab_posting` |
| Record | `Posting-Company-Position-YYYYMMDD.json` |
| Filled prompt | Same name, ending in `-prompt.txt` |

- **Build JSON** sends your resume and the posting to the AI you picked. Free tiers may use it to improve their models.
- Filled prompts contain your resume. Don’t commit them to a public repo.
- Existing files aren’t overwritten. A number is added to the name.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| “Something is missing” | Run the install command it shows. |
| “Job no longer available” | Open the link in a private window. If it loads, use paste or screenshots. |
| Text looks off or too short | Paste the posting into the box. |
| Every AI entry failed, HTTP 401 or 403 | Remove the key and add it again. |
| HTTP 404 | Check the model name and base URL. |
| HTTP 429 | You hit a limit. Wait, or add another service. |
| Answer got cut off | Use a model with a higher output limit. |
| Screenshot needs Tesseract | Install it, then restart the app. |
| Screenshot text is wrong | Zoom the page in before you snip. |

## Version history

The changelog is at the top of `Posting_Collector.py`.
