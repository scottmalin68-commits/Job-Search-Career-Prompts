# Posting Collector Get Started Guide

For version 3.3.0 · January 2027 · Windows

Run the commands below in PowerShell.

## What you need

| Item | Needed? | What it’s for |
| --- | --- | --- |
| Python 3.10 or newer | Yes | Runs the app |
| Scrapling | Yes | Grabs postings |
| keyring | Yes | Stores API keys |
| ttkbootstrap | Yes | The app’s look |
| Pillow and Tesseract | Only for screenshots | Reads text from images |
| API key or Ollama | Only for Build JSON | The AI that builds the record |

## 1. Install Python

Check what you have:

```
py --version
```

If it’s missing or older than 3.10:

```
winget install Python.Python.3.13
```

Close PowerShell and open it again.

## 2. Install the required libraries

```
py -m pip install "scrapling[fetchers]" keyring ttkbootstrap
scrapling install
```

`scrapling install` downloads the browser it uses, so give it a few minutes. If PowerShell says `scrapling` isn’t recognized, reopen PowerShell. If that doesn’t help, add your Python `Scripts` folder to PATH.

## 3. Add screenshot support (optional)

```
py -m pip install pillow
winget install UB-Mannheim.TesseractOCR
```

## 4. Set up an AI (optional)

Pick one, or skip this and use **Save prompt**.

- **Gemini:** create a key in Google AI Studio at https://aistudio.google.com/apikey
- **Another service:** create a key on its website. It needs to be OpenAI-compatible.
- **Ollama (on your PC):** run `winget install Ollama.Ollama`, then download a model. Set `OLLAMA_CONTEXT_LENGTH` to 32768 or more and restart Ollama.

## 5. Get the files

Put these in one folder:

- `Posting_Collector.py`
- `engine_llm.py`

Have your engine prompt file ready, and your resume as a text or Markdown file if you want fit scores.

## 6. Run it

```
cd C:\path\to\your\folder
py .\Posting_Collector.py
```

## 7. Your first posting

1. Pick your engine prompt, resume, output folder and home area.
2. If you have a key, click **AI keys** and add it.
3. Paste a job link and click **Grab posting**. For LinkedIn or Indeed, use screenshots or paste the text.
4. Check the company, position and text.
5. Click **Build JSON** or **Save prompt**.

For more detail and troubleshooting, see the Posting Collector User Manual.
