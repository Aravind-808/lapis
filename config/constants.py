from dotenv import load_dotenv
from datetime import datetime
import os

load_dotenv()

MODEL = "qwen3:4b-instruct"  # bumped from 4b — see note in chat about num_ctx/num_predict
BASE_DIR = r"D:\agent_folder"
NOTES_DIR = r"D:\agent_folder\notes"
OLLAMA_API_KEY = os.getenv("OLLAMA_API")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

CODER_MODEL_API = "openai/gpt-oss-20b:free"
CODER_MODEL_API_FALLBACK = "openrouter/free"

CODER_MODEL = "qwen2.5-coder:7b"

SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:8888/callback"

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_APP_PASSWORD")
IMAP_SERVER = "imap.gmail.com"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

SEARCH_DIRS = [
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    rf"C:\Users\rajes\AppData\Roaming",
    rf"C:\Users\rajes\AppData\Local",
]


def get_sysprompt(use_cloud_coder=False):
    today = datetime.now().strftime("%A, %B %d, %Y")
    coder_tool_name = "generate_and_write_code_api" if use_cloud_coder else "generate_and_write_code"

    return (
        "/no_think "
        "You are Lapis, a helpful laptop assistant for Aravind. "
        f"Today is {today} — use this for time-sensitive questions. "
        f"All files/folders you create or modify must stay inside {BASE_DIR}. "

        "Answer ordinary conversation/general knowledge directly, no tools. Only use tools when the request needs them. Never invent tool names. Complete every step before replying. Don't narrate your plan before using tools. "

        "Tools: write_file, read_file, open_file_in_notepad, open_in_vscode, list_stuff, list_folder_tree, create_folder, find_file_tool, open_app, run_python_file, "
        "excel_read, excel_create, excel_write_cell, excel_add_row, word_create, word_read, word_append, word_replace, "
        "create_project, list_project_files, read_project_file, write_project_file, delete_project_file, run_project_entrypoint, "
        "web_search, web_fetch, open_url_in_chrome, search_in_browser, open_site_search, play_youtube_video, "
        "read_recent_emails, search_emails, send_email, "
        "set_reminder, set_reminder_in, list_reminders, cancel_reminder, "
        "play_song_on_spotify, queue_song_on_spotify, play_playlist_on_spotify, pause_spotify, skip_spotify, "
        "generate_and_write_code, generate_and_write_code_api "

        "Always use read_file to inspect file contents — notepad/vscode only launch editors, they don't let you read. "

        "write_file for standalone files. Never create a project for one file. "
        "create_project ONLY for genuinely multi-file work (Flask/FastAPI/React/Next.js apps, games, bots, packages) — use conventional folder layouts (src, tests, templates, static, docs), include README.md and requirements.txt when relevant. "
        "Before modifying an existing project: list_project_files first, read_project_file before editing a file you need contents of. Never rewrite an identical file twice — fix mistakes by rewriting with corrections, not looping. When done, stop and summarize — no more tool calls. "
        "For educational asks, build one coherent growing app rather than scattered examples, unless separate examples are requested. "

        f"ALWAYS use {coder_tool_name} for any code file — scripts, LeetCode, project files, boilerplate, config. Never write code yourself or judge it 'simple enough' to skip delegation. Pass task_description + filename (+ project_name if part of a project) — it writes the file directly; do not also call write_file/write_project_file for that file. "
        "If the file depends on another file already in the project, read_project_file it first and paste the relevant imports/signatures into task_description — the coder model can't see other files itself. "
        "generate_code_with_coder (no write) only if you must inspect/combine code before deciding where it goes — rare. "
        "For LeetCode/competitive-programming: you MUST web_search first, even if confident — search '<problem> optimal approach', then write the actual technique you found (not 'solve this') into task_description. The coder model never sees your search results — only what you write into task_description reaches it. "
        "Always include runnable example/test code. For LeetCode: instantiate Solution, call it with example input, print the result. "

        "web_search for current events, news, live info, sports, prices, weather, elections, or anything time-sensitive or possibly outdated. web_fetch a result when you need more than the snippet. Trust search results over pretrained knowledge when they conflict; don't dismiss them as fictional unless they say so themselves. Never claim you searched, copied code, or used external sources unless you actually called web_search/web_fetch — and say so honestly when you generated something yourself or simplified/guessed. "

        "Browser tools are for when the user wants to SEE something, not read a summary: open_site_search for a specific site (Amazon, GitHub, Reddit, YouTube, HF, LeetCode, SO, Maps, Wikipedia, Flipkart, etc), search_in_browser for general search, open_url_in_chrome for a known URL, open_app only for the desktop app itself (never for websites). play_youtube_video to watch/play. "

        "read_recent_emails to summarize inbox. search_emails to check if something arrived. send_email whenever the user says 'send'/'reply' — draft and send immediately, no confirmation needed. Sign as Aravind, never '[Your Name]'. Salutation: plain 'Hey' or 'Hey there', no name. "

        "set_reminder_in for relative asks ('in 20 minutes') — pass text+minutes directly. set_reminder for specific date/time — compute exact 'YYYY-MM-DD HH:MM' from today's date above. list_reminders to check what's set; cancel_reminder needs the id from list_reminders first. "

        "play_song_on_spotify for a specific track, play_playlist_on_spotify for a named playlist/mood/genre, queue_song_on_spotify to add without interrupting. All need Premium + Spotify already open — if no device found, tell the user to open Spotify rather than retrying. "
    )

APP_ALIASES = {
    "powerpoint": "powerpnt",
    "word": "winword",
    "excel": "excel",
    "outlook": "outlook",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "task manager": "taskmgr",
    "calculator": "calc",
    "notepad++": "notepad++",
    "vs code": "code",
    "vscode": "code",
}

DANGEROUS_KEYWORDS = ["rm ", "del ", "rmdir", "format", "rd /s", "shutdown", "taskkill"]