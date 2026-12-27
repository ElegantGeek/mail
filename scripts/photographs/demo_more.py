"""The demo mailbox's calendars, contacts and files. demo_dav.py serves them on
this machine, and the released app fetches them as it does everybody's.
"""
import json
import re
import sqlite3
import time
import urllib.parse

from demo_dav import Entry, Server
from demo_mailbox import ACCOUNTS, PASSWORD, TODAY, ask, page

PORT = 14145
ALEX, SUPPORT = ACCOUNTS.values()
CALENDARS = {ALEX: ("Work", "#3478f6"), SUPPORT: ("Support", "#8b5cf6")}
# Whose, what, where, and from when to when. A day alone lasts all day.
EVENTS = [
    (ALEX, "Product launch", "", "20260907", "20260908"),
    (ALEX, "Design sprint", "", "20260909", "20260912"),
    (ALEX, "Design review", "Studio", "20260909T093000", "20260909T103000"),
    (SUPPORT, "Team standup", "", "20260910T100000", "20260910T103000"),
    (ALEX, "Customer call", "Video call", "20260911T140000", "20260911T150000"),
]
CONTACTS = [
    (ALEX, "Alex", "Morgan", "alex@flectar.com", "Flectar", "Product designer", "+1 555 0108", "https://flectar.com",
     "Coordinates product design and launch planning."),
    (ALEX, "Maya", "Chen", "maya@cloudflare.com", "Cloudflare", "Partnerships", "+1 555 0112", "", ""),
    (ALEX, "Diego", "Ruiz", "diego@github.com", "GitHub", "Engineering", "+1 555 0134", "", ""),
    (ALEX, "Priya", "Shah", "priya@linear.app", "Linear", "Product", "+1 555 0147", "", ""),
    (SUPPORT, "Jordan", "Lee", "jordan@flectar.com", "Flectar", "Support", "+1 555 0163", "", ""),
    (SUPPORT, "Samira", "Patel", "samira@example.com", "", "", "+1 555 0171", "", ""),
]
FAVORITES = "alex@flectar.com", "diego@github.com"


def lines(*parts):
    return "\r\n".join([*filter(None, parts), ""]).encode()


def event(number, title, place, start, end):
    kind = "" if "T" in start else ";VALUE=DATE"
    return lines("BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Demo//EN", "BEGIN:VEVENT", f"UID:demo-event-{number}",
                 "DTSTAMP:20260901T080000Z", f"DTSTART{kind}:{start}", f"DTEND{kind}:{end}", f"SUMMARY:{title}",
                 place and f"LOCATION:{place}", "END:VEVENT", "END:VCALENDAR")


def card(number, given, family, address, company, title, phone, site, note):
    return lines("BEGIN:VCARD", "VERSION:3.0", f"UID:demo-contact-{number}", f"N:{family};{given};;;", f"FN:{given} {family}",
                 f"EMAIL;TYPE=WORK:{address}", f"TEL;TYPE=CELL:{phone}", company and f"ORG:{company}", title and f"TITLE:{title}",
                 site and f"URL:{site}", note and f"NOTE:{note}", "END:VCARD")


def launch_plan(svg):
    """The page the drawn pictures show, which is an SVG of filled outlines, as a
    PDF. Nothing else is in it, so this knows no other SVG."""
    out = ["0.595 0 0 -0.595 0 842 cm"]

    def color(value):
        return " ".join(f"{int(value[at:at + 2], 16) / 255:.3f}" for at in (1, 3, 5))

    def outline(path):
        x = y = 0.0
        for word, numbers in re.findall(r"([MLHVQZ])([^MLHVQZ]*)", path):
            numbers = [float(one) for one in re.findall(r"-?[\d.]+", numbers)]
            step = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "Z": 1}[word]
            for at in range(0, len(numbers) or 1, step):
                some = numbers[at:at + step]
                if word == "Z":
                    out.append("h")
                elif word == "Q":
                    # PDF has cubic curves only.
                    (a, b, end, low) = some
                    curve = x + 2 / 3 * (a - x), y + 2 / 3 * (b - y), end + 2 / 3 * (a - end), low + 2 / 3 * (b - low), end, low
                    out.append(" ".join(f"{one:.2f}" for one in curve) + " c")
                    x, y = end, low
                else:
                    x = some[0] if word in "MLH" else x
                    y = some[-1] if word in "MLV" else y
                    out.append(f"{x:.2f} {y:.2f} {'m' if word == 'M' and not at else 'l'}")
    group = "none"
    for tag, given in re.findall(r"<(/?\w+)([^>]*)>", svg):
        given = dict(re.findall(r'([\w-]+)="([^"]*)"', given))
        if tag == "g":
            group = given["fill"]
        if tag not in ("path", "rect"):
            continue
        fill, stroke = given.get("fill", "none" if "stroke" in given else group), given.get("stroke", "none")
        if tag == "rect":
            out.append(" ".join(given.get(one, "0") for one in ("x", "y", "width", "height")) + " re")
        if fill != "none":
            out.insert(-1 if tag == "rect" else len(out), f"{color(fill)} rg")
        if stroke != "none":
            out.insert(-1 if tag == "rect" else len(out), f"{color(stroke)} RG {given.get('stroke-width', '1')} w")
        if tag == "path":
            outline(given["d"])
        out.append("f" if fill != "none" else "S")
    return page("\n".join(out).encode(), b"595 842")


