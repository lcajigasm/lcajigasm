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
    "lux": ("Rust", "A native editor built around the keyboard habits I picked up in Sublime Text.", "Live lux editor with sample Rust code", "ci", "release-macos"),
    "ownCalendar": ("Swift", "Plan a week, manage tasks and share booking pages with CalDAV and local storage.", "Weekly calendar", "mac", "preview"),
    "omega": ("Go", "Update and clean up macOS, Linux and Windows. Diagnose and retry individual failures.", "Reviewing a proposed fix", "ci", "release"),
    "ownterm": ("Rust", "Save terminal workflows and run an AI assistant locally with Ollama.", "Local model selection in ownterm", "ci", "release"),
    "m3u-player": ("Electron", "Open IPTV playlists and play HLS streams on the desktop.", "M3U Player start screen", "build-test", "release-tagged"),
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
    visual = (f'<a href="{image}"><img width="100%" src="{image}" alt="{alt}"></a>'
              if image else "<em>Awaiting the release screenshot</em>")
    return ['<td width="50%" valign="top">',
            f'<h3><a href="{dest}">{title}</a></h3>',
            visual,
            f'<p>{summary}</p>', f'<p><sub>{meta}</sub></p>', '</td>']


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
                "My Gmail Importer project. Browse and search MBOX archives from Google Takeout locally.",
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
    if name == "lux" and not image:
        version = README.parent / "assets/lux-version.txt"
        if version.exists() and version.read_text().strip() == tag:
            image = f"https://raw.githubusercontent.com/{OWNER}/{OWNER}/main/assets/lux-preview.png?v={ref}"
    links = [language, f'<a href="{repo}/releases/tag/{ref}">{html.escape(tag)}</a>', release['published_at'][:10]]
    for label, workflow in (("Tests", ci), ("Build", build), ("Capture", "profile" if name != "lux" or asset else None)):
        if workflow:
            links.append(f'<a href="{repo}/actions/workflows/{workflow}.yml">{label}</a>')
    if name == "lux" and not asset:
        links.append(f'<a href="{BASE}/{OWNER}/actions/workflows/lux-preview.yml">Capture</a>')
    return card(name, repo, image, alt, summary, " · ".join(links))


def portfolio():
    lines = ["## 📷 Apps & tools", "", "Click a screenshot to see it full size, or open a project by name.", "", "<table>"]
    for left, right in (("lux", "ownCalendar"), ("omega", "ownterm"),
                        (None, "m3u-player"), ("thunder-lightning", "thunder-theme")):
        lines.extend(["<tr>", *(project(left) if left else mailbox()), *project(right), "</tr>"])
    lines.append("</table>")
    return lines


def activity():
    query = f"author:{OWNER} user:{OWNER} is:public -repo:{OWNER}/{OWNER}"
    result = api(f"search/commits?q={quote(query)}&sort=committer-date&order=desc&per_page=30")
    if result.get("incomplete_results"):
        raise RuntimeError("Incomplete commit search")
    rows = []
    for item in result["items"]:
        repo = item["repository"]
        commit = item["commit"]
        if (repo["private"] or repo["owner"]["login"] != OWNER or repo["name"] == OWNER
                or (item.get("author") or {}).get("login") != OWNER or len(item["parents"]) > 1):
            continue
        title = " ".join(commit["message"].splitlines()[0].split())
        title = title if len(title) <= 100 else title[:97].rstrip() + "…"
        rows.append(f"{commit['committer']['date'][:10]} | [{repo['name']}]({BASE}/{repo['name']}) | "
                    f"[{escape(title)}]({BASE}/{repo['name']}/commit/{item['sha']})")
        if len(rows) == 6:
            break
    if not rows:
        raise RuntimeError("No public commits returned, keeping the previous snapshot")
    return ["## 🛠️ Recent commits", "", "Date | Repository | Change", "--- | --- | ---", *rows, "",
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
