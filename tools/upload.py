#!/usr/bin/env python3
"""Copy each section's files to one outside data site, and prove they arrived.

    python3 tools/upload.py <site> <key|check|upload|notebook|getting-started|publish-zenodo> <sections|all>

key             reads only: the site accepts the key, and its account owns each record.
check           reads only: the local files, the live site, and the outside copy.
upload          sends what differs. On Zenodo it stops at a private draft.
notebook        puts the section's starter notebook on Kaggle, public, beside its data.
getting-started repairs the first notebook on Kaggle, which was made before the
                files had their extra columns.
publish-zenodo  publishes the Zenodo drafts that already hold these exact files.
                A published Zenodo record cannot be taken back.

Standard library only, so the tokens for Hugging Face, Dataverse, and Zenodo
are never handed to other people's code. Kaggle is reached with its own client.
No token is ever printed, put in an address, or sent to another host.

The files come from this repository: editions/<folder>/ holds the public files,
and listings/<section>/ holds the words each site shows. tools/sites.json names
the record each section already has. SHA256SUMS is what the files must be.
"""
import base64, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request, uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIVE = "https://thirdhemisphere.agency/ai-authority-index"
# The edge keeps a CSV for an hour, so a file is asked for afresh: what is copied is what the site serves now.
FRESH = f"?fresh={int(time.time())}"
DATA = ["results.csv", "topics.csv", "topics-by-engine.csv", "topics-by-source.csv", "quotable-findings.csv"]
# What each column means, for the sites people download from to study the data. A section gets it when it is next suited.
EXTRA = ["codebook.csv", "datapackage.json"]
SITES = ("kaggle", "huggingface", "dataverse", "zenodo", "aws")
ACTIONS = ("key", "check", "upload", "notebook", "getting-started", "publish-zenodo")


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
    for name in EXTRA:
        rel = f"{s['folder']}/{name}"
        if rel in want:
            out[name] = (ROOT / rel).read_bytes()
            if want[rel] != sha(out[name]): raise Stop(f"{rel} does not match SHA256SUMS")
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
    return {**meta, "licenses": [{"name": names[0]}], "keywords": meta.get("keywords") or now.get("keywords") or []}


def kaggle_differs(meta, now, refused=()):
    """The parts of the page that do not say what the listing says. A tag Kaggle doesn't know is not a difference twice."""
    out = [f for f in ("title", "subtitle", "userSpecifiedSources") if meta.get(f) and (now.get(f) or "") != meta[f]]
    if set(meta.get("keywords") or []) - set(now.get("keywords") or []) - set(refused): out.append("keywords")
    return out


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
    words = [] if s.get("new") else kaggle_differs(meta, about)
    cover = ROOT / f"listings/{key}/cover.png"
    if about: yield f"the page's licence is {[l.get('name') for l in about.get('licenses') or []]}; words that differ: {words}"
    if action == "check": return
    with tempfile.TemporaryDirectory() as d:
        for n, b in data.items(): (pathlib.Path(d) / n).write_bytes(b)
        # A new version adds its tags to the page's own, and six is Kaggle's limit. The change of words below replaces them instead.
        send = meta if s.get("new") else {k: v for k, v in meta.items() if k != "keywords"}
        (pathlib.Path(d) / "dataset-metadata.json").write_text(json.dumps(send, ensure_ascii=False), "utf-8")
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
            if cover.exists(): (pathlib.Path(d) / "dataset-cover-image.png").write_bytes(listing(key, "cover.png", want))
            kaggle_run("datasets", "metadata", s["kaggle"], "--update", "-p", d)
        now = kaggle_about(s["kaggle"]); kept = set(now.get("keywords") or [])
        refused = set(meta.get("keywords") or []) - kept if kept else ()
        if refused: yield f"tags Kaggle doesn't know, left off: {sorted(refused)}"
        left = kaggle_differs(meta, now, refused)
        yield f"the page's words are changed: {words}" if not left else f"the page still shows its old words: {left}"


