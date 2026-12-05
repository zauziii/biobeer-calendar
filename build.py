"""Build the BioBeer subscription page and iCalendar feeds from events.md."""

import argparse
import html
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "events.md"
OUTPUT = ROOT / "_site"
FINLAND = ZoneInfo("Europe/Helsinki")
SOCIETY_EVENTS = "https://bioinf.fi/pages/events.html"
UID_NAMESPACE = uuid.UUID("869dbd42-58e6-41f2-a95c-b65be07d1eaf")
CITIES = {"helsinki": "Helsinki", "turku": "Turku", "oulu": "Oulu", "tampere": "Tampere"}
COLUMNS = ["ID", "City", "Date", "Start", "End", "Venue", "Status", "Link"]
REMINDERS = ("-PT24H", "-PT2H")


@dataclass(frozen=True)
class Event:
    event_id: str
    city: str
    start: datetime
    end: datetime | None
    venue: str
    status: str
    link: str

    @property
    def title(self) -> str:
        return f"BioBeer – {CITIES[self.city]}"


@dataclass(frozen=True)
class Revision:
    sequence: int
    updated: datetime


def cells(line: str) -> list[str]:
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        return []
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1])]


def finnish_time(day: date, clock: time) -> datetime:
    local = datetime.combine(day, clock)
    candidates = {
        local.replace(tzinfo=FINLAND, fold=fold).astimezone(UTC) for fold in (0, 1)
    }
    valid = [stamp for stamp in candidates if stamp.astimezone(FINLAND).replace(tzinfo=None) == local]
    if len(valid) != 1:
        raise ValueError(f"{local:%Y-%m-%d %H:%M} falls in a Finnish clock change. Use an unambiguous time.")
    return valid[0]


def parse_event(row: list[str]) -> Event:
    event_id, city, day, start_text, end_text, venue, status, link = row
    city = city.lower()
    status = status.lower()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", event_id):
        raise ValueError("Give the event a unique ID using lowercase letters, digits and hyphens.")
    if city not in CITIES:
        raise ValueError(f"City must be one of {', '.join(CITIES.values())}.")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Enter Date as YYYY-MM-DD.")
    for label, clock in [("Start", start_text), ("End", end_text)]:
        if (clock or label == "Start") and not re.fullmatch(r"[0-9]{2}:[0-9]{2}", clock):
            raise ValueError(f"Enter {label} as HH:MM.")
    if status not in {"confirmed", "tentative", "cancelled"}:
        raise ValueError("Status must be confirmed, tentative or cancelled.")
    if any(ord(char) < 32 or ord(char) == 127 for char in venue):
        raise ValueError("Enter Venue on one line as plain text.")
    if link:
        url = urlsplit(link)
        if url.scheme != "https" or not url.hostname or re.search(r'[^\x21-\x7e]|[<>"\\]', link):
            raise ValueError("Enter Link as a plain HTTPS URL or leave it blank.")

    event_day = date.fromisoformat(day)
    start_clock = time.fromisoformat(start_text)
    start = finnish_time(event_day, start_clock)
    end = None
    if end_text:
        end_clock = time.fromisoformat(end_text)
        if end_clock == start_clock:
            raise ValueError("Choose an End time different from Start, or leave End blank.")
        end_day = event_day + timedelta(days=end_clock < start_clock)
        end = finnish_time(end_day, end_clock)
    return Event(event_id, city, start, end, venue, status, link)


def parse_schedule(markdown: str) -> dict[str, Event]:
    lines = markdown.rstrip().splitlines()
    for header_index, line in enumerate(lines):
        if cells(line) == COLUMNS:
            break
    else:
        raise ValueError("Keep the existing event table header at the end of events.md.")

    separator = cells(lines[header_index + 1]) if header_index + 1 < len(lines) else []
    if len(separator) != len(COLUMNS) or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in separator):
        raise ValueError("Keep the dashed row below the event table header.")

    events = {}
    for number, line in enumerate(lines[header_index + 2 :], start=header_index + 3):
        try:
            row = cells(line)
            if len(row) != len(COLUMNS):
                raise ValueError(f"Each row at the end of the file must have {len(COLUMNS)} cells and outer pipes.")
            event = parse_event(row)
            if event.event_id in events:
                raise ValueError(f"Duplicate ID: {event.event_id}.")
            events[event.event_id] = event
        except (ValueError, OverflowError) as error:
            raise ValueError(f"events.md, line {number}: {error}") from error
    return events


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8"
    ).stdout


