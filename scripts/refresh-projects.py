"""Generate the public portfolio with GitHub CLI. Run from any directory."""
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

OWNER = "lcajigasm"
BASE = f"https://github.com/{OWNER}"
README = Path(__file__).resolve().parents[1] / "README.md"
START, END = "<!-- projects:start -->", "<!-- projects:end -->"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def escape(value):
    return re.sub(r"([\\*_`~\[\]])", r"\\\1", html.escape(value)).replace("|", "&#124;")


# Only public screenshots. Never use a private repository URL in the profile.
PROJECTS = {
    "lux": ("Rust", "A native code editor that keeps the Sublime Text shortcuts I know by heart. Open a folder, split the view and jump between files from the keyboard.", "Live lux editor with sample Rust code", "ci", "release-macos"),
    "ownCalendar": ("Swift", "Plan a week, manage tasks and share booking pages with CalDAV and local storage.", "Weekly calendar", "mac", "preview"),
    "omega": ("Go", "Update and clean up macOS, Linux and Windows. Diagnose and retry individual failures.", "Reviewing a proposed fix", "ci", "release"),
    "ownterm": ("Rust", "A terminal for the commands I keep looking up. Save them as workflows, run them from the palette and use Ollama for local AI assistance.", "Local model selection in ownterm", "ci", "release"),
    "m3u-player": ("Electron", "A desktop IPTV player for M3U and M3U8 playlists. Open a file or load a playlist from a URL, then browse channels and play HLS streams.", "M3U Player start screen", "build-test", "release-tagged"),
    "thunder-lightning": ("Thunderbird", "Snooze mail, schedule replies and follow up on unanswered messages.", "Thunderbird dashboard", "ci", "release"),
    "thunder-theme": ("Thunderbird", "Read a whole conversation in a single thread with a Mimestream-inspired layout.", "Conversation in light mode", None, "build"),
}
MAILBOX = "https://mailbox-client.lcajigasm.dev/"


def public_file(url):
    return subprocess.check_output(["curl", "-fsSL", "--proto", "=https", "--max-time", "25",
                                    "--retry", "2", "--max-filesize", "12582912", url])


def preview(name, url, version, expected=None):
    target = README.parent / "assets" / "releases" / f"{name}.png"
    digest = hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else None
    if not expected or expected != f"sha256:{digest}":
        data = public_file(url)
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or not data.endswith(b"IEND\xaeB`\x82"):
            raise ValueError(f"Expected a complete PNG at {url}")
        digest = hashlib.sha256(data).hexdigest()
        if expected and expected != f"sha256:{digest}":
            raise ValueError(f"Release digest mismatch for {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return (f"https://raw.githubusercontent.com/{OWNER}/{OWNER}/main/assets/releases/"
            f"{name}.png?v={quote(version, safe='')}-{digest[:12]}")


def card(title, dest, image, alt, summary, meta):
    # GitHub strips custom CSS. Reserve space for the text next to the float.
    # If there is less than 240px, the whole description starts below it.
    visual = (f'<a href="{image}"><img align="right" width="400" src="{image}" alt="{alt}"></a>'
              f'<img src="https://raw.githubusercontent.com/{OWNER}/{OWNER}/main/assets/column.svg" '
              'width="240" height="1" alt="">'
              if image else "<em>Awaiting the release screenshot</em>")
    return [visual, "", f"### [{title}]({dest})", "", summary, "", meta, "", '<br clear="both">', ""]


def mailbox():
    page = public_file(MAILBOX).decode()
    match = re.search(r'href="downloads/Mailbox-Client-([0-9.]+)\.dmg"', page)
    version = match[1] if match else ""
    try:
        image = preview("mailbox", MAILBOX + "images/profile.png", version)
    except (subprocess.CalledProcessError, ValueError):
        image = None
    label = f"Mac v{version} · " if version else ""
    return card("Mailbox Client", MAILBOX, image, "Mailbox Client inbox",
                "I built Gmail Importer to read old mail offline. Mailbox Client lets you search MBOX archives from Google Takeout on your own device.",
                f'{label}<a href="{MAILBOX}">Downloads</a> · <a href="{MAILBOX}privacy.html">Privacy</a>')


