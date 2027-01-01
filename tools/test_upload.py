"""The upload job, against a pretend Zenodo, Dataverse, and Hugging Face. python3 tools/test_upload.py"""
import base64, json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(__file__)); sys.dont_write_bytecode = True
import fetch as f
import suit
import upload as u

FILES = {**{n: n.encode() for n in u.DATA}, "README.md": b"words"}
META = {"metadata": {"title": "T", "creators": [{"name": "Liddle, Jeremy"}], "description": "new"}}
S = {"slug": "x", "market": "x", "zenodo": "1", "dataverse": "doi:1/A", "huggingface": "me/x", "note": "n"}


class Zenodo:
    """One public record (2), and a draft (3) once a new version is asked for."""
    def __init__(self): self.files, self.draft, self.meta, self.log = {}, False, {"creators": [{"name": "Liddle, Jeremy", "orcid": "0"}], "communities": [{"identifier": "c"}], "doi": "old"}, []
    def dep(self): return {"id": 3, "title": "T", "conceptrecid": "1", "submitted": False, "metadata": self.meta, "links": {"bucket": "B"}, "files": [{"id": n, "filename": n, "checksum": u.md5(b)} for n, b in self.files.items()]}
    def __call__(self, method, url, headers=None, body=None, ok=(), tries=3):
        self.log.append((method, url))
        if "?size=100" in url: return json.dumps([self.dep()] if self.draft else []).encode()
        if url.endswith("versions/latest"): return json.dumps({"id": 2, "files": [{"key": "results.csv", "checksum": "md5:old"}]}).encode()
        if url.endswith("newversion"): self.draft = True; self.files = {"results.csv": b"old"}; return json.dumps({"links": {"latest_draft": "D/3"}}).encode()
        if method == "DELETE": self.files.pop(url.rsplit("/", 1)[1]); return b""
        if url.startswith("B/"): self.files[url[2:]] = body; return b""
        if method == "PUT": self.meta = json.loads(body)["metadata"]; return b""
        if url.endswith("publish"): return json.dumps({"id": 3, "doi": "d"}).encode()
        return json.dumps(self.dep()).encode()


def run(site, action, fake, s=S, words=META):
    with mock.patch.object(u, "call", fake), mock.patch.object(u, "token", lambda n: "SECRET"), mock.patch.object(u.time, "sleep", lambda n: None), \
         mock.patch.object(u, "listing", lambda k, n, w: b"card" if n.endswith(".md") else json.dumps(words).encode()):
        return list(getattr(u, site)("x", s, FILES, {}, action))


def live(header="company,company_page,updated,credit,source_url,licence", row="A,p,2026-12-31,c,l,CC BY 4.0"):
    return lambda method, url, **k: b"words" if ".md" in url else f"{header}\r\n{row}\r\n".encode()


