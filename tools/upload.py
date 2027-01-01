#!/usr/bin/env python3
"""Copy each section's files to one outside data site, and prove they arrived.

    python3 tools/upload.py <site> <key|check|upload|publish-zenodo> <sections|all>

key             reads only: the site accepts the key, and its account owns each record.
check           reads only: the local files, the live site, and the outside copy.
upload          sends what differs. On Zenodo it stops at a private draft.
publish-zenodo  publishes the Zenodo drafts that already hold these exact files.
                A published Zenodo record cannot be taken back.

Standard library only, so the tokens for Hugging Face, Dataverse, and Zenodo
are never handed to other people's code. Kaggle is reached with its own client.
No token is ever printed, put in an address, or sent to another host.

The files come from this repository: editions/<folder>/ holds the public files,
and listings/<section>/ holds the words each site shows. tools/sites.json names
the record each section already has. SHA256SUMS is what the files must be.
"""
import base64, hashlib, json, os, pathlib, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request, uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIVE = "https://thirdhemisphere.agency/ai-authority-index"
# The edge keeps a CSV for an hour, so a file is asked for afresh: what is copied is what the site serves now.
FRESH = f"?fresh={int(time.time())}"
DATA = ["results.csv", "topics.csv", "topics-by-engine.csv", "topics-by-source.csv", "quotable-findings.csv"]
SITES = ("kaggle", "huggingface", "dataverse", "zenodo")
ACTIONS = ("key", "check", "upload", "publish-zenodo")


class Stop(Exception):
    """Something is not as expected. Nothing more is sent for this section."""


def sha(b): return hashlib.sha256(b).hexdigest()
def md5(b): return hashlib.md5(b).hexdigest()


class KeepOnHost(urllib.request.HTTPRedirectHandler):
    """A redirect to another host is followed without the token."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new and urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            for h in ("Authorization", "X-dataverse-key"):
                new.headers.pop(h, None); new.unredirected_hdrs.pop(h, None)
        return new


OPENER = urllib.request.build_opener(KeepOnHost)


def call(method, url, headers=None, body=None, ok=(200, 201, 202, 204), tries=3):
    """One request. Reads are tried again; a write is sent once, so nothing is made twice."""
    for n in range(tries if method == "GET" else 1):
        req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": "ai-authority-index-data", **(headers or {})})
        try:
            with OPENER.open(req, timeout=60) as r:
                code, out = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, out = e.code, e.read()
        except urllib.error.URLError as e:
            code, out = 0, str(e.reason).encode()
        if code in ok: return out
        if method == "GET" and (code == 0 or code == 429 or code >= 500) and n < tries - 1:
            time.sleep(5 * (n + 1)); continue
        raise Stop(f"{method} {urllib.parse.urlsplit(url).path} answered {code}: {out[:300].decode('utf-8', 'replace')}")


def get_json(url, headers=None): return json.loads(call("GET", url, headers) or b"null")


def token(name):
    t = os.environ.get(name, "").strip()
    if not t: raise SystemExit(f"The secret {name} is not set on this repository.")
    return t


# --- the files -------------------------------------------------------------

def sums():
    out = {}
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        if line.strip():
            h, p = line.split("  ", 1); out[p] = h
    return out


def section_files(key, s, want):
    """The section's public files and listing words, each matching SHA256SUMS."""
    out = {}
    for name in DATA + ["README.md"]:
        rel = f"{s['folder']}/{name}" if name in DATA else f"listings/{key}/README.md"
        p = ROOT / rel
        if not p.exists(): raise Stop(f"{rel} is missing")
        b = p.read_bytes()
        if want.get(rel) != sha(b): raise Stop(f"{rel} does not match SHA256SUMS")
        out[name] = b
    return out


def listing(key, name, want):
    rel = f"listings/{key}/{name}"; b = (ROOT / rel).read_bytes()
    if want.get(rel) != sha(b): raise Stop(f"{rel} does not match SHA256SUMS")
    return b


def same_as_live(s, files):
    """Every data file is the one the live edition page serves, byte for byte."""
    for name in DATA:
        live = call("GET", f"{LIVE}/{s['slug']}/data/{s['slug']}/{name}{FRESH}")
        if live != files[name]: raise Stop(f"{name} is not the file the live site serves")


# --- Kaggle ----------------------------------------------------------------