def project(name):
    language, summary, alt, ci, build = PROJECTS[name]
    repo = f"{BASE}/{name}"
    release = api(f"repos/{OWNER}/{name}/releases/latest")
    tag = release["tag_name"]
    ref = quote(tag, safe="")
    filename = "profile-week.png" if name == "ownCalendar" else "profile.png"
    asset = next((a for a in release["assets"] if a["name"] == filename
                  and a["state"] == "uploaded" and a["size"] > 0), None)
    image = preview(name, asset["browser_download_url"], tag, asset.get("digest")) if asset else None
    links = [language, f'<a href="{repo}/releases/tag/{ref}">{html.escape(tag)}</a>', release['published_at'][:10]]
    for label, workflow in (("Tests", ci), ("Build", build), ("Capture", "profile")):
        if workflow:
            links.append(f'<a href="{repo}/actions/workflows/{workflow}.yml">{label}</a>')
    meta = " · ".join(links[:3]) + "<br>\n" + " · ".join(links[3:])
    return card(name, repo, image, alt, summary, meta)


def portfolio():
    lines = ["## 📷 Selected projects", ""]
    for name in ("lux", "ownCalendar", "omega", "ownterm", None, "m3u-player",
                 "thunder-lightning", "thunder-theme"):
        if name != "lux":
            lines.extend(["---", ""])
        lines.extend(project(name) if name else mailbox())
    return lines


def activity():
    query = f"author:{OWNER} user:{OWNER} is:public -repo:{OWNER}/{OWNER}"
    result = api(f"search/commits?q={quote(query)}&sort=committer-date&order=desc&per_page=30")
    if result.get("incomplete_results"):
        raise RuntimeError("Incomplete commit search")
    changes = {}
    for item in result["items"]:
        repo = item["repository"]
        commit = item["commit"]
        if (repo["private"] or repo["owner"]["login"] != OWNER or repo["name"] == OWNER
                or (item.get("author") or {}).get("login") != OWNER or len(item["parents"]) > 1):
            continue
        title = " ".join(commit["message"].splitlines()[0].split())
        title = title if len(title) <= 100 else title[:97].rstrip() + "…"
        date = commit["committer"]["date"][:10]
        url = f"{BASE}/{repo['name']}/commit/{item['sha']}"
        changes.setdefault((date, title), {}).setdefault(repo["name"], url)
    rows = []
    for (date, title), commits in list(changes.items())[:6]:
        links = " · ".join(f"[{escape(repo)}]({url})" for repo, url in commits.items())
        date = date.replace("-", "‑")
        rows.append(f"- {escape(title)}<br>\n  {links} · {date}")
    if not rows:
        raise RuntimeError("No public commits returned, keeping the previous snapshot")
    return ["## 🛠️ Recent commits", "", *rows, "",
            f"[More public commits](https://github.com/search?q={quote(query)}&type=commits&s=committer-date&o=desc)"]


def directory():
    groups = {}
    page = 1
    while True:
        repos = api(f"users/{OWNER}/repos?per_page=100&page={page}&sort=full_name")
        for repo in repos:
            name = repo["name"]
            if repo["private"] or repo["fork"] or name in (OWNER, "test"):
                continue
            groups.setdefault(repo["language"] or "Other", []).append(f"[{escape(name)}]({BASE}/{name})")
        if len(repos) < 100:
            break
        page += 1
    count = sum(map(len, groups.values()))
    lines = ["<details>", f"<summary>Browse {count} public projects by language</summary>", ""]
    for language, links in sorted(groups.items()):
        lines.extend([f"**{language}** · " + " · ".join(links), ""])
    return [*lines, "</details>"]


def main():
    original = README.read_text()
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) >= original.index(END):
        raise ValueError("Invalid portfolio boundaries")
    block = "\n".join([START, *portfolio(), "", *directory(), "", *activity(), END])
    updated = original.split(START)[0] + block + original.split(END)[1]
    if updated != original:
        README.write_text(updated)


if __name__ == "__main__":
    main()