class T(unittest.TestCase):
    def test_a_fetch_keeps_the_live_bytes(self):
        with mock.patch.object(f, "call", live()): files, said = f.fetch(S)
        self.assertEqual(files["results.csv"], live()("GET", "results.csv"))
        self.assertEqual(set(files), set(u.DATA) | {"README.md"})
        self.assertIn("updated 2026-12-31", said)

    def test_the_all_markets_files_are_copied_whole(self):
        with mock.patch.object(f, "call", live("company,market,credit,source_url", "A,X,c,l")): files, said = f.fetch_all_markets()
        self.assertEqual(len(files), 4); self.assertIn("1 companies in 1 markets", said)

    def test_a_fetch_stops_at_an_older_copy_or_a_row_with_no_credit(self):
        for old in (live("company,updated,credit,source_url,licence", "A,2026-12-31,c,l,CC"), live(row="A,p,2026-12-31,,l,CC")):
            with mock.patch.object(f, "call", old), self.assertRaises(u.Stop): f.fetch(S)

    def test_check_only_reads(self):
        z = Zenodo(); run("zenodo", "check", z)
        self.assertEqual({m for m, _ in z.log}, {"GET"})

    def test_upload_stops_at_a_draft_and_keeps_what_the_record_says(self):
        z = Zenodo(); out = run("zenodo", "upload", z)
        self.assertIn("NOT published", out[-1])
        self.assertFalse([x for x in z.log if x[1].endswith("publish")])
        self.assertEqual(z.files, FILES)
        self.assertEqual(z.meta["creators"], [{"name": "Liddle, Jeremy", "orcid": "0"}])
        self.assertEqual(z.meta["communities"], [{"identifier": "c"}])
        self.assertNotIn("doi", z.meta)

    def test_publish_needs_a_draft_with_exactly_these_files(self):
        z = Zenodo()
        with self.assertRaises(u.Stop): run("zenodo", "publish-zenodo", z)
        run("zenodo", "upload", z); z.files["results.csv"] = b"changed"
        with self.assertRaises(u.Stop): run("zenodo", "publish-zenodo", z)
        self.assertFalse([x for x in z.log if x[1].endswith("publish")])
        z.files["results.csv"] = FILES["results.csv"]
        self.assertIn("PUBLISHED", run("zenodo", "publish-zenodo", z)[-1])

    def test_a_write_is_never_sent_twice(self):
        n = []
        with mock.patch.object(u.OPENER, "open", side_effect=lambda *a, **k: n.append(1) or (_ for _ in ()).throw(u.urllib.error.URLError("down"))):
            with self.assertRaises(u.Stop): u.call("POST", "https://a.test/x")
        self.assertEqual(len(n), 1)

    def test_a_token_does_not_follow_a_redirect_to_another_host(self):
        req = u.urllib.request.Request("https://a.test/x", headers={"Authorization": "Bearer SECRET"})
        self.assertNotIn("Authorization", u.KeepOnHost().redirect_request(req, None, 302, "", {}, "https://b.test/y").headers)
        self.assertIn("Authorization", u.KeepOnHost().redirect_request(req, None, 302, "", {}, "https://a.test/y").headers)

    def test_hugging_face_sends_only_what_differs_and_reads_it_back(self):
        repo, sent = {"results.csv": FILES["results.csv"]}, []
        def fake(method, url, headers=None, body=None, ok=(), tries=3):
            if url.endswith("whoami-v2"): return b'{"name": "me"}'
            if "/resolve/" in url:
                n = url.rsplit("/", 1)[1]
                if n not in repo: raise u.Stop("GET x answered 404: no")
                return repo[n]
            for line in body.decode().split("\n")[1:]:
                f = json.loads(line)["value"]; sent.append(f["path"]); repo[f["path"]] = base64.b64decode(f["content"])
            return b"{}"
        self.assertIn("read back", run("huggingface", "upload", fake)[-1])
        self.assertNotIn("results.csv", sent); self.assertEqual(repo["README.md"], b"card")

    def test_dataverse_publishes_only_when_every_checksum_matches(self):
        for broken in (False, True):
            st = {"files": {"results.csv": b"old"}, "state": "RELEASED"}; log = []
            def fake(method, url, headers=None, body=None, ok=(), tries=3):
                log.append(url)
                if method == "GET": return json.dumps({"data": {"versionNumber": 2, "versionState": st["state"], "files": [{"dataFile": {"id": n, "filename": n, "md5": u.md5(b)}} for n, b in st["files"].items()]}}).encode()
                if ":publish" in url: st["state"] = "RELEASED"; return b"{}"
                name = body.split(b'filename="')[1].split(b'"')[0].decode(); blob = body.split(b"octet-stream\r\n\r\n")[1].rsplit(b"\r\n--", 1)[0]
                self.assertIn(b'"tabIngest": "false"', body)
                st["files"][name] = blob + (b"!" if broken else b""); st["state"] = "DRAFT"; return b"{}"
            if broken:
                with self.assertRaises(u.Stop): run("dataverse", "upload", fake)
                self.assertFalse([x for x in log if ":publish" in x])
            else: self.assertIn("every checksum matches", run("dataverse", "upload", fake)[-1])

    def test_a_key_is_proved_by_reading_alone(self):
        for site, good, bad in (
            ("huggingface", {"whoami": {"name": "me", "orgs": [], "auth": {"accessToken": {"role": "write"}}}, "api/datasets": [{"id": "me/x"}]}, {"whoami": {"name": "other", "orgs": []}, "api/datasets": []}),
            ("dataverse", {":me": {"data": {"identifier": "@me", "email": "a@b.test"}}, "userPermissions": {"data": {"canEditDraft": True, "canPublishDataset": True}}}, {":me": {"data": {"identifier": "@me"}}, "userPermissions": {"data": {"canEditDraft": True, "canPublishDataset": False}}}),
            ("zenodo", {"depositions": [{"conceptrecid": "1"}]}, {"depositions": []}),
        ):
            for answers, fine in ((good, True), (bad, False)):
                seen = []
                def fake(method, url, headers=None, body=None, ok=(), tries=3):
                    seen.append(method); return json.dumps(next(v for k, v in answers.items() if k in url)).encode()
                with mock.patch.object(u, "call", fake), mock.patch.object(u, "token", lambda n: "SECRET"):
                    if fine:
                        out = "\n".join(u.prove(site, {"x": S}))
                        self.assertIn("1 of 1", out); self.assertNotIn("SECRET", out); self.assertNotIn("@b.test", out)
                    else:
                        with self.assertRaises(u.Stop): list(u.prove(site, {"x": S}))
                self.assertEqual(set(seen), {"GET"})
        for rows, fine in (("ref,title\nme/x,T\n", True), ("ref,title\nother/y,T\n", False)):
            with mock.patch.object(u, "kaggle_run", lambda *a: rows), mock.patch.object(u, "token", lambda n: "SECRET"):
                if fine: self.assertIn("1 of 1", list(u.prove("kaggle", {"x": {**S, "kaggle": "me/x"}}))[-1])
                else:
                    with self.assertRaises(u.Stop): list(u.prove("kaggle", {"x": {**S, "kaggle": "me/x"}}))

    def test_kaggle_keeps_the_page_licence_name_and_changes_words_only_when_they_differ(self):
        long = "Attribution 4.0 International (CC BY 4.0)"
        meta = {"title": "New", "subtitle": "Same", "licenses": [{"name": "CC-BY-4.0"}]}
        for now in ({"licenses": [{"name": long}], "keywords": ["business"]}, {"licenses": [{"name": "CC-BY-4.0"}]}):
            out = u.kaggle_words(meta, now)
            self.assertEqual(out["licenses"], now["licenses"]); self.assertEqual(out["keywords"], now.get("keywords") or [])
        for bad in ([], [{"name": "CC0-1.0"}], [{"name": long}, {"name": "other"}]):
            with self.assertRaises(u.Stop): u.kaggle_words(meta, {"licenses": bad})
        files = {n: b"x" for n in u.DATA}
        for title, updates in (("New", 0), ("Old", 1)):
            ran = []
            with mock.patch.object(u, "kaggle_run", lambda *a: ran.append(a) or ""), mock.patch.object(u, "token", lambda n: "SECRET"), \
                 mock.patch.object(u, "listing", lambda *a: json.dumps(meta).encode()), mock.patch.object(u, "kaggle_remote", lambda r: dict(files)), \
                 mock.patch.object(u, "kaggle_about", lambda r: {"title": title, "subtitle": "Same", "licenses": [{"name": long}]}), mock.patch.object(u.time, "sleep", lambda n: None):
                list(u.kaggle("x", {**S, "kaggle": "me/x", "note": "n"}, files, {}, "check")); self.assertEqual(ran, [])
                list(u.kaggle("x", {**S, "kaggle": "me/x", "note": "n"}, files, {}, "upload"))
            self.assertEqual(len([a for a in ran if "--update" in a]), updates)
        # New files are read back before the page's words change: Kaggle refuses words about a file it has not unpacked.
        order, held = [], [{}, {}, files]
        with mock.patch.object(u, "kaggle_run", lambda *a: order.append("words" if "--update" in a else "files") or ""), mock.patch.object(u, "token", lambda n: "SECRET"), \
             mock.patch.object(u, "listing", lambda *a: json.dumps(meta).encode()), mock.patch.object(u, "kaggle_remote", lambda r: order.append("read") or dict(held.pop(0))), \
             mock.patch.object(u, "kaggle_about", lambda r: {"title": "Old", "subtitle": "Same", "licenses": [{"name": long}]}), mock.patch.object(u.time, "sleep", lambda n: None):
            list(u.kaggle("x", {**S, "kaggle": "me/x", "note": "n"}, files, {}, "upload"))
        self.assertEqual(order, ["read", "files", "read", "read", "words"])

    def test_kaggle_sends_tags_and_source_once_and_forgets_a_tag_kaggle_refused(self):
        meta = {"title": "T", "subtitle": "S", "userSpecifiedSources": "from", "keywords": ["business", "made up"], "licenses": [{"name": "CC-BY-4.0"}]}
        now = {"title": "T", "subtitle": "S", "licenses": [{"name": "CC-BY-4.0"}]}
        self.assertEqual(u.kaggle_differs(meta, now), ["userSpecifiedSources", "keywords"])
        now = {**now, "userSpecifiedSources": "from", "keywords": ["business"]}
        self.assertEqual(u.kaggle_differs(meta, now), ["keywords"])
        self.assertEqual(u.kaggle_differs(meta, now, {"made up"}), [])
        self.assertEqual(u.kaggle_words(meta, now)["keywords"], ["business", "made up"])

    def test_a_notebook_is_done_only_when_kaggle_has_run_it(self):
        for end, fine in (("complete", True), ("error", False)):
            ran = []
            def fake(*a):
                ran.append(a[:2])
                if a[1] == "push":
                    m = json.load(open(os.path.join(a[3], "kernel-metadata.json"))); self.assertEqual(m["id"], "me/which-banks-do-ai-engines-name"); self.assertEqual(m["dataset_sources"], ["me/x"]); self.assertEqual(m["is_private"], "false")
                return f"status {end}"
            with mock.patch.object(u, "kaggle_run", fake), mock.patch.object(u, "token", lambda n: "SECRET"), mock.patch.object(u, "listing", lambda *a: b"{}"), mock.patch.object(u.time, "sleep", lambda n: None):
                go = lambda: list(u.kaggle_notebook("x", {"kaggle": "me/x", "notebook": "Which banks do AI engines name"}, {}, {}))
                if fine: self.assertIn("ran to its end", go()[-1])
                else:
                    with self.assertRaises(u.Stop): go()
            self.assertEqual([a for a in ran if a[1] == "push"], [("kernels", "push")])

    def test_the_first_notebook_is_repaired_or_left_alone(self):
        say = lambda kind, text: {"cell_type": kind, "source": text.splitlines(keepends=True), "outputs": ["old"], "execution_count": 3}
        book = lambda: {"cells": [say("markdown", "# The AI Authority Index™: x\nThe AI Authority Index, x. The edition was published on 19 October 2026.\nMONEYME is a Third Hemisphere client. A CRISP score, a CRISP™ score, crisp_score."),
            say("code", "x = 1\nassert list(df.columns) == list(COLUMNS), \"The file's columns differ from the README's\"\ny = 2")]}
        words, code = ["".join(c["source"]) for c in u.repaired(book())["cells"]]
        self.assertIn("former Third Hemisphere client", words); self.assertIn("on 1 October 2026", words); self.assertEqual(words.count("AI Authority Index™"), 2); self.assertIn("A CRISP™ score, a CRISP™ score, crisp_score", words); self.assertNotIn("™™", words)
        self.assertIn("set(COLUMNS) <= set(df.columns)", code); self.assertTrue(code.endswith("\ny = 2"))
        twice = book(); twice["cells"].append(say("markdown", "Cite this. MONEYME is a Third Hemisphere client."))
        self.assertNotIn("is a Third Hemisphere client", json.dumps(u.repaired(twice)))
        for other in ({"cells": []}, {"cells": book()["cells"][:1]}):
            with self.assertRaises(u.Stop): u.repaired(other)
        with self.assertRaises(SystemExit): u.main(["zenodo", "getting-started", "personal-lending"])

    def test_aws_is_read_as_the_public_reads_it_and_written_only_with_the_role(self):
        s = {"folder": "editions/supermarkets/edition-1"}; files = {n: b"1" for n in ("results.csv", "codebook.csv", "README.md")}
        held = {}
        def read(method, url, **k):
            self.assertEqual(method, "GET"); p = url.split(".com/")[1].split("?")[0]
            if p not in held: raise u.Stop("GET x answered 404: no")
            return held[p]
        def put(cmd, **k):
            held[cmd[cmd.index("--key") + 1]] = open(cmd[cmd.index("--body") + 1], "rb").read(); return mock.Mock(returncode=0)
        with mock.patch.object(u, "call", read), mock.patch.object(u.subprocess, "run", put), mock.patch.dict(os.environ, {"AWS_ROLE_ARN": ""}):
            self.assertIn("3 of 3", list(u.aws("x", s, files, {}, "check"))[0]); self.assertEqual(held, {})
            with self.assertRaises(u.Stop): list(u.aws("x", s, files, {}, "upload"))
            os.environ["AWS_ROLE_ARN"] = "arn"
            self.assertIn("read back", list(u.aws("x", s, files, {}, "upload"))[-1])
        self.assertEqual(held["editions/supermarkets/edition-1/results.csv"], b"1"); self.assertEqual(len(held), 3)

    def test_suiting_twice_changes_nothing_and_names_every_column(self):
        known = json.loads((u.ROOT / "tools/sites.json").read_text())
        for key, s in known.items():
            words = u.ROOT / "listings" / key
            if not (words / "notebook.ipynb").exists(): continue
            meta = json.loads((words / "kaggle.json").read_text("utf-8")); first = suit.rows((u.ROOT / s["folder"] / "results.csv").read_bytes())[0]
            card = (words / "huggingface.md").read_text("utf-8")
            self.assertEqual(suit.put(card, suit.load_it(s["huggingface"], first), "## Always current: the live data"), card)
            self.assertEqual(suit.codebook(meta).encode(), (u.ROOT / s["folder"] / "codebook.csv").read_bytes())
            self.assertLessEqual(len(s["notebook"]), 50)
            book = json.loads((words / "notebook.ipynb").read_text("utf-8"))
            for c in book["cells"]:
                if c["cell_type"] == "code": compile("".join(c["source"]), key, "exec"); self.assertEqual(c["outputs"], [])
            for n in u.DATA:
                described = [f["name"] for f in next(r for r in meta["resources"] if r["path"] == n)["schema"]["fields"]]
                self.assertEqual(described, list(suit.rows((u.ROOT / s["folder"] / n).read_bytes())[0]))

    def test_all_is_refused_for_the_permanent_step(self):
        with self.assertRaises(SystemExit): u.main(["zenodo", "publish-zenodo", "all"])


if __name__ == "__main__": unittest.main()
