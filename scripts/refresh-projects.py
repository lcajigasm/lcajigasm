"""Generate the public portfolio with GitHub CLI. Run from any directory."""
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
PROJECTS = {
    "lux": ("Rust", "Native code editor with split views and Sublime Text shortcuts.", "ci", "release-macos"),
    "omega": ("Go", "Update and clean up macOS, Linux and Windows. Diagnose and retry individual failures.", "ci", "release"),
    "ownCalendar": ("Swift", "Calendars, tasks and booking pages with local SQLite storage and CalDAV sync.", "mac", "preview"),
    "ownterm": ("Rust", "Terminal with saved workflows and an AI assistant that can run locally via Ollama.", "ci", "release"),
}


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def escape(value):
    return re.sub(r"([\\*_`~\[\]])", r"\\\1", html.escape(value)).replace("|", "&#124;")


def portfolio():
    lines = ["## Selected projects", "",
             "Project | What it does | Latest release | Actions",
             "--- | --- | --- | ---"]
    for name, (language, summary, ci, release) in PROJECTS.items():
        repo = f"{BASE}/{name}"
        workflows = f"{repo}/actions/workflows"
        data = api(f"repos/{OWNER}/{name}/releases/latest")
        tag = data["tag_name"]
        link = f"[{escape(tag)}]({repo}/releases/tag/{quote(tag, safe='')})"
        lines.append(f"[**{name}**]({repo})<br>{language} | {summary} | {link}<br>{data['published_at'][:10]} | "
                     f"[Tests]({workflows}/{ci}.yml) · [Build]({workflows}/{release}.yml)")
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
    return ["## Recent commits", "", "Date | Repository | Change", "--- | --- | ---", *rows, "",
            f"[More public commits](https://github.com/search?q={quote(query)}&type=commits&s=committer-date&o=desc)"]


def main():
    original = README.read_text()
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) >= original.index(END):
        raise ValueError("Invalid portfolio boundaries")
    block = "\n".join([START, *portfolio(), "", *activity(), END])
    updated = original.split(START)[0] + block + original.split(END)[1]
    if updated != original:
        README.write_text(updated)


if __name__ == "__main__":
    main()