def kaggle_run(*args):
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True, timeout=300)
    if r.returncode: raise Stop(f"kaggle {' '.join(args[:2])} failed: {(r.stderr or r.stdout)[-300:]}")
    return r.stdout


def kaggle_remote(ref):
    with tempfile.TemporaryDirectory() as d:
        kaggle_run("datasets", "download", ref, "-p", d, "--unzip", "-q")
        return {str(p.relative_to(d)): p.read_bytes() for p in pathlib.Path(d).rglob("*") if p.is_file()}


def kaggle_about(ref):
    """What the Kaggle page says about itself now: its title, subtitle, licence, and tags."""
    with tempfile.TemporaryDirectory() as d:
        kaggle_run("datasets", "metadata", ref, "-p", d)
        m = json.loads((pathlib.Path(d) / "dataset-metadata.json").read_text("utf-8"))
        if isinstance(m, str): m = json.loads(m)
        return m.get("info") or m


def kaggle_words(meta, now):
    """The listing's words with Kaggle's own name for the licence it already shows.
    A change of words refuses the short name that a new version accepts."""
    names = [l.get("name", "") for l in now.get("licenses") or []]
    if len(names) != 1 or not ("CC BY 4.0" in names[0] or names[0] == "CC-BY-4.0"):
        raise Stop(f"the Kaggle page shows the licence {names}, not CC BY 4.0")
    return {**meta, "licenses": [{"name": names[0]}], "keywords": now.get("keywords") or []}


def kaggle(key, s, files, want, action):
    token("KAGGLE_API_TOKEN")
    meta = json.loads(listing(key, "kaggle.json", want)); meta["id"] = s["kaggle"]; meta["isPrivate"] = False
    have = {} if s.get("new") else kaggle_remote(s["kaggle"])
    data = {n: files[n] for n in DATA}
    todo = [n for n in data if have.get(n) != data[n]]
    yield f"{len(todo)} of {len(data)} files differ from the Kaggle copy; it holds {sorted(have) or 'nothing yet'}"
    extra = sorted(set(have) - set(data))
    if extra: yield f"files only on Kaggle, which a new version would leave out: {extra}"
    about = {} if s.get("new") else kaggle_about(s["kaggle"])
    words = [f for f in ("title", "subtitle") if not s.get("new") and about.get(f) != meta[f]]
    if about: yield f"the page's licence is {[l.get('name') for l in about.get('licenses') or []]}; words that differ: {words}"
    if action == "check": return
    with tempfile.TemporaryDirectory() as d:
        for n, b in data.items(): (pathlib.Path(d) / n).write_bytes(b)
        (pathlib.Path(d) / "dataset-metadata.json").write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
        if s.get("new"): kaggle_run("datasets", "create", "-p", d, "--public")
        elif todo: kaggle_run("datasets", "version", "-p", d, "-m", s["note"])
    for n in range(12):
        time.sleep(15)
        try: now = kaggle_remote(s["kaggle"])
        except Stop: continue
        if all(now.get(k) == v for k, v in data.items()): break
    else: raise Stop("Kaggle does not yet serve the files that were sent; run check again later")
    yield "every file read back from Kaggle, byte for byte"
    # Kaggle takes a while to unpack a new version, and refuses words about a file it has not unpacked.
    if words:
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "dataset-metadata.json").write_text(json.dumps(kaggle_words(meta, about), ensure_ascii=False), "utf-8")
            kaggle_run("datasets", "metadata", s["kaggle"], "--update", "-p", d)
        now = kaggle_about(s["kaggle"]); left = [f for f in words if now.get(f) != meta[f]]
        yield f"the page's words are changed: {words}" if not left else f"the page still shows its old words: {left}"


# --- Hugging Face ----------------------------------------------------------

HF = "https://huggingface.co"


