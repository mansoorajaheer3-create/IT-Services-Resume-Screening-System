# IT Services Resume Screening System

This starter project receives a PDF/DOCX resume from Power Automate, extracts readable text, checks the recruiter-configured keyword phrases, and returns a JSON result.

## Important matching rule

`recruiter_requirements/requirements.json` currently contains every phrase supplied by the recruiter under `mandatory_keywords`. The code uses case-insensitive phrase matching and requires **all** listed phrases for `all_mandatory_keywords_matched` to be true.

This is deliberately strict. Your list includes service offerings, sales methods, and geographic markets. A candidate's resume may describe equivalent experience using different wording, so review the keyword list and test it against representative resumes before using it operationally. This tool does not establish candidate capability or suitability; a recruiter should review results before making employment decisions.

## Requirements

- Windows 10/11
- Python 3.10+
- VS Code
- Your existing `.venv` can be reused if it is inside this project folder.

## Install

Open a VS Code terminal in this project folder.

Command Prompt:
```bat
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

If you do not have `.venv` in this folder:
```bat
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

## Run the API

```bat
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Keep this terminal open while testing. Open these local pages in your browser:
- Health check: http://127.0.0.1:8000/health
- API test page: http://127.0.0.1:8000/docs

The health check should return `status: ok` and the configured job title/keyword count.

## Test a resume locally

1. Open `http://127.0.0.1:8000/docs`.
2. Expand `POST /screen-resume`.
3. Click **Try it out**.
4. Choose a PDF or DOCX resume.
5. Optionally enter sender email and candidate name.
6. Click **Execute**.
7. Inspect the JSON response.

Results are also saved under `screening_results/`; logs are saved under `logs/screening.log`.

## Power Automate connection (later stage)

Do not use `http://127.0.0.1:8000` as the URL in a cloud flow: that address is only reachable from your own computer. Power Automate Cloud needs a secure, authenticated HTTPS endpoint/tunnel or an appropriate gateway/hosted service. The HTTP action may require a Power Automate Premium licence.

The intended flow is:
1. Outlook trigger: **When a new email arrives (V3)**, with attachments enabled.
2. Apply to each: use the trigger's **Attachments** array exactly once.
3. For each attachment, retrieve its content if the trigger only supplies attachment metadata.
4. Send the file as multipart/form-data to `/screen-resume`, along with sender email.
5. Parse the returned JSON.
6. Route the result to a recruiter review/approval step.
7. Send a candidate email only after the recruiter-approved outcome is recorded.

## Supported files and limitations

- Supported: text-based PDF and DOCX.
- Not yet supported: scanned/image-only PDFs (OCR is not installed).
- Maximum upload: 10 MB.
- Keyword matching is a case-insensitive phrase search, not semantic matching.
- No candidate email is sent by Python. Power Automate email actions are a separate stage and should follow recruiter review.
- Do not expose the local API publicly without authentication, HTTPS, and appropriate access controls.
