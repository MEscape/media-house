"""User-facing strings of the Control Center pages."""

MENU = "Tools"

PROJECT_ARTIFACT_LABELS = {
    "brief": "Brief",
    "risks": "Risk review",
    "concepts": "Concepts",
    "facts": "Facts",
    "slots": "Script fields",
    "script": "Script",
    "graphics intent": "Visual direction",
    "requirements": "Material plan",
    "context": "Production context",
    "metadata": "Video metadata",
    "kurzkonzept": "Concept summary",
}

# --- pipeline overview -------------------------------------------------------------------------
NAV_PIPELINE = "Processing reference"
PIPELINE_TITLE = "Processing reference"
PIPELINE_SUBTITLE = "Explore {modules} processing modules, their requirements and known limits."
PIPELINE_TREE = "Layers and modules"
COL_MODULE = "Module"
COL_STATUS = "Status"
COL_VALIDATION = "Validation"
TAB_OVERVIEW = "Overview"
TAB_LIMITS = "Known limits"
TAB_DEPENDENCIES = "Dependencies"
DETAIL_EMPTY = "Select a module to see its description, known limits and dependencies."
LAYER_COUNT = "{count} modules"
NO_UI = "No desktop UI yet (backend only)."
UI_AT = "Shown in the desktop: {where}."
PIPELINE_TASK = "Pipeline task: <b>{task}</b> on the <b>{lane}</b> lane."
NOT_A_TASK = (
    "Not a task of media_pipeline's dependency graph: other modules call it through its contract."
)
REQUIRES = "Requires (must have delivered first)"
USES = "Uses if available (waited for in the same run, never required)"
REQUIRED_BY = "Required by"
USED_BY = "Used if available by"
READS = "Reads the contracts of"
NONE = "none"
LIMITS_SOURCE = "Source: the module's README (summarised)."
DEPS_SOURCE = (
    "Source: media_pipeline/domain/plan.py (static copy; the graph is not part of the public "
    "contracts) and the module's contract imports."
)

# --- DaVinci Resolve ---------------------------------------------------------------------------
NAV_RESOLVE = "DaVinci Resolve"
RESOLVE_TITLE = "DaVinci Resolve"
RESOLVE_SUBTITLE = (
    "Connect your editor and check which operations are available. Checking makes no changes."
)
BUTTON_TEST_CONNECTION = "Test connection"
ACTION_TEST_CONNECTION = "Test Resolve Connection"
RESOLVE_NOT_CHECKED = "Not checked yet. Use “Test connection”."
RESOLVE_CHECKING = "Checking the Resolve installation…"
RESOLVE_CHECKED_AT = "Last checked {time}."
RESOLVE_CHECK_FAILED = "The check failed: {message}"
FIELD_CONNECTION = "Connection"
FIELD_DETAIL = "Detail"
FIELD_INSTALLED = "Installed"
FIELD_RUNNING = "Running"
FIELD_PRODUCT = "Product"
FIELD_VERSION = "Version"
FIELD_EDITION = "Edition"
FIELD_PROJECT = "Current project"
FIELD_TIMELINE = "Current timeline"
FIELD_PROJECTS = "Projects"
TIMELINE_NOT_EXPOSED = "Not reported by the inspection contract."
UNKNOWN = "unknown"
YES = "yes"
NO = "no"
CAPABILITIES = "Operations ({usable} of {total} may be attempted)"
CAPABILITIES_OFFLINE = "Operations: not connected, so nothing was checked against an installation."
CAPABILITY_TABLE = "Resolve operations"
COL_OPERATION = "Operation"
COL_STATE = "State"
COL_SUMMARY = "What it does"
COL_REASON = "Why"

