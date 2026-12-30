import logging
import textwrap
import threading
import uuid

import gi

gi.require_version("Notify", "0.7")
from gi.repository import Notify
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.client.Extension import Extension
from ulauncher.api.shared.action.ActionList import ActionList
from ulauncher.api.shared.action.CopyToClipboardAction import CopyToClipboardAction
from ulauncher.api.shared.action.DoNothingAction import DoNothingAction
from ulauncher.api.shared.action.ExtensionCustomAction import ExtensionCustomAction
from ulauncher.api.shared.action.HideWindowAction import HideWindowAction
from ulauncher.api.shared.action.OpenUrlAction import OpenUrlAction
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.event import ItemEnterEvent, KeywordQueryEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem
from ulauncher.api.shared.item.ExtensionSmallResultItem import ExtensionSmallResultItem

import automatio

logger = logging.getLogger(__name__)

ICON = "images/icon.png"
SHOWN_TASKS = 8
SHOWN_RESULTS = 8
SHOWN_LINES = 10
LINE_WIDTH = 85
LIST_TIMEOUT_S = 10  # Ulauncher waits for the list while the user looks at it
STATUS = {
    "running": "Working",
    "awaiting_input": "Needs an answer from you",
    "completed": "Done",
    "failed": "Failed",
    "cancelled": "Stopped",
}


def row(name, description="", on_enter=None):
    return ExtensionResultItem(icon=ICON, name=name, description=description, highlightable=False, on_enter=on_enter or DoNothingAction())


def step(name, **details):
    """Pressing Enter keeps Ulauncher open and comes back to `Entered`."""
    return ExtensionCustomAction({"step": name, **details}, keep_app_open=True)


def show(*rows):
    return RenderResultListAction(list(rows))


def tell(title, text):
    Notify.Notification.new(title, text).show()


def shown_error(function):
    """An error of Automatio becomes a row in the list."""

    def with_error(self, event, extension):
        key = extension.preferences["api_key"].strip()
        if not key:
            return show(
                row("Add your API key", "Enter opens the page where you make one. Then paste it into the preferences of this extension.", OpenUrlAction(automatio.KEYS_URL))
            )
        try:
            return function(self, event, key)
        except automatio.AutomatioError as error:
            return show(row("Automatio did not do this", str(error)))

    return with_error


class Typed(EventListener):
    @shown_error
    def on_event(self, event, key):
        typed = (event.get_argument() or "").strip()
        if not typed:
            tasks = automatio.newest_tasks(key, SHOWN_TASKS, LIST_TIMEOUT_S)
            if not tasks:
                return show(row("Type a task, a question or a web address", "Example: compare the prices of three standing desks"))
            return show(*(self.task(task) for task in tasks))

        rows = [
            row(typed, "Give this task to the Automatio agent", step("start", goal=typed)),
            row("Search the web", typed, step("search", words=typed)),
        ]
        url = automatio.web_address(typed)
        if url:
            rows.insert(0, row("Copy page as Markdown", url, step("read", url=url)))
        return show(*rows)

    @staticmethod
    def task(task):
        title = task.get("title") or "Untitled task"
        return row(title, STATUS.get(task["status"], task["status"]), step("result", job_id=task["jobId"], title=title))


class Entered(EventListener):
    @shown_error
    def on_event(self, event, key):
        data = event.get_data()
        return getattr(self, data.pop("step"))(key, **data)

    @staticmethod
    def start(key, goal):
        job_id = automatio.start_task(key, goal, str(uuid.uuid4()))["jobId"]
        threading.Thread(target=follow, args=(key, job_id, goal), daemon=True).start()
        return HideWindowAction()

    @staticmethod
    def result(key, job_id, title):
        task = automatio.get_task(key, job_id)
        text = automatio.result_text(task)
        lines = [part for line in text.splitlines() if line.strip() for part in textwrap.wrap(line, LINE_WIDTH)]
        rows = [row("Open in Automatio", title, OpenUrlAction(automatio.task_url(job_id)))]
        if task.get("result") and not task.get("resultWithheld"):
            rows.insert(0, row("Copy result", title, CopyToClipboardAction(text)))
        rows += [ExtensionSmallResultItem(icon=ICON, name=line, highlightable=False, on_enter=CopyToClipboardAction(line)) for line in lines[:SHOWN_LINES]]
        return show(*rows)

    @staticmethod
    def search(key, words):
        hits = automatio.search(key, words)[:SHOWN_RESULTS]
        if not hits:
            return show(row("Nothing found", "Try other words"))
        return show(*(row(hit.get("title") or hit["url"], hit.get("description") or hit["url"], OpenUrlAction(hit["url"])) for hit in hits))

    @staticmethod
    def read(key, url):
        text = automatio.read_page(key, url)
        tell("The page is on your clipboard", url)
        return ActionList([CopyToClipboardAction(text), HideWindowAction()])


def follow(key, job_id, goal):
    """Tells when the task is over. It runs in its own thread."""
    title = textwrap.shorten(goal, 80, placeholder="…")
    tell("Automatio is working", title)
    try:
        task = automatio.wait_for_task(key, job_id)
    except automatio.AutomatioError as error:
        logger.error("The task %s could not be followed: %s", job_id, error)
        return tell("Automatio: " + title, str(error))
    status = STATUS.get(task.get("status"), "Over")
    return tell(f"{status}: {title}", textwrap.shorten(automatio.result_text(task), 300, placeholder="…"))


class AutomatioExtension(Extension):
    def __init__(self):
        super().__init__()
        self.subscribe(KeywordQueryEvent, Typed())
        self.subscribe(ItemEnterEvent, Entered())


if __name__ == "__main__":
    Notify.init("Automatio")
    AutomatioExtension().run()