def huggingface(key, s, files, want, action):
    h = {"Authorization": f"Bearer {token('HF_TOKEN')}"}
    repo = s["huggingface"]; owner, name = repo.split("/")
    who = get_json(f"{HF}/api/whoami-v2", h)
    if owner != who.get("name") and owner not in [o.get("name") for o in who.get("orgs", [])]:
        raise Stop(f"the token belongs to {who.get('name')}, not {owner}")
    send = {**{n: files[n] for n in DATA}, "README.md": listing(key, "huggingface.md", want)}

    def read(n):
        try: return call("GET", f"{HF}/datasets/{repo}/resolve/main/{n}")
        except Stop as e:
            if " 404:" in str(e) or " 401:" in str(e): return None
            raise
    todo = [n for n in send if read(n) != send[n]]
    yield f"{len(todo)} of {len(send)} files differ from the Hugging Face copy: {todo}"
    if action == "check" or not todo: return
    if s.get("new"):
        body = {"type": "dataset", "name": name, "private": False}
        if owner != who.get("name"): body["organization"] = owner
        call("POST", f"{HF}/api/repos/create", {**h, "Content-Type": "application/json"}, json.dumps(body).encode(), ok=(200, 201, 409))
    lines = [{"key": "header", "value": {"summary": s["note"]}}]
    lines += [{"key": "file", "value": {"path": n, "encoding": "base64", "content": base64.b64encode(send[n]).decode()}} for n in todo]
    call("POST", f"{HF}/api/datasets/{repo}/commit/main", {**h, "Content-Type": "application/x-ndjson"}, "\n".join(map(json.dumps, lines)).encode())
    time.sleep(3)
    wrong = [n for n in send if read(n) != send[n]]
    if wrong: raise Stop(f"Hugging Face does not serve what was sent: {wrong}")
    yield "every file read back from Hugging Face, byte for byte"


# --- Harvard Dataverse -----------------------------------------------------

DV = "https://dataverse.harvard.edu/api"


def multipart(name, blob, json_data):
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="jsonData"\r\n\r\n{json.dumps(json_data)}\r\n'.encode(),
             f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(), blob, f"\r\n--{b}--\r\n".encode()]
    return f"multipart/form-data; boundary={b}", b"".join(parts)


def dataverse(key, s, files, want, action):
    h = {"X-Dataverse-key": token("DATAVERSE_API_TOKEN")}
    if s.get("new") and not s.get("dataverse"):
        yield "no Dataverse dataset yet; one would be made from listings/dataverse.json"
        if action == "check": return
        made = json.loads(call("POST", f"{DV}/dataverses/thirdhemisphere/datasets", {**h, "Content-Type": "application/json"}, listing(key, "dataverse.json", want)))
        s = {**s, "dataverse": made["data"]["persistentId"]}
        yield f"made a draft dataset, {s['dataverse']}: add it to tools/sites.json before running again"
    pid = "persistentId=" + urllib.parse.quote(s["dataverse"], safe="")
    send = {**{n: files[n] for n in DATA}, "README.md": files["README.md"]}

    def state(version=":latest"):
        v = get_json(f"{DV}/datasets/:persistentId/versions/{version}?{pid}", h)["data"]
        return v, {f["dataFile"].get("originalFileName") or f["dataFile"]["filename"]: f["dataFile"] for f in v.get("files", [])}
    v, have = state()
    differs = lambda n: n not in have or have[n].get("md5") != md5(send[n])
    todo = [n for n in send if differs(n)]
    yield f"version {v.get('versionNumber', 'draft')} ({v.get('versionState')}); {len(todo)} of {len(send)} files differ: {todo}"
    about = [d["dsDescriptionValue"]["value"] for f in v.get("metadataBlocks", {}).get("citation", {}).get("fields", []) if f["typeName"] == "dsDescription" for d in f["value"]]
    if about: yield "its description begins: " + about[0][:400].replace("\n", " ")
    if action == "check": return
    for n in todo:
        ctype, body = multipart(n, send[n], {"tabIngest": "false", "forceReplace": True} if n in have else {"tabIngest": "false"})
        url = f"{DV}/files/{have[n]['id']}/replace" if n in have else f"{DV}/datasets/:persistentId/add?{pid}"
        call("POST", url, {**h, "Content-Type": ctype}, body)
        time.sleep(2)
    fields = json.loads(listing(key, "dataverse-fields.json", want)) if f"listings/{key}/dataverse-fields.json" in want else {}
    if todo and fields.get("fields"):
        call("PUT", f"{DV}/datasets/:persistentId/editMetadata?{pid}&replace=true", {**h, "Content-Type": "application/json"}, json.dumps(fields).encode())
    v, have = state()
    wrong = [n for n in send if differs(n)]
    if wrong: raise Stop(f"the draft does not hold what was sent, so it was not published: {wrong}")
    if v.get("versionState") == "DRAFT":
        call("POST", f"{DV}/datasets/:persistentId/actions/:publish?{pid}&type=major", h, b"")
        for _ in range(20):
            time.sleep(6)
            v, have = state()
            if v.get("versionState") == "RELEASED": break
        else: raise Stop("published, but Dataverse has not finished; run check again later")
    if [n for n in send if differs(n)]: raise Stop("the published version does not hold what was sent")
    yield f"version {v.get('versionNumber')} is public, and every checksum matches"