def kaggle_notebook(key, s, files, want):
    """One public notebook beside the data. Kaggle runs it, and it is only called done once that run has finished."""
    token("KAGGLE_API_TOKEN")
    title = s["notebook"]; ref = s["kaggle"].split("/")[0] + "/" + title.lower().replace(" ", "-")
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / "notebook.ipynb").write_bytes(listing(key, "notebook.ipynb", want))
        (pathlib.Path(d) / "kernel-metadata.json").write_text(json.dumps({"id": ref, "title": title, "code_file": "notebook.ipynb", "language": "python", "kernel_type": "notebook",
            "is_private": "false", "enable_gpu": "false", "enable_internet": "false", "dataset_sources": [s["kaggle"]], "competition_sources": [], "kernel_sources": []}), "utf-8")
        yield kaggle_run("kernels", "push", "-p", d).strip().splitlines()[-1]
    yield from kaggle_finished(ref)


def kaggle_finished(ref):
    for _ in range(30):
        time.sleep(20)
        said = kaggle_run("kernels", "status", ref).strip().lower()
        if "complete" in said: yield f"the notebook ran to its end on Kaggle: {ref}"; return
        if "error" in said or "cancel" in said: raise Stop(f"the notebook did not finish: {said[-200:]}")
    raise Stop("Kaggle has not finished running the notebook; look again later")


# The first notebook, made in October 2026 for the ten columns the results had then.
STARTER = "jeremyliddle/getting-started-with-the-ai-authority-index"
REPAIRS = [  # what it says now, and what it should say
    ("assert list(df.columns) == list(COLUMNS), \"The file's columns differ from the README's\"",
     "assert set(COLUMNS) <= set(df.columns), \"The file is missing a column this notebook reads\""),
    ("MONEYME is a Third Hemisphere client.", "MONEYME is a former Third Hemisphere client."),
    ("The edition was published on 19 October 2026.", "The edition was published on 1 October 2026."),
]


def repaired(book):
    """The notebook with each repair made wherever the old words stand. A notebook without them is left alone."""
    for old, new in REPAIRS:
        cells = [c for c in book["cells"] if old in "".join(c["source"])]
        if not cells: raise Stop(f"not in the notebook: {old[:60]}")
        for c in cells: c["source"] = "".join(c["source"]).replace(old, new).splitlines(keepends=True)
    for c in book["cells"]:
        c["source"] = re.sub(r"(AI Authority Index|\bCRISP)(?![™\w-])", r"\1™", "".join(c["source"])).splitlines(keepends=True)
        if c["cell_type"] == "code": compile("".join(c["source"]), "getting-started", "exec"); c["outputs"] = []; c["execution_count"] = None
    return book


def kaggle_starter(key, s):
    if key != "personal-lending": raise Stop("the first notebook belongs to personal-lending")
    token("KAGGLE_API_TOKEN")
    with tempfile.TemporaryDirectory() as d:
        kaggle_run("kernels", "pull", STARTER, "-p", d, "-m")
        meta = json.loads((pathlib.Path(d) / "kernel-metadata.json").read_text("utf-8"))
        if meta["id"] != STARTER or s["kaggle"] not in meta["dataset_sources"]: raise Stop("this is not the notebook that reads this section's files")
        book = pathlib.Path(d) / meta["code_file"]
        book.write_text(json.dumps(repaired(json.loads(book.read_text("utf-8"))), ensure_ascii=False, indent=1), "utf-8")
        yield kaggle_run("kernels", "push", "-p", d).strip().splitlines()[-1]
    yield from kaggle_finished(STARTER)


# --- AWS -------------------------------------------------------------------

BUCKET = "third-hemisphere-ai-authority-index"
TYPES = {".csv": "text/csv; charset=utf-8", ".json": "application/json; charset=utf-8", ".md": "text/markdown; charset=utf-8"}


