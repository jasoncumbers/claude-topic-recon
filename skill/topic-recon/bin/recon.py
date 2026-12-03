#!/usr/bin/env python3
"""topic-recon helper: your watch list, and YouTube metadata through yt-dlp (optional).

Standard library only. No API keys. Nothing is downloaded but public metadata (titles, view counts, lengths).

  recon.py tools                         is yt-dlp installed? (exit 0 yes, 3 no)
  recon.py channels                      show the watch list (creates an empty one on first use)
  recon.py add <@handle or URL>...       add channels to the watch list
  recon.py search "<query>" [--limit N]  what YouTube's own search returns for a query
  recon.py recent [--limit N] [--match WORD ...] [--channel X]
                                         recent uploads from the watch list, optionally only titles with WORD
  recon.py out <slug> [--dir DIR]        print a fresh report path (default ./topic-recon/<date>-<slug>.md)

Output is JSON on stdout; messages go to stderr.
Settings (environment): TOPIC_RECON_CONFIG  folder holding channels.txt (default ~/.config/topic-recon)
                        TOPIC_RECON_OUT     report folder (default ./topic-recon)
"""
import datetime
import json
import os
import re
import shutil
import statistics
import subprocess
import sys

NO_YTDLP = 3
TIMEOUT_S = 120
MAX_LIMIT = 100
HANDLE_RE = re.compile(r"^@[A-Za-z0-9._-]{1,100}$")
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
PATH_RE = re.compile(r"^/(@[A-Za-z0-9._-]{1,100}|channel/UC[A-Za-z0-9_-]{10,40}|c/[A-Za-z0-9._-]{1,100}|user/[A-Za-z0-9._-]{1,100})(/.*)?$")

HEADER = """# topic-recon watch list: channels to check when researching a topic.
# One per line: a handle (@name) or a channel URL (https://www.youtube.com/@name).
# Lines starting with # are ignored. Leave it empty to skip watch-list checks.
"""


def say(msg):
    print(msg, file=sys.stderr)


def config_dir():
    d = os.environ.get("TOPIC_RECON_CONFIG")
    if d:
        return os.path.expanduser(d)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "topic-recon")


def channels_file():
    return os.path.join(config_dir(), "channels.txt")


def ensure_channels_file():
    path = channels_file()
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(HEADER)
        say(f"Created an empty watch list at {path}")
    return path


def normalize(entry):
    """A handle or a YouTube channel URL -> the channel's /videos URL, or None if it isn't one."""
    e = entry.strip()
    if not e or e.startswith("-"):
        return None
    if HANDLE_RE.match(e):
        return f"https://www.youtube.com/{e}/videos"
    if not re.match(r"^https?://", e):
        e = "https://" + e
    m = re.match(r"^https?://([^/?#]+)(/[^?#]*)?", e)
    if not m or m.group(1).lower() not in YT_HOSTS:
        return None
    pm = PATH_RE.match(m.group(2) or "")
    if not pm:
        return None
    return f"https://www.youtube.com/{pm.group(1)}/videos"


def read_channels():
    path = ensure_channels_file()
    good, bad = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            url = normalize(s)
            (good if url else bad).append(url or s)
    return path, good, bad


def ytdlp():
    return shutil.which("yt-dlp")


def need_ytdlp():
    exe = ytdlp()
    if not exe:
        say("yt-dlp isn't installed, so YouTube metadata can't be fetched directly. That's fine: research the topic "
            "with web search instead. To add it later: `brew install yt-dlp` (macOS) or see "
            "https://github.com/yt-dlp/yt-dlp#installation")
        sys.exit(NO_YTDLP)
    return exe


def fetch(exe, target, limit):
    cmd = [exe, "--flat-playlist", "--dump-single-json", "--no-warnings",
           "--playlist-end", str(limit), "--", target]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {TIMEOUT_S}s"
    if r.returncode != 0:
        last = (r.stderr.strip().splitlines() or ["no message"])[-1]
        return None, last[:300]
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, "yt-dlp returned something that isn't JSON"


def video_row(e, channel=None):
    vid = e.get("id")
    url = e.get("url") or ""
    if vid and not url.startswith("http"):
        url = f"https://www.youtube.com/watch?v={vid}"
    kind = "short" if "/shorts/" in url else "video"
    row = {
        "title": e.get("title"),
        "channel": e.get("channel") or e.get("uploader") or channel,
        "views": e.get("view_count"),
        "duration_s": e.get("duration"),
        "url": url,
        "kind": kind,
    }
    if e.get("upload_date"):
        row["upload_date"] = e["upload_date"]
    elif e.get("timestamp"):
        row["upload_date"] = datetime.datetime.fromtimestamp(e["timestamp"], datetime.timezone.utc).strftime("%Y%m%d")
    return row


