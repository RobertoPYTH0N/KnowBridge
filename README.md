# KnowBridge

**Connecting Knowledge, Competencies and Public Service Continuity**

An AI-supported institutional knowledge-management prototype developed for the Public Management Agency of Lithuania (VVA), KTU BIP Challenge 1, Team 1 (December 2026).

**Team:** Liliana Baptista, Rita Correia, Patrícia Ferreira Ramos and Robert Rata.

## Purpose

KnowBridge combines validated institutional knowledge, local AI assistance and human expertise to support knowledge retention, mentoring, reverse mentoring and continuous workplace learning throughout employees' careers.

## Features

- AI Assistant with procedural guidance, document images and optional local screenshot OCR.
- Teach the AI, independent contribution approval and searchable institutional knowledge.
- Legal Library and dedicated verbatim Legal Search.
- Expert Desk with selective sharing of conversation context.
- Knowledge Governance, administrative dashboard and conversation history.
- Accessibility controls, role-based permissions and audit logs.

## Run locally (Windows)

Install Python 3 and [Ollama](https://ollama.com/). Extract or clone this repository, then open a terminal in its root directory.

```powershell
python -m pip install -r requirements.txt
ollama pull qwen2.5:3b
python app.py
```

Ensure Ollama is running. On first launch, create and confirm an administrator password of at least 14 characters. Open **http://127.0.0.1:8766** and sign in as `admin`. Alternatively, run `START.bat` after installing Ollama and its model.

For screenshot OCR, install Tesseract separately. See `README.txt` for configuration, document import, legal retrieval and operational details. The application stores its local database outside the repository in `%LOCALAPPDATA%\KnowbridgeSecure` on Windows (or `~/KnowbridgeSecure` if LOCALAPPDATA is not set). Back up existing data before updating.

## Tests

```powershell
python -m unittest -v test_dashboard test_legal_relevance
```

## Prototype scope

This is a proof of concept, not a production-ready public-sector system. Use synthetic data for demonstrations. AI outputs and retrieved legal provisions require verification. Local OCR is text-based, and legal retrieval uses stored source text. Moodle/HRMIS integration and video summary generation are not implemented. The server binds to loopback by default; publishing this repository does not host a running application. Institutional deployment requires further security, accessibility and operational assessment.

See `README.txt` for detailed technical notes and limitations.