def aws(key, s, files, want, action):
    """The public bucket. It is read as anyone would read it, and written with a role that can only add these files."""
    def read(path):
        try: return call("GET", f"https://{BUCKET}.s3.amazonaws.com/{urllib.parse.quote(path)}{FRESH}")
        except Stop as e:
            if " 404:" in str(e) or " 403:" in str(e): return None
            raise
    send = {f"{s['folder']}/{n}": b for n, b in files.items() if n != "README.md"}
    send[f"{s['folder']}/README.md"] = (ROOT / s["folder"] / "README.md").read_bytes()
    todo = [p for p in send if read(p) != send[p]]
    yield f"{len(todo)} of {len(send)} files differ from the AWS copy: {[p.rsplit('/', 1)[1] for p in todo]}"
    if action == "check" or not todo: return
    if not os.environ.get("AWS_ROLE_ARN"): raise Stop("the AWS role is not set up yet: see tools/aws-upload-role.yml")
    with tempfile.TemporaryDirectory() as d:
        for p in todo:
            f = pathlib.Path(d) / "file"; f.write_bytes(send[p])
            r = subprocess.run(["aws", "s3api", "put-object", "--bucket", BUCKET, "--key", p, "--body", str(f), "--content-type", TYPES[pathlib.Path(p).suffix]], capture_output=True, text=True, timeout=120)
            if r.returncode: raise Stop(f"AWS refused {p}: {r.stderr.strip()[-200:]}")
    wrong = [p for p in send if read(p) != send[p]]
    if wrong: raise Stop(f"AWS does not serve what was sent: {wrong}")
    yield "every file read back from AWS, byte for byte"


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
    send = {**{n: files[n] for n in DATA}, "README.md": files["README.md"], **{n: files[n] for n in EXTRA[:1] if n in files}}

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
    send = {**{n: files[n] for n in DATA}, "README.md": files["README.md"], **{n: files[n] for n in EXTRA[:1] if n in files}}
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

def prove_aws():
    call("GET", f"https://{BUCKET}.s3.amazonaws.com/README.md")
    yield "the public bucket answers"
    if not os.environ.get("AWS_ROLE_ARN"): raise Stop("the AWS role is not set up yet: see tools/aws-upload-role.yml")
    r = subprocess.run(["aws", "sts", "get-caller-identity", "--query", "Arn", "--output", "text"], capture_output=True, text=True, timeout=60)
    if r.returncode: raise Stop(f"AWS refused the role: {r.stderr.strip()[-200:]}")
    yield "AWS accepts the role"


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
    if action in ("notebook", "getting-started") and site != "kaggle": raise SystemExit(f"{action} is for kaggle only")
    known = json.loads((ROOT / "tools/sites.json").read_text())
    keys = list(known) if chosen.strip() == "all" else [k.strip() for k in chosen.split(",") if k.strip()]
    unknown = [k for k in keys if k not in known]
    if unknown or not keys: raise SystemExit(f"Not a section: {unknown or chosen}")
    # Nothing permanent happens to every section at once by leaving a box as it was.
    if action == "publish-zenodo" and chosen.strip() == "all": raise SystemExit("Name the sections to publish on Zenodo.")
    if action == "key":
        try:
            for line in prove_aws() if site == "aws" else prove(site, {k: known[k] for k in keys}): print(line)
        except Stop as e: print(f"STOPPED: {e}"); return 1
        return 0
    want, failed = sums(), []
    for key in keys:
        s = known[key]
        print(f"\n{key}")
        if s.get("hold"): print(f"  HELD: {s['hold']}"); continue
        try:
            if action == "getting-started":  # it sends no data, and reads the copy Kaggle already holds
                for line in kaggle_starter(key, s): print(f"  {line}")
                continue
            files = section_files(key, s, want)
            same_as_live(s, files)
            print("  the files are the ones the live site serves")
            for line in kaggle_notebook(key, s, files, want) if action == "notebook" else globals()[site](key, s, files, want, action): print(f"  {line}")
        except Stop as e: failed.append(key); print(f"  STOPPED: {e}")
    print(f"\n{len(keys) - len(failed)} of {len(keys)} sections finished" + (f"; stopped: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
