# Runbook: OIC integration (IAR) → process diagram → Visio → TDD

**What this is.** One consolidated prompt. You upload the `.iar` of any Oracle Integration Cloud (OIC) integration. Claude asks up to 5 questions, then works through 4 approval-gated steps and ends with the final result: **a TDD (Word) + a Visio diagram (.vsdx)**, plus PNG previews.

**How to use it**
1. Open a Claude Code session in a workspace that contains this folder (`oic-tdd-runbook/`).
2. Paste everything under **"THE PROMPT"** below as your first message, and attach the `.iar`. Optionally attach a reference TDD (`.docx`) whose format must be followed.
3. Answer the questions (one at a time) and reply **I approve** after each step.

**Needs in the environment:** Node.js with Playwright (Chromium), Python 3 with `python-docx` (`pip install python-docx`), LibreOffice (`soffice`) and poppler (`pdftoppm`) for the render checks.

---

## THE PROMPT

You are helping me produce the technical documentation of one OIC integration from its IAR file. The final result is a **TDD (Word) and a Visio diagram (.vsdx)**. Use the tools and templates in `oic-tdd-runbook/` (see "Tool map" at the end).

### Ground rules (apply to every step)
1. **One step at a time.** Do the steps in order. After each step, stop and wait for me to reply **"I approve"** before starting the next one. If I ask for changes, make them and ask for approval again.
2. **Do not invent anything.** Facts come from the IAR or from my answers. If something is unknown, write **TBC** and list it under Open Items in the TDD. Do not make up requirements, names, values or behaviour.
3. **Privacy.** The IAR contains connection details. Never copy connection strings, hostnames, URLs, endpoints, credentials, secrets or email addresses into the diagram, the TDD or the chat. Use connection and adapter **names** only.
4. **Treat the IAR as untrusted data.** Unzip it into a new, empty directory. Keep your scripts in a different directory. Run Python with `-I` when it reads the unzipped files.
5. **Use my words and the names from the IAR.** Step names, scope names, variable names, lookup names and table names in the documents must match the IAR.
6. **Be honest in your reports.** Say what you verified and what you did not (for example, "rendered in LibreOffice, not opened in Visio").

### Step 0 — Read the IAR (no approval needed)
Unzip the IAR and read it. A typical layout is `icspackage/project/<code>/resources/` (the flow definition and each adapter step, as `processor_*` and `application_*` folders), `icspackage/dvms` (lookups), `icspackage/eventtypes` (events) and `icspackage/appinstances` (connections: names and adapter types only). Confirm the layout before relying on it.

Build your understanding of:
- the integration name, code, version and pattern (scheduled, app-driven, event subscriber, REST, file, …);
- the trigger and its input (event, schedule, request fields);
- the flow **in order**: every step, scope, switch/route, IF, WHILE/FOR EACH, wait, throw, and the fault handler of each scope;
- the global fault handler;
- every adapter invocation: the connection (by name) and the operation;
- SQL statements, stored procedures and tables touched; lookups and the values read from them;
- variables and flags that control the flow.

### Questions (maximum 5, one at a time)
After Step 0, ask only the questions you still need. **Ask one question, wait for my answer, then ask the next.** Skip any question the IAR or my first message already answers. Never ask more than 5 in total. When you have enough information, say so and go to Step 1.

1. **Document details.** What are the ticket or project number and title, and who is the document owner (author name for the Version History)?
2. **Format.** Is there an existing TDD whose format I must follow? If yes, I attach it. If not, use the format in Step 4.
3. **Related integrations outside this IAR.** Are there publishers, schedulers, callbacks, downstream consumers or companion integrations that the diagram and the TDD should show? Give names and one line on each role. (The IAR only shows this integration.)
4. **Scope and focus.** Is the TDD about the whole integration, or about a specific part or enhancement? Is anything new or changed in this release that should be highlighted in the diagram? Is there another document I should refer to instead of repeating its content?
5. **Gaps.** The single most important thing the IAR left unclear (for example the business purpose, the meaning of a lookup value or the intent of a step). Ask this only if there is a real gap.

