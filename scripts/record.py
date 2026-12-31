#!/usr/bin/env python3
"""Build the public record from its sources and write it into docs/.

  python3 scripts/record.py PULLS.json            write docs/record.json and the rows in docs/index.html
  python3 scripts/record.py PULLS.json --check    write nothing, exit 1 if the page is out of date
  python3 scripts/record.py PULLS.json --links    also open every link

PULLS.json holds the outside pull requests as GitHub returned them. record/entries.json is kept by hand.
An accepted entry must open on a page this account does not control. A replay is a test anybody can rerun;
it is listed but not counted as accepted.
"""
import html, json, re, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JUDGES = ("code4rena.com/", "audits.sherlock.xyz/", "cantina.xyz/", "codehawks.cyfrin.io/",
          "github.com/Frankcastleauditor/")
PROOFS = "https://github.com/Yonkoo11/quorum/blob/main/prove/proofs/"
STATES = {"merged": "accepted", "open": "waiting", "closed": "refused"}


def pull_entry(key, pull):
    """One GitHub pull request as a record entry; raises if it is not somebody else's repo."""
    repo, number = key.split("#")
    if pull["state"] not in STATES:
        raise ValueError(f"{key}: unknown state {pull['state']!r}")
    if repo.lower().startswith("yonkoo11/"):
        raise ValueError(f"{key}: own repository, nobody else agreed")
    if pull["url"] != f"https://github.com/{repo}/pull/{number}":
        raise ValueError(f"{key}: link does not match")
    if pull["state"] == "merged" and not re.match(r"2\d{3}-\d\d-\d\d", pull["closed"]):
        raise ValueError(f"{key}: merged without a date")
    what = re.sub(r"^[a-z-]+(\([^)]*\))?!?: ", "", pull["title"]).replace("`", "")
    date = pull["opened"] if pull["state"] == "open" else pull["closed"]
    return {"kind": "pull", "state": STATES[pull["state"]], "what": what[0].upper() + what[1:],
            "where": repo, "url": pull["url"], "date": date, "count": 1}


def check_entry(entry):
    """Admission rule for the entries kept by hand."""
    url = entry.get("url", "")
    if entry["kind"] == "finding":
        if not any(url.startswith("https://" + judge) for judge in JUDGES):
            raise ValueError(f"{entry['where']}: a finding needs the judge's page, got {url!r}")
    elif entry["kind"] == "replay" and not (ROOT / "prove/proofs" / url.removeprefix(PROOFS)).is_file():
        raise ValueError(f"{entry['where']}: no exploit test at {url!r}")
    elif entry["kind"] == "fixed" and (not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+", url)
                                       or url.lower().startswith("https://github.com/yonkoo11/")):
        raise ValueError(f"{entry['where']}: a fixed report needs the issue in somebody else's repo, got {url!r}")
    if entry["count"] < 1:
        raise ValueError(f"{entry['where']}: count must be at least 1")
    return entry


def build(pulls, kept):
    """All entries plus the totals, from the pull requests and the hand-kept file."""
    entries = [pull_entry(key, pull) for key, pull in pulls.items()]
    for name, kind, state in (("findings", "finding", "accepted"), ("fixed", "fixed", "accepted"),
                              ("replays", "replay", "replayed"),
                              ("waiting", "report", "waiting"), ("refused", "report", "refused")):
        entries += [check_entry({"count": 1, **e, "kind": kind, "state": state}) for e in kept[name]]
    total = lambda **want: sum(e["count"] for e in entries if all(e[k] == v for k, v in want.items()))
    totals = {s: total(state=s) for s in ("accepted", "waiting", "refused")}
    totals |= {"merged": total(kind="pull", state="accepted"), "findings": total(kind="finding"), "fixed": total(kind="fixed"),
               "replays": total(kind="replay")}
    return {"read": kept["read"], "totals": totals, "entries": entries}


