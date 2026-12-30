"""The part that talks to automatio.ai. Nothing of Ulauncher in here."""

import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

SITE = "https://automatio.ai"
KEYS_URL = SITE + "/integrations?tab=api-keys"
TIMEOUT_S = 90
POLL_S = 4
LONGEST_PAUSE_S = 60


class AutomatioError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status

    @property
    def is_passing(self):
        """The same call can work a moment later. Without a status there was no answer at all."""
        return self.status is None or self.status == 429 or self.status >= 500


def task_url(job_id):
    return SITE + "/chat/" + quote(job_id, safe="")


def call(key, path, body=None, timeout=TIMEOUT_S):
    request = urllib.request.Request(
        SITE + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "automatio-ulauncher"},
    )
    status = 200
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read()
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read()
    except OSError as error:
        raise AutomatioError("Could not reach Automatio. Check your internet connection.") from error

    try:
        answer = json.loads(text)
    except ValueError:
        answer = None
    if status >= 400:
        raise refusal(status, answer)
    if not isinstance(answer, dict):
        raise AutomatioError("Automatio sent an answer that could not be read. Try again.", 502)
    return answer


def refusal(status, answer):
    answer = answer if isinstance(answer, dict) else {}
    said = answer.get("error")
    if not isinstance(said, str):
        said = f"Automatio answered with status {status}."
    action = (answer.get("remedy") or {}).get("action")
    if isinstance(action, str):
        said = "{}. {}".format(said.rstrip(".!?"), action)
    return AutomatioError(said, status)


def start_task(key, goal, request_id):
    """The same request_id again returns the first task, never a second one."""
    body = {"goal": goal, "idempotencyKey": request_id}
    try:
        return call(key, "/api/v1/agent", body)
    except AutomatioError as error:
        if not error.is_passing:
            raise
        return call(key, "/api/v1/agent", body)


def newest_tasks(key, limit, timeout):
    return call(key, f"/api/v1/agent/jobs?limit={limit}", timeout=timeout).get("jobs") or []


def get_task(key, job_id):
    return call(key, "/api/v1/agent/" + quote(job_id, safe=""))


def wait_for_task(key, job_id, pause=time.sleep):
    failures = 0
    while True:
        try:
            task = get_task(key, job_id)
            if task.get("status") != "running":
                return task
            failures = 0
        except AutomatioError as error:
            if not error.is_passing:
                raise
            failures += 1
        pause(min(POLL_S * 2**failures, LONGEST_PAUSE_S))


def result_text(task):
    if task.get("resultWithheld"):
        return "Automatio does not hand this result to other apps. Open the task to read it."
    result = (task.get("result") or "").strip()
    if result:
        return result
    return {
        "running": "The agent is still working on it.",
        "awaiting_input": "The agent needs an answer from you. Open the task.",
        "cancelled": "The task was stopped.",
        "completed": "The task ended without a written result.",
    }.get(task.get("status"), "The task failed.")


def search(key, words):
    return (call(key, "/api/v1/tools/web_search", {"query": words}).get("data") or {}).get("results") or []


def read_page(key, url):
    """The page as Markdown, with its title and address on top."""
    answer = call(key, "/api/v1/tools/web_read_url", {"url": url})
    if "_storedFull" in answer:
        raise AutomatioError("This page is too long to be handed over whole. Give the agent a question about it instead.", 413)
    page = answer.get("data") or {}
    content = (page.get("content") or "").strip()
    if not content:
        raise AutomatioError(answer.get("error") or "This page has no text that can be read.", 502)
    return "# {}\n\n{}\n\n{}".format(page.get("title") or url, url, content)


def web_address(typed):
    """A full web address from what the user typed, or None."""
    typed = typed.strip()
    if not typed or re.search(r"\s", typed):
        return None
    url = typed if re.match(r"[a-z][a-z\d+.-]*://", typed, re.IGNORECASE) else "https://" + typed
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return None
    is_web = parts.scheme.lower() in ("http", "https") and re.search(r"[^.]\.[^.]", host) and "@" not in parts.netloc
    return url if is_web else None