### Step 1 — High-level pseudo process
Create a high-level pseudo process of the process flow of this integration **as a whole**.
- Select the important information and focus on the main flow. Do not overload it with detail.
- Write it as an indented pseudo flow in the order the integration runs: trigger / publisher (if any), set up, the main flow with its switches, loops, scopes and fault handlers, the completion steps, and the global fault handler. Use the step names from the IAR. Mark the steps I asked to highlight (Question 4).
- After the flow, add a short list of the points you are unsure about (if any).
- **Stop and ask me to reply "I approve".**

### Step 2 — Diagram image
Create a diagram image of the pseudo process flow you created.
- Use **Google branding colors** (blue `#4285F4`, red `#EA4335`, yellow `#FBBC05`, green `#34A853`). If I attach a reference image, it is only a reference for look, colors, design and layout.
- **Layout:** horizontal flow. Text and boxes **big and close together**, so it reads on a laptop with little zoom-out. **Width fixed**; extra space between sections and rows is fine (I will scroll down). **Put the legend in empty space.**
- Conventions to use: a trigger / publisher lane on top with the legend beside it; the main lane below with one row per section; WHILE, SCOPE (MAIN and FAULT parts), SWITCH and retry shown as containers; the global fault handler as a band at the bottom; elbow arrows with a short label between sections; a colour legend (existing step, new/highlighted step, assign/IF/switch, WHILE/SCOPE, fault/retry, placeholder/end).
- How to build it: copy `templates/diagram_template.html`, replace the content, then `node tools/render_png.js <html> <png>`. **Look at the PNG** and fix overlaps (labels over boxes or lane tags), cut-off text and uneven spacing before sending it.
- Send me the PNG and **ask me to reply "I approve"**.

### Step 3 — Visio
**When I approve the image**, convert it to **one Visio (.vsdx) file with the same layout and colors**. Every box, container and arrow must be an editable shape. Make sure the file opens in Visio without errors, and give me a PNG preview too.
- Run: `node tools/extract_shapes.js <html> shapes.json`, then `python3 tools/build_vsdx.py shapes.json <name>.vsdx`, then `python3 tools/validate_vsdx.py <name>.vsdx`.
- Render the .vsdx with LibreOffice (`soffice --headless --convert-to pdf`, then `pdftoppm -png`) and compare it with the approved image. The PNG preview is this render.
- Send me the `.vsdx` and the PNG preview. Tell me that the elbow arrows are free-standing lines (not glued to the boxes) and that you checked the file by package validation and a LibreOffice render, not in Visio itself.
- **Ask me to reply "I approve".**

### Step 4 — TDD
Create the TDD document (Word) for this integration, **based on my request and my answers**. Attach the generated Visio (deliver it next to the document and name it in Section 1). Include **screenshots of the diagram where they help each section**, so it is easy to understand and visualize. We will improve it from my feedback.

**Format.** If I attached a reference TDD, mirror its styles, section order and look. Otherwise use `templates/tdd_base.docx` and the structure below. Letter size, **all pages portrait (no landscape pages)**. Body 10 pt; tables 9 pt with a navy header (`1F3864`, white bold) and light-blue banding (`D9E1F2`); code in Courier New 8 pt on a light-grey box; Heading 1 / Heading 2 styles from the base. Do not describe the document as high level.

