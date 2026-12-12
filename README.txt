KNOWBRIDGE — Integrated visual guidance

1. Stop the previous KnowBridge server (Ctrl+C in its terminal).
2. Extract this folder. Open it in VS Code, then Open in Integrated Terminal.
3. python -m pip install -r requirements.txt
4. Start Ollama and make sure qwen2.5:3b is installed (ollama list; if missing: ollama pull qwen2.5:3b).
5. python app.py
6. Open http://127.0.0.1:8766

The existing %LOCALAPPDATA%\KnowbridgeSecure\knowledge.db is reused if present. Back it up while all KnowBridge servers are stopped before running the update. If no database exists, the app asks for an initial administrator password. The original roles are admin, reviewer and employee. Upload PDF/DOCX through Teach the AI; a different reviewer or administrator must approve it through Approval Centre before it is accessible to the assistant. For old documents, resubmit the original file to add visual references. PDF support displays a rendered page containing images; DOCX support displays embedded pictures in body paragraphs with nearby text. No OCR for scanned PDFs, no actual vision model, no semantic embeddings in this version. Images are selected by text matching and the chat model, so results depend on document wording and model accuracy. Up to 3 images per answer. Image previews and answers are served locally. The app binds to loopback only. This is a prototype, not a production security certification.

Optional: set another already installed conversational model in PowerShell, e.g. $env:KB_CHAT_MODEL='qwen2.5:3b'. Do not use an embedding-only model as chat model.

SCREEN GUIDANCE: Install Tesseract OCR separately on Windows, with English and optionally Lithuanian (lit) or Romanian (ron) language data. Set $env:KB_TESSERACT="C:\Program Files\Tesseract-OCR\tesseract.exe" if necessary; $env:KB_OCR_LANG="eng+lit" for Lithuanian interfaces. Attach a PNG/JPEG/WebP in chat and ask what to do next. OCR runs locally; text matching uses approved references. No pixel-level or visual similarity verification. Screenshots are saved in the private chat database; deleting the chat deletes its attachments. Avoid sensitive data in screenshots.

LEGAL LIBRARY: Open Legal Library in the sidebar. Only admin may publish laws and change version status. Paste verified verbatim text or upload UTF-8 TXT; attach PDF/DOCX originals optionally (their text must be pasted separately). No laws preloaded. Add amendments as new versions and mark previous versions Historical. Filters: type, jurisdiction, category, language, status. Official source URL is optional; opening it requires internet, all local lookups do not. In chat enter the exact title or number and article, e.g. Article 2 of [exact law title]. Common legal terms trigger lookup automatically, but detection is heuristic. Legal lookup bypasses Ollama and quotes saved text, with clickable local citations. Article detection supports common English, Romanian and Lithuanian heading formats; keyword search is lexical, not legal analysis. Administrator must verify the source and currency. No automatic legislative updates. Existing database reused; backup before updating.

DESIGN UPDATE
This edition changes presentation templates only. Server routes, database schema, authentication, role checks, legal retrieval and chat client code are unchanged. Uses local CSS and system fonts. Back up the existing database before upgrading. Python syntax and non-template code equivalence checked; full browser/Windows/Ollama regression testing remains to be done.

UPDATE: Automatic legal routing only; no separate checkbox. Documents open in printable popup windows (browser may open a tab). Administration lists unique usernames and roles above audit log. Passwords are hashed, never shown; admin can reset them (14 characters minimum). Password resets invalidate prior sessions. Back up the database before installing.

CONTRIBUTION MONITOR
All users can see their own contributions. Administrators and reviewers can see all submissions, including rejected documents. New submissions record source filename and time; new decisions record reviewer, time and optional feedback. Existing rows retain their original status; missing historical metadata is displayed as not recorded. No measure of employee competence is inferred from contribution volume.