# --- sound library -----------------------------------------------------------------------------
NAV_SOUNDS = "Sound Library"
SOUNDS_TITLE = "Sound Library"
SOUNDS_SUBTITLE = (
    "Find music and effects for your video. Only sounds cleared for commercial use enter "
    "automated production."
)
BUTTON_REFRESH = "Refresh"
BUTTON_IMPORT_MANIFEST = "Import manifest…"
IMPORT_DIALOG = "Import sound library manifest"
IMPORT_FILTER = "Manifest (*.json);;All files (*)"
SEARCH_PLACEHOLDER = "Search title, author, source, tags"
SEARCH_LABEL = "Search sounds"
FILTER_KIND = "Kind"
FILTER_COMMERCIAL = "Commercial use"
FILTER_SELECTABLE = "Only sounds the planner may select"
KIND_ALL = "All kinds"
KIND_MUSIC = "Music"
KIND_SFX = "Effects"
COMMERCIAL_ANY = "Any licence"
COMMERCIAL_YES = "Commercial use: yes"
COMMERCIAL_NO = "Commercial use: no"
COMMERCIAL_UNKNOWN = "Commercial use: unknown"
SOUNDS_TABLE = "Sounds"
COL_TITLE = "Title"
COL_KIND = "Kind"
COL_DURATION = "Duration"
COL_COMMERCIAL = "Commercial use"
COL_PLANNER = "Planner"
COL_ATTRIBUTION = "Attribution"
COL_SOURCE = "Source"
COL_AUTHOR = "Author"
PLANNER_OK = "Selectable"
PLANNER_NEVER = "Never selected (licence not cleared)"
ATTRIBUTION_REQUIRED = "Required"
ATTRIBUTION_NONE = "Not required"
SOUNDS_SUMMARY = "{shown} of {total} shown · {selectable} selectable · {blocked} never selected"
SOUNDS_EMPTY = "No sounds imported yet. Use “Import manifest…” to add the library."
SOUNDS_LOADING = "Loading the sound library…"
SOUNDS_LOAD_FAILED = "The sound library could not be loaded (see the message above)."
SOUNDS_NO_MATCH = "No sound matches the filters."
SOUND_DETAIL_EMPTY = "Select a sound to see its licence details."
SOUND_DETAIL = (
    "<b>{title}</b><br>Licence: {licence}<br>Attribution: {attribution}<br>"
    "Restrictions: {restrictions}<br>Measured: {measured}<br>Asset: {asset_id}"
)
IMPORT_DONE = (
    "Imported {imported} sound(s), {created} new; {failed} failed; {not_cleared} not cleared for "
    "commercial use."
)
IMPORT_FAILED = "Import failed: {message}"

