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