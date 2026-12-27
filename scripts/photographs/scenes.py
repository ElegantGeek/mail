"""What the pictures show beside the open message, for photograph.py: each by its
name in resources/screenshots. A picture that isn't here shows the open message.

- `settings`: settings of the app, as people choose them.
- `tabs(kept)`: the tabs it opens with, made from the demo's.
- `conversations`: the subjects of more messages with a tab of their own.
- `clicks`: where to click then, in points from the window's corner.
- `top`: where to turn the wheel up to the top then, in the same way.
- `thread`: whether the open message is part of a conversation.
- `stays`: whether it leaves something that other pictures would show. It comes
  after them in both themes.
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
    "desktop-tabs": {"tabs": every_workspace, "conversations": ["Invitation: Product review"]},
    "desktop-storage": {"tabs": storage},
    "desktop-calendar": {"tabs": first(calendar("week"), "Calendar")},
    "desktop-agenda": {"tabs": first(calendar("agenda"), "Calendar")},
    "desktop-contacts": {"tabs": first({"workspace": "contacts"}, "Contacts")},
    # The first account's server storage, and its third entry, Launch plan.pdf. The
    # app keeps a copy of it, which would count in the storage's numbers.
    "desktop-files": {"tabs": first({"workspace": "files"}, "Files"), "clicks": [(120, 312), (400, 300)], "stays": True},
    # The two messages stay in the mailbox. The app opens it at the newest message,
    # and the earlier ones stand above.
    "desktop-thread": {"thread": True, "stays": True, "top": (960, 560)},
}


def groups(paths):
    """The pictures of one look by what they show, those that leave something last."""
    found = {}
    for path in paths:
        found.setdefault(path if path in SCENES else "", []).append(path)
    return sorted(((SCENES.get(name, {}), names) for name, names in found.items()), key=lambda one: bool(one[0].get("stays")))