# --- review workspace --------------------------------------------------------------------------
NAV_REVIEW = "Review"
REVIEW_TITLE = "Review & delivery"
REVIEW_SUBTITLE = (
    "Review the edit, resolve feedback and authorize delivery. "
    "Every decision is recorded with your name."
)
ANCHOR_LABEL = "Recording"
ANCHOR_PLACEHOLDER = "Choose the recording under review"
ANCHOR_EMPTY = "No original audio or video in the media library."
REVIEWER_LABEL = "Your name"
REVIEWER_PLACEHOLDER = "Recorded with every decision"
NEED_REVIEWER = "Enter your name first: every decision is recorded with the person who made it."
NEED_SESSION = "Select a review session first."
SESSIONS_LABEL = "Review sessions"
SESSIONS_EMPTY = "No review session for this recording."
SESSION_ITEM = "{state}\ntimeline v{version} · updated {updated:%Y-%m-%d %H:%M}"
TAB_SUMMARY = "Summary"
TAB_SECTIONS = "Sections"
TAB_PROPOSALS = "Proposals"
TAB_APPROVALS = "Approvals"
TAB_FEEDBACK = "Feedback"
TAB_HISTORY = "History"
TAB_EXPORT = "Export"
SUMMARY_STATE = "State"
SUMMARY_REVIEW_VERSION = "Review version"
SUMMARY_TIMELINE = "Timeline"
SUMMARY_EXPORT = "Export status"
SUMMARY_REVIEWER = "Reviewer"
SUMMARY_ATTACHED = "Attached reports and plans"
SUMMARY_CHECKPOINTS = "Checkpoints"
TIMELINE_TEXT = "{timeline_id} v{version} (content {hash})"
ATTACHED_NONE = "Nothing attached yet."
COL_SECTION = "Section"
COL_DECIDED_BY = "Decided by"
COL_DRIFT = "Changed since lock"
SECTION_TABLE = "Sections"
LOCK_NOTE_PLACEHOLDER = "Note for the lock (optional)"
BUTTON_LOCK = "Lock section"
BUTTON_UNLOCK = "Unlock section…"
UNLOCK_TITLE = "Unlock section"
UNLOCK_PROMPT = "Why is the section unlocked? (recorded in the history)"
PROPOSAL_TREE = "Revision proposals"
PROPOSALS_EMPTY = "No revision plan in this review."
PROPOSALS_ERROR = "Proposals could not be read: {message}"
COL_PROPOSAL = "Proposal"
COL_LEVEL = "Approval level"
COL_OWNER = "Owner"
COL_CONFLICTS = "Conflicts"
BUTTON_APPROVE = "Approve"
BUTTON_REJECT = "Reject…"
BUTTON_MODIFY = "Approve modified…"
REJECT_TITLE = "Reject proposal"
REJECT_PROMPT = "Why is it rejected? (optional)"
MODIFY_TITLE = "Approve a modified proposal"
MODIFY_PROMPT = "Describe the change you approve instead:"
PROPOSAL_NOT_OPEN = "Only an open proposal can be decided."
APPROVAL_TABLE = "Approvals"
COL_KIND_SHORT = "Kind"
COL_SUBJECT = "Subject"
COL_VERDICT = "Verdict"
COL_ACTOR = "By"
COL_CURRENT = "Still applies"
COL_WHEN = "When"
FEEDBACK_LIST = "Feedback"
FEEDBACK_EMPTY = "No feedback yet."
FEEDBACK_PLACEHOLDER = "Describe what should change, in your own words"
FEEDBACK_LABEL = "New feedback"
FEEDBACK_SECTION_ANY = "Whole video"
BUTTON_ADD_FEEDBACK = "Add feedback"
FEEDBACK_ITEM = "{author} · v{version}{section}: {text}{handled}"
FEEDBACK_HANDLED = " (taken up by {plan})"
HISTORY_TABLE = "History"
EXPORT_PROFILE = "Output profile"
EXPORT_NO_PROFILES = "No delivery or master render profile is available."
BUTTON_AUTHORIZE = "Authorize final export…"
EXPORT_AUTHORIZATIONS = "Authorizations"
EXPORT_AUTH_ITEM = "{profile} · timeline v{version} · by {by} · {state}"
EXPORT_AUTH_VALID = "valid"
EXPORT_AUTH_INVALID = "withdrawn: {reason}"
EXPORT_NOTE = (
    "Authorizing records a person's permission for this exact timeline version and output "
    "profile. It does not start the export; it is withdrawn when the timeline changes."
)
CONFIRM_TITLE = "Authorize the final export?"
CONFIRM_TEXT = (
    "You authorize the FINAL export of:\n\n"
    "Timeline: {timeline_id}, version {version}\n"
    "Content hash: {hash}\n"
    "Output profile: {profile}\n"
    "Output configuration hash: {config}\n\n"
    "{soft}{warnings}"
    "The authorization is recorded under your name ({reviewer}). The export itself is started "
    "separately; nothing is uploaded or published."
)
CONFIRM_SOFT = "Open issues you knowingly accept (each needs an override):\n{items}\n\n"
CONFIRM_WARNINGS = "Warnings:\n{items}\n\n"
EXPORT_BLOCKED = "The export cannot be authorized:\n{items}"
EXPORT_PROFILE_UNUSABLE = "This profile cannot be used for this timeline."
AUTHORIZED = "Final export authorized ({authorization})."
DONE_FEEDBACK = "Feedback recorded."
DONE_LOCK = "Section locked."
DONE_UNLOCK = "Section unlocked."
DONE_DECISION = "Decision recorded."