def summarize(rows):
    views = [r["views"] for r in rows if isinstance(r.get("views"), int)]
    out = {"count": len(rows), "with_view_counts": len(views)}
    if views:
        out.update(median_views=int(statistics.median(views)), max_views=max(views), min_views=min(views))
    out["channels"] = len({r["channel"] for r in rows if r.get("channel")})
    return out


def clamp(n):
    """--limit as a whole number from 1 to MAX_LIMIT; anything else stops with a plain message (exit 2)."""
    s = str(n).strip()
    if not re.fullmatch(r"[0-9]{1,6}", s):
        say(f"--limit must be a whole number from 1 to {MAX_LIMIT}, not {s!r}.")
        sys.exit(2)
    return max(1, min(int(s), MAX_LIMIT))


def take_opt(args, name, default=None, many=False):
    vals, rest, i = [], [], 0
    while i < len(args):
        if args[i] == name and i + 1 < len(args):
            vals.append(args[i + 1])
            i += 2
        else:
            rest.append(args[i])
            i += 1
    if many:
        return vals, rest
    return (vals[-1] if vals else default), rest


def cmd_tools(_):
    exe = ytdlp()
    if not exe:
        need_ytdlp()
    r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
    print(json.dumps({"yt_dlp": exe, "version": r.stdout.strip()}))


def cmd_channels(_):
    path, good, bad = read_channels()
    print(json.dumps({"file": path, "channels": good, "unreadable_lines": bad}, indent=2))
    if not good:
        say("The watch list is empty. Add channels with: recon.py add @handle https://www.youtube.com/@other")


def cmd_add(args):
    if not args:
        say("Give at least one @handle or channel URL.")
        sys.exit(2)
    path, good, _ = read_channels()
    added, rejected = [], []
    for a in args:
        url = normalize(a)
        if not url:
            rejected.append(a)
        elif url not in good and url not in added:
            added.append(url)
    if added:
        with open(path, "a", encoding="utf-8") as f:
            for u in added:
                f.write(u.removesuffix("/videos") + "\n")
    print(json.dumps({"file": path, "added": added, "rejected": rejected}, indent=2))
    if rejected:
        say("Rejected (not a YouTube handle or channel URL): " + ", ".join(rejected))
        sys.exit(1)


def cmd_search(args):
    limit, args = take_opt(args, "--limit", 20)
    n = clamp(limit)
    query = " ".join(args).strip()
    if not query:
        say('Give a query, e.g. recon.py search "how to start composting"')
        sys.exit(2)
    exe = need_ytdlp()
    data, err = fetch(exe, f"ytsearch{n}:{query}", n)
    if err:
        print(json.dumps({"query": query, "error": err}))
        sys.exit(1)
    rows = [video_row(e) for e in (data.get("entries") or []) if e]
    print(json.dumps({"query": query, "summary": summarize(rows), "results": rows}, indent=2))


def cmd_recent(args):
    limit, args = take_opt(args, "--limit", 30)
    n = clamp(limit)
    words, args = take_opt(args, "--match", many=True)
    only, args = take_opt(args, "--channel")
    exe = need_ytdlp()
    if only:
        url = normalize(only)
        if not url:
            say(f"Not a YouTube handle or channel URL: {only}")
            sys.exit(2)
        targets = [url]
    else:
        _, targets, _ = read_channels()
        if not targets:
            say("The watch list is empty, so there's nothing to check. Add channels with recon.py add, or skip this step.")
            print(json.dumps({"channels": [], "matches": []}))
            return
    terms = [w.strip().lower() for w in words if w.strip()]
    pats = [re.compile(r"\b" + re.escape(w), re.IGNORECASE) for w in terms]
    per_channel, matches = [], []
    for t in targets:
        data, err = fetch(exe, t, n)
        if err:
            per_channel.append({"channel": t, "error": err})
            continue
        name = data.get("channel") or data.get("uploader") or data.get("title") or t
        rows = [video_row(e, name) for e in (data.get("entries") or []) if e]
        hit = [r for r in rows if not pats or any(p.search(r["title"] or "") for p in pats)]
        per_channel.append({"channel": name, "url": t, "scanned": len(rows), "matched": len(hit),
                            "summary": summarize(rows)})
        matches.extend(hit)
    print(json.dumps({"match_terms": terms, "per_channel": per_channel, "matches": matches}, indent=2))


def cmd_out(args):
    d, args = take_opt(args, "--dir", os.environ.get("TOPIC_RECON_OUT") or os.path.join(os.getcwd(), "topic-recon"))
    raw = " ".join(args) or "topic"
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:60] or "topic"
    d = os.path.expanduser(d)
    os.makedirs(d, exist_ok=True)
    base = f"{datetime.date.today().isoformat()}-{slug}"
    path = os.path.join(d, base + ".md")
    i = 2
    while os.path.exists(path):
        path = os.path.join(d, f"{base}-{i}.md")
        i += 1
    print(path)


COMMANDS = {"tools": cmd_tools, "channels": cmd_channels, "add": cmd_add, "search": cmd_search,
            "recent": cmd_recent, "out": cmd_out}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
