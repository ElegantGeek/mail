"""What the pictures show beside the open message, for photograph.py: each by its
name in resources/screenshots. A picture that isn't here shows the open message.

- `settings`: settings of the app, as people choose them.
- `tabs(kept)`: the tabs it opens with, made from the demo's.
- `clicks`: where to click then, in points from the window's corner.
- `thread`: whether the open message is part of a conversation.
"""
from demo_mailbox import TODAY


def first(place, title=""):
    """This place is the tab that shows, and the open message comes after it."""
    def tabs(kept):
        return {"active": 0, "tabs": [{"location": place, "title": title}, *kept["tabs"][1:]]}
    return tabs


def calendar(mode):
    return {"workspace": "calendar", "date": f"{TODAY:%Y-%m-%d}", "mode": mode}


def every_workspace(kept):
    """Three conversations and one tab of each other workspace."""
    kept["tabs"] += [{"location": {"workspace": "contacts"}, "title": "Contacts"}, {"location": {"workspace": "files"}, "title": "Files"}]
    return kept


def storage(kept):
    kept["tabs"][0]["settings"] = "Data"
    return kept


def list_alone(kept):
    """The minimal layout shows the list or a message, each on its own."""
    kept["tabs"][0]["location"].pop("conversation")
    return kept


SCENES = {
    "desktop-green": {"settings": {"themePreset": "green"}},
    "desktop-purple": {"settings": {"themePreset": "purple"}},
    "desktop-teal": {"settings": {"themePreset": "teal"}},
    "desktop-minimal": {"settings": {"workspaceLayout": "minimal"}, "tabs": list_alone},
    "desktop-profiles": {"settings": {"showAccountBadges": True, "accountColors": {"1": "#8b5cf6", "2": "#f97316"}}},
    "desktop-tabs": {"tabs": every_workspace},
    "desktop-storage": {"tabs": storage},
    "desktop-calendar": {"tabs": first(calendar("week"), "Calendar")},
    "desktop-agenda": {"tabs": first(calendar("agenda"), "Calendar")},
    "desktop-contacts": {"tabs": first({"workspace": "contacts"}, "Contacts")},
    "desktop-files": {"tabs": first({"workspace": "files"}, "Files")},
    # The last, since the two messages stay in the mailbox.
    "desktop-thread": {"thread": True},
}


def groups(paths):
    """The pictures of one look by what they show, those with a conversation last."""
    found = {}
    for path in paths:
        found.setdefault(path if path in SCENES else "", []).append(path)
    return sorted(((SCENES.get(name, {}), names) for name, names in found.items()), key=lambda one: bool(one[0].get("thread")))