# --- Thumbnail page --------------------------------------------------------------------------
NAV_THUMBNAIL = "Thumbnail"
THUMB_TITLE = "Thumbnail"
THUMB_SUBTITLE = (
    "The channel thumbnail for a video: 1-2 huge words, your reaction, the products and the "
    "retailer logo. Variants A/B/C are made for YouTube's Test & Compare."
)
THUMB_VIDEO = "Video"
THUMB_NO_VIDEO = "(no video)"
THUMB_NONE = "(none)"
THUMB_HEADLINE = "Headline"
THUMB_LINE1 = "Line 1 (e.g. ERSTMALS)"
THUMB_LINE2 = "Line 2 (e.g. ONLINE!)"
THUMB_ACCENT = "Last line in yellow"
THUMB_ALT = "Headline C (optional)"
THUMB_REACTION = "Reaction"
THUMB_UPLOAD_REACTION = "Upload…"
THUMB_FROM_FOOTAGE = "From footage"
THUMB_FLIP = "Mirror (look into the picture)"
THUMB_CANDIDATES = "Moments from the footage (click to use)"
THUMB_PRODUCTS = "Products (up to 3, most important first)"
THUMB_IMPORT_PICTURE = "Import picture…"
THUMB_LOGO = "Retailer logo"
THUMB_DEVICE = "Phone with the shop"
THUMB_DEVICE_PRODUCT = "Product"
THUMB_DEVICE_NAME = "Name"
THUMB_DEVICE_PRICE = "Price (79,99 €)"
THUMB_DEVICE_BUTTON = "Button"
THUMB_DEVICE_SCREEN = "Shop page picture"
THUMB_BADGE = "Story badge (B), struck through"
THUMB_PLATE = "Fireworks plate"
THUMB_DESIGN = "Design thumbnails"
THUMB_EXPORT = "Export for YouTube…"
THUMB_VARIANTS = "Variants"
THUMB_FEED = "In the feed (320 px)"
THUMB_EMPTY = "Fill in the headline and choose a reaction, then design."
THUMB_DONE = "{count} thumbnail(s) ready."
THUMB_EXPORTED = "Saved {path}"
THUMB_NO_SUGGESTIONS = (
    "No good moments found: analyse the video first (pipeline, video analysis) or upload a picture."
)
THUMB_PICK_IMAGE = "Choose a picture"
THUMB_IMAGE_FILTER = "Pictures (*.png *.jpg *.jpeg *.webp);;All Files (*)"
THUMB_SAVE_TITLE = "Save thumbnail"
THUMB_SAVE_FILTER = "JPEG (*.jpg)"

