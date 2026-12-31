"""Bring the files the live site serves into this repository, byte for byte.

  python3 tools/fetch.py <sections, separated by commas, or all>

Reads thirdhemisphere.agency only, needs no key, and stops a section whose
edition has not been republished with its topics. The listing words and
SHA256SUMS are written after, once the files have been checked.
"""
import csv, io, json, sys

from upload import DATA, FRESH, LIVE, ROOT, Stop, call

COLUMNS = {"company_page", "credit", "source_url", "licence"}


def rows(name, body):
    out = list(csv.DictReader(io.StringIO(body.decode("utf-8"), newline="")))
    if not out: raise Stop(f"{name} has no rows")
    return out


def fetch(s):
    files = {n: call("GET", f"{LIVE}/{s['slug']}/data/{s['slug']}/{n}{FRESH}") for n in DATA + ["README.md"]}
    got = {n: rows(n, files[n]) for n in DATA}
    missing = COLUMNS - set(got["results.csv"][0])
    if missing: raise Stop(f"results.csv is an older copy, without {', '.join(sorted(missing))}")
    dates = {r["updated"] for g in got.values() for r in g}
    if len(dates) != 1: raise Stop(f"the files carry different dates: {', '.join(sorted(dates))}")
    if any(not r["credit"] or not r["source_url"] for g in got.values() for r in g): raise Stop("a row has no credit or no link")
    return files, f"{len(got['results.csv'])} companies, {len(got['topics.csv'])} topics, updated {dates.pop() or 'never'}"


def main(argv):
    known = json.loads((ROOT / "tools/sites.json").read_text())
    if len(argv) != 1: raise SystemExit(__doc__)
    keys = list(known) if argv[0].strip() == "all" else [k.strip() for k in argv[0].split(",") if k.strip()]
    unknown = [k for k in keys if k not in known]
    if unknown or not keys: raise SystemExit(f"Not a section: {unknown or argv[0]}")
    done = 0
    for k in keys:
        try: files, said = fetch(known[k])
        except (Stop, KeyError, UnicodeDecodeError) as e:
            print(f"{k}: SKIPPED. {e}"); continue
        d = ROOT / known[k]["folder"]; d.mkdir(parents=True, exist_ok=True)
        for n, b in files.items(): (d / n).write_bytes(b)
        done += 1; print(f"{k}: {said}")
    return 0 if done else 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