def row(entry, show_where=True):
    """One line of the record as HTML."""
    esc = html.escape
    what = esc(entry["what"])
    if entry.get("url"):
        what = f'<a href="{esc(entry["url"])}">{what}</a>'
    who = entry["where"] + (f', {entry["judge"]}' if "judge" in entry else "")
    side = entry.get("side") or entry.get("severity") or entry.get("result") or entry.get("date") or f'{entry["count"]} report{"s" * (entry["count"] > 1)}'
    if entry["count"] > 1 and "severity" in entry:
        side = f'{entry["count"]} {entry["severity"]}'
    where = f'<span class="who">{esc(who)}</span>' if show_where else ""
    return f'<li><span class="what">{what}</span>{where}<span class="side">{esc(side)}</span></li>'


def by_project(entries):
    """Merged work, one block per project, the project with most first."""
    groups = {}
    for entry in entries:
        groups.setdefault(entry["where"], []).append(entry)
    blocks = []
    for repo, group in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0].lower())):
        rows = "".join(row(e, False) for e in sorted(group, key=lambda e: e["date"], reverse=True))
        blocks.append(f'<details><summary><span class="what">{html.escape(repo)}</span>'
                      f'<span class="side">{len(group)} merged</span></summary><ul>{rows}</ul></details>')
    return "\n".join(blocks)


def fill(page, record):
    """Put the rows and totals between their markers in the page."""
    pick = lambda **want: [e for e in record["entries"] if all(e[k] == v for k, v in want.items())]
    rows = lambda entries: "\n".join(row(e) for e in entries)
    newest = lambda entries: sorted(entries, key=lambda e: e.get("date", ""), reverse=True)
    parts = {"findings": rows(pick(kind="finding")), "fixed": rows(pick(kind="fixed")),
             "replays": rows(pick(kind="replay")),
             "merged": by_project(pick(kind="pull", state="accepted")),
             "waiting": rows(pick(kind="report", state="waiting") + newest(pick(kind="pull", state="waiting"))),
             "refused": rows(pick(kind="report", state="refused") + newest(pick(kind="pull", state="refused")))}
    parts |= {f"n-{name}": str(n) for name, n in record["totals"].items()} | {"read": record["read"]}
    for name, text in parts.items():
        page, hits = re.subn(rf"(<!--{name}-->).*?(<!--/{name}-->)", lambda m: m[1] + text + m[2], page, flags=re.S)
        if not hits:
            raise ValueError(f"page has no place for {name}")
    for drawing in sorted((ROOT / "record/drawings").glob("*.svg")):
        page = re.sub(rf"(<!--draw-{drawing.stem}-->).*?(<!--/draw-{drawing.stem}-->)",
                      lambda m: m[1] + drawing.read_text().strip() + m[2], page, flags=re.S)
    return page


def dead_links(record):
    """Links that do not open. A site that refuses scripts is named, not passed."""
    bad = []
    for url in sorted({e["url"].split("#")[0] for e in record["entries"] if e.get("url")}):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 record-check"})
            urllib.request.urlopen(request, timeout=25).close()
        except (urllib.error.URLError, TimeoutError) as error:
            bad.append(f"{url}: {error}")
    return bad


def main(argv):
    record = build(json.loads(Path(argv[0]).read_text()), json.loads((ROOT / "record/entries.json").read_text()))
    page = ROOT / "docs/index.html"
    data = ROOT / "docs/record.json"
    new_page, new_data = fill(page.read_text(), record), json.dumps(record, indent=1, ensure_ascii=False) + "\n"
    print(record["totals"])
    if "--links" in argv:
        bad = dead_links(record)
        print("\n".join(bad) or "every link opens")
        if bad:
            return 1
    if "--check" in argv:
        return int(page.read_text() != new_page or not data.exists() or data.read_text() != new_data)
    page.write_text(new_page)
    data.write_text(new_data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