# --- Brief to Cut (the wizard; German copy, informal "du") -------------------------------------
NAV_BRIEF_TO_CUT = "Brief to Cut"
NAV_STYLE_REVIEW = "Dein Stil"
B2C_TITLE = "Dein Videoprojekt"
B2C_SUBTITLE = "Von deiner Idee zur Produktion. Ein klarer nächster Schritt für jede Phase."
B2C_STEPS = ("1 Briefing", "2 Risiken", "3 Story & Script", "4 Material", "5 Paket")
B2C_PROJECT = "Projekt"
B2C_NEW_PROJECT = "Neues Projekt"
B2C_PROJECT_TITLE = "Titel"
B2C_PROJECT_CLIENT = "Auftraggeber"
B2C_PROJECT_FORMAT = "Format"
B2C_CREATE = "Anlegen"
B2C_BRIEF_LABEL = "Briefing (Text einfügen oder Datei laden)"
B2C_BRIEF_LOAD = "Datei laden…"
B2C_BRIEF_FILTER = "Briefing (*.pdf *.docx *.txt *.md);;Alle Dateien (*)"
B2C_IDEAS_LABEL = "Deine Ideen und Wünsche"
B2C_EXTRACT = "Briefing einlesen"
B2C_EXPORT_DOCS = "Kurzkonzept und Rückfragen exportieren…"
B2C_MODEL_TREE = ("Punkt", "Art", "Quelle")
B2C_RISK_HEADERS = ("Schwere", "Art", "Stelle", "Warum", "Sicher stattdessen")
B2C_RISK_RUN = "Risiken prüfen"
B2C_RISK_REPLACE = "Mit Alternative ersetzen"
B2C_RISK_KEEP = "Bewusst behalten…"
B2C_RISK_REASON = "Warum behältst du es?"
B2C_RISK_NONE = "Keine Risiken gefunden."
B2C_BRAINSTORM = "Brainstorm"
B2C_CHOOSE = "Dieses Konzept wählen"
B2C_GENERATE = "Script erzeugen"
B2C_SAVE_SCRIPT = "Script speichern"
B2C_LINT_TITLE = "Prüfung"
B2C_LENGTH = "Geschätzte Länge: {minutes} min"
B2C_SLOT_HEADERS = ("Feld", "Angabe", "Wert")
B2C_FACT_HEADERS = ("Schlüssel", "Wert", "Quelle", "Geprüft")
B2C_SCENE_HEADERS = ("Szene", "Funktion", "Zeit", "Grafik")
B2C_REQ_HEADERS = ("Nr.", "Datei", "Ordner", "Pflicht", "Wann", "Status")
B2C_PLAN = "Materialplan erstellen"
B2C_PICK_FOLDER = "Ordner wählen…"
B2C_DROP = "Alles hier reinziehen, ich sortiere"
B2C_DROP_HINT = "Ziehe einen Projektordner hierher oder wähle ihn aus."
B2C_INGEST_HEADERS = ("Datei", "Rolle", "Platz", "Status")
B2C_SETTLE_APPROVE = "Freigabe liegt vor…"
B2C_SETTLE_BLUR = "Verpixeln"
B2C_SETTLE_REPLACE = "Ersetzen"
B2C_SETTLE_NOTE = "Woher kommt die Freigabe?"
B2C_CONTEXT_BUILD = "Kontext erzeugen"
B2C_CONTEXT_WORDS = "{words} Wörter"
B2C_CONTEXT_SCORE = "{words} Wörter · Testlauf: {summary}"
B2C_VARIANT_LEVEL = "Stufe für den Testlauf"
B2C_VARIANT_RUN = "Testlauf mit Aufnahmen…"
B2C_VARIANT_PICK = "Aufnahmen für den Testlauf"
B2C_CONTEXT_CHOOSE = "Beste Stufe übernehmen"
B2C_CONTEXT_WINNER = "Gewählt: {level}"
B2C_TIMELINE = "Timeline einlesen"
B2C_METADATA = "Metadaten erzeugen"
B2C_TRACKING = "Tracking-Link (nach der Freigabe)"
B2C_GATE = "Prüfen"
B2C_GATE_OK = "Alles in Ordnung: der Export ist freigegeben."
B2C_GATE_BLOCKED = "{count} Punkte blockieren den Export."
B2C_EXPORT = "Paket exportieren…"
B2C_EXPORTED = "Exportiert nach {path}"
B2C_DOCS_EXPORTED = "{count} Dokumente exportiert."
B2C_BUSY = "Einen Moment …"
B2C_OPERATION = "{name} läuft … Du kannst den Auftrag in der Aufgabenliste abbrechen."
B2C_ALREADY_BUSY = (
    "Der aktuelle Schritt läuft noch. Warte kurz oder brich ihn in der Aufgabenliste ab."
)
B2C_BACK = "Zurück"
B2C_NEXT = "Weiter"
B2C_YEAR = "Saison"
B2C_SPONSORED = "Bezahlte Partnerschaft"
B2C_MODEL_OPT_IN = "Mit KI ergänzen (optional, kann länger dauern)"
B2C_BRIEF_HINT = (
    "Lade dein Briefing oder füge den Text ein. Fakten und Quellen bleiben zum Prüfen sichtbar."
)
B2C_BRIEF_PLACEHOLDER = "Zieh eine PDF-, Word- oder Textdatei hierher oder füge dein Briefing ein …"
B2C_IDEAS_PLACEHOLDER = (
    "Was soll dein Video besonders machen? Was möchtest du anders als im Briefing?"
)
B2C_SUMMARY_EMPTY = "Dein Projekt beginnt mit einem Briefing."
B2C_SUMMARY = "{products} Produkte · {facts} Fakten · {questions} offene Fragen · {scenes} Szenen"
B2C_DIRTY = "Nach Änderungen neu prüfen: {items}"
B2C_UNSAVED = (
    "Dein Script enthält ungespeicherte Änderungen. "
    "Speichere sie, bevor du das Projekt wechselst oder neu generierst."
)
B2C_UNSAVED_DRAFTS = "Du hast ungespeicherte Änderungen. Speichere oder übernimm sie zuerst."
B2C_DRAFT_NOTE = (
    "Arbeitsentwurf aus Regeln und Fakten. "
    "Prüfe Stimme, Dramaturgie und offene Felder vor der Aufnahme."
)
B2C_MATERIAL_EMPTY = (
    "Erstelle zuerst deinen Materialplan. Wähle dann einen Platz für die genaue Aufnahmeanleitung."
)
B2C_MATERIAL_HEADERS = ("Material / Ordner", "Status", "Szenen")
B2C_MATERIAL_DETAIL = (
    "{instruction}\n\nSo nimmst du es auf:\n{checklist}\n\nDateiname: {name}\n"
    "Dateitypen: {types}\nDauer: {duration}\nVorher erledigen: {depends}"
)
B2C_CONTEXT_SAVE = "Kontext speichern"
B2C_VERSION = "Script-Version"
B2C_RESTORE = "Version wiederherstellen"
B2C_MODEL_NOTE = "Briefing gespeichert. {note}"
B2C_NO_SCENE = "Erstelle ein Script und wähle eine Szene, um einen Vorschlag zu holen."
B2C_STATUS_LABELS = {
    "open": "Offen",
    "partial": "Teilweise",
    "filled": "Passt",
    "flagged": "Prüfen",
}
B2C_PRIORITY_LABELS = {"required": "Pflicht", "recommended": "Empfohlen", "optional": "Optional"}
B2C_LEVEL_LABELS = {"minimal": "Kurz", "normal": "Normal", "detailed": "Ausführlich"}
B2C_KIND_LABELS = {
    "hard": "Verbindlich",
    "soft": "Empfohlen",
    "conditional": "Mit Freigabe",
    "confidential": "Vertraulich",
}
B2C_ARTIFACT_LABELS = {
    "brief": "Briefing",
    "risks": "Risiken",
    "concepts": "Konzepte",
    "facts": "Fakten",
    "slots": "Technik-Felder",
    "script": "Script",
    "graphics_intent": "Grafikideen",
    "requirements": "Materialplan",
    "context": "Kontext",
    "metadata": "Metadaten",
    "kurzkonzept": "Kurzkonzept",
}
B2C_TIMING_LABELS = {
    "anytime": "Jederzeit",
    "before_source_live": "Vor Veröffentlichung der Quelle",
    "after_source_live": "Wenn die Quelle live ist",
}
B2C_REWRITE_TITLE = "Szene bearbeiten"
B2C_REWRITE_INSTRUCTION = "Anweisung (z. B. kürzer, lustiger, fachlicher)"
B2C_REWRITE_RUN = "Vorschlag holen"
B2C_REWRITE_APPLY = "Übernehmen"
B2C_REWRITE_DISCARD = "Verwerfen"
B2C_QUICK = ("Kürzer", "Lustiger", "Fachlicher", "Mehr Vergleiche")
B2C_NO_PROJECT = "Lege ein Projekt an oder öffne eins."
B2C_STYLE_TITLE = "Was MediaHouse über deinen Stil gelernt hat"
B2C_STYLE_SUBTITLE = "Nichts wird verbindlich, ohne dass du zustimmst."
B2C_STYLE_HEADERS = ("Regel", "Art", "Stärke", "Geltung", "Sicherheit", "Status", "Gesperrt")
B2C_STYLE_APPROVE = "Übernehmen"
B2C_STYLE_REJECT = "Ablehnen"
B2C_STYLE_LOCK = "Sperren / Entsperren"
B2C_STYLE_DELETE = "Löschen"
B2C_STYLE_REFRESH = "Aktualisieren"