# --- Zenodo ----------------------------------------------------------------

ZN = "https://zenodo.org/api"


def zenodo(key, s, files, want, action):
    h = {"Authorization": f"Bearer {token('ZENODO_TOKEN')}"}
    hj = {**h, "Content-Type": "application/json"}
    send = {**{n: files[n] for n in DATA}, "README.md": files["README.md"]}
    meta = json.loads(listing(key, "zenodo.json", want))["metadata"]
    ours = [d for d in get_json(f"{ZN}/deposit/depositions?size=100&all_versions=false", h) if (d.get("title") or "").strip() == meta["title"] or str(d.get("conceptrecid")) == s.get("zenodo", "-")]
    drafts = [d for d in ours if not d.get("submitted")]
    held = lambda d: {f["filename"]: f["checksum"].replace("md5:", "") for f in d.get("files", [])}
    exact = lambda d: held(d) == {n: md5(b) for n, b in send.items()}
    if s.get("zenodo"):
        latest = get_json(f"{ZN}/records/{s['zenodo']}/versions/latest", h)
        now = {f["key"]: f["checksum"].replace("md5:", "") for f in latest.get("files", [])}
        if now == {n: md5(b) for n, b in send.items()}:
            yield f"the public record {latest['id']} already holds these exact files"; return
        yield f"the public record is {latest['id']} with {sorted(now)}; {len(drafts)} draft(s) open"
    else:
        latest = None; yield f"no public record yet; {len(drafts)} draft(s) open"
    if action == "check": return
    if len(drafts) > 1: raise Stop("more than one draft is open for this section; a person should look at Zenodo first")

    if action == "publish-zenodo":
        if not drafts: raise Stop("there is no draft to publish; run upload first")
        d = get_json(f"{ZN}/deposit/depositions/{drafts[0]['id']}", h)
        if not exact(d): raise Stop("the draft does not hold exactly these files, so it was not published")
        if d["metadata"].get("title") != meta["title"]: raise Stop("the draft's title is not this section's")
        out = json.loads(call("POST", f"{ZN}/deposit/depositions/{d['id']}/actions/publish", h, b""))
        yield f"PUBLISHED, permanent: record {out.get('id')}, DOI {out.get('doi')}, concept {out.get('conceptdoi') or out.get('conceptrecid')}"; return

    if drafts: d = get_json(f"{ZN}/deposit/depositions/{drafts[0]['id']}", h)
    elif latest:
        out = json.loads(call("POST", f"{ZN}/deposit/depositions/{latest['id']}/actions/newversion", h, b""))
        d = get_json(out["links"]["latest_draft"], h)
    else: d = json.loads(call("POST", f"{ZN}/deposit/depositions", hj, b"{}"))
    if d.get("submitted"): raise Stop("Zenodo answered with a published record, not a draft")
    # The new version keeps what the record already says and our file doesn't, such as its community and Jeremy's ORCID iD.
    kept = {k: v for k, v in d.get("metadata", {}).items() if k not in ("doi", "prereserve_doi")}
    ids = {c.get("name"): c for c in kept.get("creators", [])}
    words = {**kept, **meta, "creators": [{**{k: v for k, v in ids.get(c["name"], {}).items() if v}, **c} for c in meta["creators"]]}
    if not s.get("zenodo"): words.setdefault("communities", [{"identifier": "thirdhemisphere"}])
    for f in d.get("files", []): call("DELETE", f"{ZN}/deposit/depositions/{d['id']}/files/{f['id']}", h)
    for n, b in send.items(): call("PUT", f"{d['links']['bucket']}/{urllib.parse.quote(n)}", {**h, "Content-Type": "application/octet-stream"}, b)
    call("PUT", f"{ZN}/deposit/depositions/{d['id']}", hj, json.dumps({"metadata": words}, ensure_ascii=False).encode())
    d = get_json(f"{ZN}/deposit/depositions/{d['id']}", h)
    if not exact(d): raise Stop("the draft does not hold what was sent")
    yield f"draft {d['id']} holds every file with a matching checksum. NOT published."