def entries(pictures):
    found = {}
    for user, (name, color) in CALENDARS.items():
        found |= {f"/{user}/": Entry("user", user), f"/{user}/calendars/": Entry("folder", "Calendars"),
                  f"/{user}/calendars/{name.lower()}/": Entry("calendar", name, color=color),
                  f"/{user}/contacts/": Entry("folder", "Contacts"), f"/{user}/contacts/contacts/": Entry("book", "Contacts")}
    for number, (user, *rest) in enumerate(EVENTS, 1):
        found[f"/{user}/calendars/{CALENDARS[user][0].lower()}/{number}.ics"] = Entry("file", f"{number}.ics", event(number, *rest), "text/calendar")
    for number, (user, *rest) in enumerate(CONTACTS, 1):
        found[f"/{user}/contacts/contacts/{number}.vcf"] = Entry("file", f"{number}.vcf", card(number, *rest), "text/vcard")
    root = f"/{ALEX}/files/"

    def day(number):
        return TODAY.replace(day=number, hour=8)
    found[root] = Entry("folder", "My files", changed=day(7), used=round(2.4 * 2**30), free=round(7.6 * 2**30))
    for name, number in (("Brand assets", 7), ("Research", 6)):
        found[f"{root}{name}/"] = Entry("folder", name, changed=day(number))
    for name, media, number, body in [
        ("Project brief.txt", "text/plain", 8, b"Flectar Mail, public beta\n\n" + b"What we launch, for whom and when.\n" * 110),
        ("Launch plan.pdf", "application/pdf", 7, launch_plan((pictures / "demo-pdf-preview.svg").read_text())),
        ("Inbox concepts.png", "image/png", 5, (pictures / "mobile-light.png").read_bytes()),
        ("Release notes.md", "text/markdown", 3, b"# Release notes\n\n" + b"- Faster search in large mailboxes\n" * 330),
    ]:
        found[root + name] = Entry("file", name, body, media, day(number))
    return found


def serve(pictures, log=None):
    server = Server(PORT, list(ACCOUNTS.values()), entries(pictures), PASSWORD, log)
    server.start()
    return server


# The passwords the app looks for, by account and by what they are for. The files
# are opened with the mail account's own.
PASSWORDS = [(number, kind) for number in range(1, len(ACCOUNTS) + 1) for kind in (f"caldav_password:{number}", "carddav_password")]


def connect(data):
    """Both accounts' calendars and contacts and the first one's files, as the app
    keeps them once somebody has connected them in Settings."""
    url = f"http://127.0.0.1:{PORT}/"
    calendars, mail, files = (sqlite3.connect(data / f"flectar-{name}.db") for name in ("calendar", "mail", "files"))
    for number, (user, (name, color)) in enumerate(CALENDARS.items(), 1):
        home = url + urllib.parse.quote(f"{user}/")
        # The calendars and the address books are those it found then. It looks for no
        # others by itself.
        calendars.execute("INSERT INTO calendar_connections (id, account_id, kind, base_url, username, principal_url, home_set_url)"
                          " VALUES (?, ?, 'generic', ?, ?, ?, ?)", (number, number, url, user, home, f"{home}calendars/"))
        calendars.execute("INSERT INTO calendars (account_id, connection_id, url, display_name, color) VALUES (?, ?, ?, ?, ?)",
                          (number, number, f"{home}calendars/{name.lower()}/", name, color))
        mail.execute("INSERT INTO carddav_config (account_id, base_url, username, principal_url, home_set_url, kind)"
                     " VALUES (?, ?, ?, ?, ?, 'generic')", (number, url, user, home, f"{home}contacts/"))
        mail.execute("INSERT INTO carddav_addressbooks (account_id, url, display_name, is_default) VALUES (?, ?, 'Contacts', 1)",
                     (number, f"{home}contacts/contacts/"))
    files.execute("INSERT INTO connections (account_id, settings_json, updated_at) VALUES (1, ?, ?)",
                  (json.dumps({"endpoint": f"{url}{ALEX}/files/", "webdav": True}), int(time.time() * 1000)))
    for one in (calendars, mail, files):
        one.commit()
        one.close()


def favor(store):
    """The favorites, which the app keeps on this device alone. It has ended by then."""
    con = sqlite3.connect(store)
    marked = con.execute("UPDATE contact_entries SET is_favorite = 1, revision = revision + 1 WHERE id IN"
                         " (SELECT contact_id FROM contact_values WHERE kind = 'EMAIL' AND value IN (?, ?))", FAVORITES).rowcount
    con.commit()
    con.close()
    if marked != len(FAVORITES):
        raise SystemExit(f"{marked} favorites, not {len(FAVORITES)}")


def wrong(data):
    """What the app says is wrong with a connection."""
    return (ask(data / "flectar-calendar.db", "SELECT id, last_error FROM calendar_connections")
            + ask(data / "flectar-mail.db", "SELECT account_id, last_error FROM carddav_config"))


def fetched(data):
    return (ask(data / "flectar-calendar.db", "SELECT count(*) FROM calendar_events")[0][0] >= len(EVENTS)
            and ask(data / "flectar-mail.db", "SELECT count(*) FROM carddav_objects")[0][0] >= len(CONTACTS))