def event_revisions(events: dict[str, Event], preview: bool) -> dict[str, Revision]:
    if preview:
        stamp = datetime.fromtimestamp(SOURCE.stat().st_mtime, UTC)
        return {event_id: Revision(0, stamp) for event_id in events}

    revisions: dict[str, Revision] = {}
    previous: dict[str, Event] = {}
    history = git("log", "--first-parent", "--format=%H %ct", "HEAD", "--", SOURCE.name)
    for entry in reversed(history.splitlines()):
        commit, timestamp = entry.split()
        try:
            snapshot = parse_schedule(git("show", f"{commit}:{SOURCE.name}"))
        except (ValueError, subprocess.CalledProcessError):
            # A corrected schedule can still be published after a malformed edit.
            continue
        for event_id, event in snapshot.items():
            if event != previous.get(event_id):
                earlier = revisions.get(event_id)
                sequence = earlier.sequence + 1 if earlier else 0
                revisions[event_id] = Revision(sequence, datetime.fromtimestamp(int(timestamp), UTC))
        previous = snapshot

    if events != previous:
        raise ValueError("Commit events.md before publishing. Use --preview for uncommitted changes.")
    return revisions


def ical_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ical_time(stamp: datetime) -> str:
    return stamp.strftime("%Y%m%dT%H%M%SZ")


def fold_line(line: str) -> str:
    parts = []
    current = ""
    octets = 0
    for character in line:
        size = len(character.encode("utf-8"))
        if octets + size > 75:
            parts.append(current)
            current, octets = " ", 1
        current += character
        octets += size
    parts.append(current)
    return "\r\n".join(parts)


def render_feed(name: str, events: list[Event], revisions: dict[str, Revision]) -> bytes:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//BioBeer//BioBeer Calendar//EN",
        "CALSCALE:GREGORIAN",
        f"NAME:{ical_text(name)}",
        f"X-WR-CALNAME:{ical_text(name)}",
        "X-WR-TIMEZONE:Europe/Helsinki",
        "REFRESH-INTERVAL;VALUE=DURATION:PT4H",
        "X-PUBLISHED-TTL:PT4H",
    ]
    if not events:
        # A VCALENDAR needs a component even when there are zero scheduled events.
        lines += [
            "BEGIN:VTIMEZONE", "TZID:Etc/UTC", "BEGIN:STANDARD", "DTSTART:19700101T000000",
            "TZOFFSETFROM:+0000", "TZOFFSETTO:+0000", "TZNAME:UTC", "END:STANDARD", "END:VTIMEZONE",
        ]
    for event in events:
        revision = revisions[event.event_id]
        updated = ical_time(revision.updated)
        uid = uuid.uuid5(UID_NAMESPACE, event.event_id)
        title = event.title
        if event.status == "cancelled":
            title = f"Cancelled: {title}"
        link = event.link or SOCIETY_EVENTS
        description = f"{title}\nSee event information: {link}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{updated}",
            f"LAST-MODIFIED:{updated}",
            f"SEQUENCE:{revision.sequence}",
            f"DTSTART:{ical_time(event.start)}",
            f"STATUS:{event.status.upper()}",
            f"SUMMARY:{ical_text(title)}",
            f"DESCRIPTION:{ical_text(description)}",
            f"URL:{link}",
            "TRANSP:TRANSPARENT",
        ]
        if event.end:
            lines.append(f"DTEND:{ical_time(event.end)}")
        if event.venue:
            lines.append(f"LOCATION:{ical_text(event.venue)}")
        if event.status == "confirmed":
            for reminder in REMINDERS:
                lines += [
                    "BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{reminder}",
                    f"DESCRIPTION:{ical_text(event.title)}", "END:VALARM",
                ]
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return ("\r\n".join(fold_line(line) for line in lines) + "\r\n").encode("utf-8")