EXPERT EDITION
- Admin configures departments and expert profiles in Expert Desk. Senior is an explicit expertise flag, not age or a new access role.
- Ask an expert from an existing chat; select messages, consent and optionally share screenshots. Only requester and selected expert see the case. Withdraw removes context, question and replies, not audit metadata or copies already seen.
- Resolved cases can produce a fresh anonymized contribution requiring independent approval.
- Knowledge Governance: manual gap reports, document review dates, version links, department restrictions on document retrieval and preview, manually entered process risk indicators. Legal library remains shared.
- Limitations: no automatic semantic gap clustering, version diff/rollback, external notifications or automatic expert routing. Department controls are document-level and not a complete isolation boundary for historical chat or deliberately shared cases. Review before production; use synthetic data for demonstrations.

Learning & Development removed; existing historical database tables are not deleted.

Routing update: procedural questions about Legal Library now retrieve approved manual pages instead of legal provisions. High-confidence numbered instructions are returned directly with the relevant annotated page and clickable source; no Ollama call is needed for this path. OCR is text-only and cannot verify exact button state. Existing database remains in its original location. Run python app.py as before. No new dependencies.

Legal Search: enable the checkbox next to the chat input for exact legal quotations. Disable it for ordinary assistance. Search uses local keyword ranking; confirm relevance and source version.

LEGAL SEARCH UPDATE
Legal Search uses paragraph-level ranking, with priority for article headings and directly relevant actors. The optional local Ollama selector returns candidate IDs only; exact quotes are taken from the saved source. If Ollama is unavailable or returns invalid data, conservative lexical ranking is used. Set KB_LEGAL_RERANK=0 to disable the local selector. Existing laws are searched directly; no reimport is required. Machine-translation warnings are displayed when the saved text contains the corresponding marker. Exact quotation refers to the stored verified text, not an independent verification of the official PDF. PDF formatting and paragraph detection remain dependent on extraction quality.

LEGAL SEARCH RELEVANCE UPDATE
Broad questions about an actor's duties/powers prioritize dedicated competence articles and retain their complete enumerations. Suspension, termination and similar exceptional headings are excluded for these broad role questions, but remain searchable explicitly. No hardcoded article numbers. If no dedicated article exists and local AI selection is unavailable, the broad search returns no result rather than an incidental mention. Other thematic searches use lexical ranking and optional local Ollama selection. This is not a full semantic index and selection is not guaranteed. Quotes are retrieved from the stored source; display normalizes layout whitespace and standalone translation markers. No database migration or reimport required. Offline regression tests: python -m unittest -v test_legal_relevance.py (synthetic fixtures; no Ollama or Flask required).

ACCESSIBILITY PROTOTYPE
The accessibility toolbar is available on the chat, login, legal library and shared workspace pages. Increase/decrease interface size (100–175%), enable high contrast, adjust reading spacing or reset. Preferences are saved in the current browser. Read aloud uses only voices reported as local by the browser; it never deliberately selects remote speech services. Install a local Windows speech voice if none is available. Per-answer read-aloud controls appear on new and historical AI responses. Video summary is clearly marked as a prototype preview; no video is generated. Keyboard skip link and visible focus are included. These features have not undergone a full WCAG audit.

ADMIN DASHBOARD & STABLE NAVIGATION (latest update)
- Dashboard replaces Contribution Monitor. Only admin accounts can open /dashboard or the legacy /contributions URL; other authenticated roles receive HTTP 403. All existing contribution status and feedback remain visible to their authors in Teach the AI.
- Live, read-only statistics from the existing local database: submissions and reviews, approval rate among reviewed items, Expert Desk requests and outcomes (excluding withdrawn cases from resolution rate), 14-day activity, request categories, users, 30-day distinct logins, retained chats/questions/screenshots, approved visual references, legal records, experts and governance indicators. Missing historic submission dates are excluded from the time series, not fabricated. Counts are not measures of employee performance. The Dashboard does not display private conversation or expert case contents.
- A single navigation template is shared by the chat, Legal Library, Expert Desk and all standard workspace pages. Chat history scrolls below fixed-order workspace links. On smaller screens the sidebar can scroll or reflow. All charts use local CSS; no cloud charts or additional dependencies.
- Tests: python -m unittest -v test_dashboard test_legal_relevance. Full Flask/Ollama/Windows regression testing remains necessary. Backup the existing database before replacing the program files.