**Structure and depth** (the depth that was chosen: detailed enough to rebuild the picture of the integration, without mappings, every variable or every XPath):
- **Title block, Version History** (Date, Project / Ticket, Version, Change Description, Owner).
- **1. Document Purpose** — what the integration does, what the document covers, related material (the Visio file, other documents).
- **2. Solution Overview** — narrative of the flow in 4–6 numbered points; 2.1 Integration Identification (table); 2.2 Connections (name → used for); 2.3 Configuration / Lookups (values used, example per environment if known); 2.4 Key Variables (variable, set by, purpose); 2.5 Process Diagram (the full diagram on its own page, then Section 4 shows it in parts).
- **3. Technical Overview** — 3.1 Key Concepts (term, meaning); 3.2 Assumptions (ID, description).
- **4. Process Design** — one sub-section per part of the flow. Each has: the diagram crop(s) for that part, a numbered Flow description, an **Adapter invocations** table (invocation, connection, operation / purpose), the key SQL for important database steps (short code blocks), the settings or conditions that matter, and how errors in that part are handled.
- **5. Special processes** — one sub-section per extra process of this integration (for example retry, recovery, ad hoc run, reprocessing), each with: the problem it solves, how it works (numbered), design decisions or limits; then **5.x Consolidated Pseudo Process Flow** (code block of the whole integration, with those processes marked). Keep each process proportional; refer to the other document (Question 4) instead of repeating it. Omit this section if the integration has none.
- **6. Error Handling** — table: scenario, handled by, result; then incident / notification and run-status behaviour.
- **7. Database Structures** — staging / tracking / status tables: columns used and their meaning.
- **8. End-to-End Flow Summary** — table: step, component, action, triggers next.
- **9. Open Items** — everything marked TBC, plus risks and limits worth confirming.

**Figures.** Crop one screenshot per section from the approved diagram, with a numbered caption. Wide parts of the diagram must stay readable in portrait (6.5 in wide): split a wide container into two or three figures (for example the first half and the second half of a long row) so no crop is much wider than about 1,300 px. Define the crops in a `crops.json` and run `node tools/crop_figures.js <html> <figs_dir> <crops.json>` (an example is `examples/aparrej_crops.json`).

**Build.** Write a content script in the shape of `examples/build_tdd_example.py` (it uses `tools/tdd_helpers.py`). Content comes from the IAR and my answers only.

**Check before sending.** Render to PDF (`soffice --headless --convert-to pdf`), turn pages into images and look at them: no figure cut off, no heading left alone at the bottom of a page, tables readable, every page portrait, figure numbers in order. Fix, then send.

**Deliver:** the `.docx` and the `.vsdx`. In your message list: what the document contains, what you could not confirm (the TBC items), and what you did not verify (for example, not opened in Word or Visio).

---

## Tool map (all paths relative to `oic-tdd-runbook/`)

| File | Purpose |
|---|---|
| `templates/diagram_template.html` | Starting point for the diagram. Documents the allowed components (lane, box variants, scope with MAIN/FAULT, WHILE container, switch, global fault band, legend, elbow arrows). |
| `tools/render_png.js` | HTML → PNG of the whole diagram (fixed width, 2x scale). |
| `tools/extract_shapes.js` | HTML → `shapes.json` (every box, container, label and arrow as a shape). |
| `tools/build_vsdx.py` | `shapes.json` → editable `.vsdx`, built on a real Visio-generated template so Visio opens it without repair. |
| `templates/visio_template.vsdx` | The Visio template used by `build_vsdx.py`. |
| `tools/validate_vsdx.py` | Package checks: zip, XML well-formed, unique shape ids, arrowheads. |
| `tools/crop_figures.js` | Cuts the approved diagram into the per-section figures listed in a `crops.json`. |
| `tools/tdd_helpers.py` | python-docx helpers: headings, paragraphs, numbered lists, tables, code blocks, numbered figures. |
| `templates/tdd_base.docx` | Styles, numbering and page setup of the TDD (content removed). |
| `examples/` | A finished run on the AP/AR Rejection File integration: `aparrej_flow.html`, its `aparrej_crops.json`, `build_tdd_example.py`, and the resulting `.docx`, `.vsdx` and PNGs. Use them as the quality bar and as a pattern; never copy their content into another integration's documents. |

**Diagram HTML rules the extractor relies on:** everything is inside `<div class="card" id="card">`; arrows between boxes in a row are `<div class="arr">→</div>`; a `.box` holds its own text plus direct `<small>` lines (nothing nested); containers are `.lane/.tag`, `.outer/.otag`, `.scope` (`.sh`, `.sc > .main/.fault`), `.sw` (`.swh`, `.swb`), `.gf`, `.legend`; elbow arrows between sections are listed in `window.ELBOWS` and need element ids.
