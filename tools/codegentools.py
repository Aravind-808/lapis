"""
Delegates code generation to a stronger coder-specific model
(qwen2.5-coder:7b) for tasks the primary orchestrator model (qwen3:4b-instruct)
struggles with — medium-sized projects, harder LeetCode problems, anything
needing real reasoning about code rather than boilerplate.

generate_and_write_code writes the coder model's output directly to disk
itself, rather than returning it as text for the orchestrator to retype
into write_file/write_project_file. This matters: on a small orchestrator
model, retyping a large code block from context is unreliable — lines get
dropped, comprehensions get mangled, and past a certain distance in the
conversation the model starts reconstructing from memory instead of
copying exactly. Writing deterministically in Python removes that failure
mode completely, since neither model is responsible for faithfully
reproducing the code — the coder model generates it once, and this
function is the only thing that ever touches the file.
"""

import re
import ollama
from config import MODEL, CODER_MODEL
from tools.basictools import write_file
from tools.projecttools import write_project_file
import requests
from config import MODEL, CODER_MODEL, OPENROUTER_API_KEY, CODER_MODEL_API, OPENROUTER_URL, CODER_MODEL_API_FALLBACK


CODER_SYSTEM_PROMPT = (
    "You are an expert software engineer. Write correct, complete, working "
    "code for the following task. Do not explain unless asked. Return the "
    "full code in a single fenced code block, with necessary imports. If "
    "it's a LeetCode-style problem, instantiate the Solution class and "
    "print a call with example input so it's runnable as-is."
)


def _strip_code_fence(text):
    """Extract code from a single markdown fence if present, otherwise
    return the text unchanged."""
    match = re.search(r"```(?:\w+)?\n(.*?)```", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def _call_coder_model(task_description):
    ollama.chat(model=MODEL, messages=[], keep_alive=0)

    response = ollama.chat(
        model=CODER_MODEL,
        messages=[
            {"role": "system", "content": CODER_SYSTEM_PROMPT},
            {"role": "user", "content": task_description},
        ],
        options={"num_predict": 2000, "num_ctx": 4000},
        keep_alive=0,
    )

    return _strip_code_fence(response.message.content)


def generate_and_write_code(task_description, filename, project_name=None, subfolder=""):
    """Delegate a coding task to a stronger coder-specific model
    (qwen2.5-coder:7b) and write its output DIRECTLY to disk — no
    retyping involved. Use this instead of writing code yourself for
    anything beyond basic boilerplate: medium-sized projects, non-trivial
    algorithms, or hard LeetCode-style problems.

    Args:
        task_description: A clear, complete description of what code to
                           write — language, requirements, constraints,
                           function signatures if relevant. If this file
                           depends on another file already written in the
                           same project, first call read_project_file on
                           that file and include the relevant parts
                           (imports, class names, function signatures)
                           directly in this description.
        filename: The filename to write, e.g. 'routes.py' or
                  'threesum.py'. For project files, use just the filename
                  — do not include the project folder in the path.
        project_name: ONLY set this if the file is one part of a
                      multi-file project already created with
                      create_project (e.g. a Flask app with routes.py,
                      models.py, etc.). For a single standalone file like
                      one LeetCode solution — even if the user says "put
                      it in the X folder" — that is just a folder, use
                      subfolder instead, NOT project_name. Do not call
                      create_project just to satisfy this parameter.
        subfolder: Use this for a single standalone file, including
                   LeetCode/competitive-programming solutions, when the
                   user names a folder to save it in (e.g. "save it in
                   the leetcode folder" → subfolder='leetcode'). Leave
                   empty to save to the file's existing location or the
                   default notes folder. Do not set both project_name and
                   subfolder.
    """
    try:
        code = _call_coder_model(task_description)
    except Exception as e:
        return f"Error generating code with {CODER_MODEL}: {str(e)}"

    if project_name:
        return write_project_file(project_name, filename, code)
    return write_file(filename, code, subfolder=subfolder)


def _post_to_openrouter(model_id, task_description):
    resp = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
        json={
            "model": model_id,
            "messages": [
                {"role": "system", "content": CODER_SYSTEM_PROMPT},
                {"role": "user", "content": task_description},
            ],
            "max_tokens": 4000,
        },
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"OpenRouter error {resp.status_code}: {resp.text[:300]}")

    data = resp.json()
    message = data.get("choices", [{}])[0].get("message", {})
    content = message.get("content") or message.get("reasoning")
    if not content:
        raise RuntimeError(f"Empty response from {data.get('model', model_id)} — raw: {message}")

    print(f"  (OpenRouter routed to: {data.get('model', model_id)})")
    return content


def _call_coder_model_api(task_description):
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set in .env — cloud coder requires it.")

    try:
        content = _post_to_openrouter(CODER_MODEL_API, task_description)
    except RuntimeError as e:
        print(f"  ({CODER_MODEL_API} failed ({e}) — falling back to {CODER_MODEL_API_FALLBACK})")
        content = _post_to_openrouter(CODER_MODEL_API_FALLBACK, task_description)

    return _strip_code_fence(content)

def generate_and_write_code_api(task_description, filename, project_name=None, subfolder=""):
    """Delegate a coding task to a cloud-hosted, much larger coder model
    (Qwen3 Coder 480B via OpenRouter's free tier) and write its output
    DIRECTLY to disk — same behavior as generate_and_write_code, but using
    a far stronger model over the network instead of your local 7B model.
    No local VRAM impact, no model swap. Free tier: 50 requests/day (1000
    after a one-time $10 credit top-up), 20 requests/minute.

    Args:
        task_description: A clear, complete description of what code to
                           write — same guidance as generate_and_write_code.
        filename: The filename to write, e.g. 'routes.py'.
        project_name: If part of a project created with create_project.
        subfolder: For standalone files only, not project files.

    Returns:
        Confirmation message with the file path, or an error message
    """
    try:
        code = _call_coder_model_api(task_description)
    except Exception as e:
        return f"Error generating code via OpenRouter ({CODER_MODEL_API}): {str(e)}"

    if project_name:
        return write_project_file(project_name, filename, code)
    return write_file(filename, code, subfolder=subfolder)


# def generate_code_with_coder(task_description):
#     """Delegate a coding task to a stronger coder-specific model
#     (qwen2.5-coder:7b) and get the code back as text, WITHOUT writing it
#     to a file. Only use this if you specifically need to inspect, modify,
#     or combine the code before deciding where it goes — otherwise prefer
#     generate_and_write_code, which writes it directly and avoids retyping
#     errors.

#     Args:
#         task_description: A clear, complete description of what code to
#                            write.

#     Returns:
#         The generated code as text, with markdown fences already stripped
#     """
#     try:
#         return _call_coder_model(task_description)
#     except Exception as e:
#         return f"Error generating code with {CODER_MODEL}: {str(e)}"