# --- the key ---------------------------------------------------------------

def prove(site, known):
    """The site accepts the key, and its account may change every record the files belong to. Reads only, and prints no key and no address."""
    held = {k: s for k, s in known.items() if s.get(site) and not s.get("new")}
    if site == "huggingface":
        h = {"Authorization": f"Bearer {token('HF_TOKEN')}"}
        who = get_json(f"{HF}/api/whoami-v2", h); access = (who.get("auth") or {}).get("accessToken") or {}
        yield f"accepted, for the account {who.get('name')}, with {access.get('role') or 'unknown'} access"
        mine = {who.get("name"), *(o.get("name") for o in who.get("orgs", []))}
        wrong = [k for k, s in known.items() if s.get(site) and s[site].split("/")[0] not in mine]
        there = {d["id"] for d in get_json(f"{HF}/api/datasets?author={urllib.parse.quote(who.get('name') or '')}&limit=500", h)}
        wrong += [k for k, s in held.items() if s[site] not in there and k not in wrong]
    elif site == "kaggle":
        token("KAGGLE_API_TOKEN"); there = set()
        for page in range(1, 11):
            rows = [r.split(",")[0] for r in kaggle_run("datasets", "list", "--mine", "--csv", "-p", str(page)).splitlines()[1:] if "/" in r.split(",")[0]]
            if not set(rows) - there: break
            there |= set(rows)
        yield f"accepted, for the account {', '.join(sorted({r.split('/')[0] for r in there})) or 'unknown'}, which has {len(there)} datasets"
        wrong = [k for k, s in held.items() if s[site] not in there]
    elif site == "dataverse":
        h = {"X-Dataverse-key": token("DATAVERSE_API_TOKEN")}
        who = get_json(f"{DV}/users/:me", h)["data"]
        yield f"accepted, for the account {who.get('identifier') or 'unknown'}"
        may = lambda s: get_json(f"{DV}/datasets/:persistentId/userPermissions?persistentId={urllib.parse.quote(s['dataverse'], safe='')}", h)["data"]
        wrong = [k for k, s in held.items() if not all(may(s).get(p) for p in ("canEditDraft", "canPublishDataset"))]
    else:
        ours = {str(d.get("conceptrecid")) for d in get_json(f"{ZN}/deposit/depositions?size=100&all_versions=false", {"Authorization": f"Bearer {token('ZENODO_TOKEN')}"})}
        yield f"accepted, for an account with {len(ours)} records"
        wrong = [k for k, s in held.items() if str(s[site]) not in ours]
    yield f"{len(held) - len(set(held) & set(wrong))} of {len(held)} existing records are this account's to change"
    if wrong: raise Stop(f"not this account's: {', '.join(wrong)}")


# --- the run ---------------------------------------------------------------

def main(argv):
    if len(argv) != 3 or argv[0] not in SITES or argv[1] not in ACTIONS: raise SystemExit(__doc__)
    site, action, chosen = argv
    if action == "publish-zenodo" and site != "zenodo": raise SystemExit("publish-zenodo is for zenodo only")
    known = json.loads((ROOT / "tools/sites.json").read_text())
    keys = list(known) if chosen.strip() == "all" else [k.strip() for k in chosen.split(",") if k.strip()]
    unknown = [k for k in keys if k not in known]
    if unknown or not keys: raise SystemExit(f"Not a section: {unknown or chosen}")
    # Nothing permanent happens to every section at once by leaving a box as it was.
    if action == "publish-zenodo" and chosen.strip() == "all": raise SystemExit("Name the sections to publish on Zenodo.")
    if action == "key":
        try:
            for line in prove(site, {k: known[k] for k in keys}): print(line)
        except Stop as e: print(f"STOPPED: {e}"); return 1
        return 0
    want, failed = sums(), []
    for key in keys:
        s = known[key]
        print(f"\n{key}")
        if s.get("hold"): print(f"  HELD: {s['hold']}"); continue
        try:
            files = section_files(key, s, want)
            same_as_live(s, files)
            print("  the files are the ones the live site serves")
            for line in globals()[site](key, s, files, want, action): print(f"  {line}")
        except Stop as e: failed.append(key); print(f"  STOPPED: {e}")
    print(f"\n{len(keys) - len(failed)} of {len(keys)} sections finished" + (f"; stopped: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