def webcal(url: str) -> str:
    return urlunsplit(urlsplit(url)._replace(scheme="webcal"))


def render_event(event: Event) -> str:
    local = event.start.astimezone(FINLAND)
    day = f"{local:%A}, {local.day} {local:%B %Y}"
    timing = f"{local:%H:%M}"
    if event.end:
        end = event.end.astimezone(FINLAND)
        timing += f"–{end:%H:%M}"
        if local.date() != end.date():
            timing += " (next day)"
    status = ""
    if event.status != "confirmed":
        status = f'<span class="event-status">{event.status.capitalize()}</span>'
    return f"""<article class="event" data-city="{event.city}" data-until="{(event.end or event.start).isoformat()}">
  <div class="event-date"><span>{local:%b}</span><strong>{local.day}</strong></div>
  <div>
    <h3>{html.escape(event.title)} {status}</h3>
    <p><time datetime="{event.start.isoformat()}">{day} · {timing}</time></p>
    <p>{html.escape(event.venue or 'Venue to be announced')}</p>
  </div>
  <a class="event-link" href="{html.escape(event.link or SOCIETY_EVENTS)}">Event details</a>
</article>"""


def render_page(site_url: str, events: list[Event]) -> str:
    options = []
    city_links = []
    for city, name in {"all": "All cities", **CITIES}.items():
        filename = "biobeer.ics" if city == "all" else f"biobeer-{city}.ics"
        url = f"{site_url}/{filename}"
        options.append(f'<option value="{city}" data-url="{html.escape(url)}">{name}</option>')
        city_links.append(f'<li><a href="{html.escape(url)}">{name}</a></li>')

    now = datetime.now(UTC)
    upcoming = [event for event in events if (event.end or event.start) > now]
    template = (ROOT / "index.template.html").read_text(encoding="utf-8")
    replacements = {
        "FEED_URL": html.escape(f"{site_url}/biobeer.ics"),
        "WEBCAL_URL": html.escape(webcal(f"{site_url}/biobeer.ics")),
        "CITY_OPTIONS": "\n".join(options),
        "CITY_LINKS": "\n".join(city_links),
        "EVENTS": "\n".join(render_event(event) for event in upcoming),
        "EMPTY_HIDDEN": " hidden" if upcoming else "",
    }
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda token: replacements[token[1]], template)


def build(site_url: str, preview: bool) -> None:
    site_url = site_url.rstrip("/")
    location = urlsplit(site_url)
    if location.scheme not in {"http", "https"} or not location.hostname or location.query or location.fragment:
        raise ValueError("Provide the complete site URL without a query string or fragment.")

    schedule = parse_schedule(SOURCE.read_text(encoding="utf-8"))
    revisions = event_revisions(schedule, preview)
    events = sorted(schedule.values(), key=lambda event: (event.start, event.event_id))
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "biobeer.ics").write_bytes(render_feed("BioBeer · All cities", events, revisions))
    for city, name in CITIES.items():
        matching = [event for event in events if event.city == city]
        (OUTPUT / f"biobeer-{city}.ics").write_bytes(render_feed(f"BioBeer · {name}", matching, revisions))

    for filename in ("styles.css", "calendar.js", "biobeer.png"):
        shutil.copyfile(ROOT / filename, OUTPUT / filename)
    (OUTPUT / "index.html").write_text(render_page(site_url, events), encoding="utf-8")
    print(f"Built {len(CITIES) + 1} calendar feeds from {len(events)} event rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-url", default="http://localhost:8000")
    parser.add_argument("--preview", action="store_true", help="Build without Git history for a local preview.")
    args = parser.parse_args()
    try:
        build(args.site_url, args.preview)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Build failed: {error}\n")
