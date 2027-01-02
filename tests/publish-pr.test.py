"""Exercise the publisher CLI with disposable Git repos and simulated GitHub."""

import datetime
import http.server
import json
import pathlib
import subprocess
import tempfile
import threading
import unittest
import urllib.parse


SOURCE = pathlib.Path(__file__).resolve().parents[1] / "hosts/yepengfan/files/bin/publish-pr"
REPO = "yepengfan/dotfiles"
ROUTE = "/repos/" + REPO
PR = ROUTE + "/pulls/6"
PR_URL = "https://github.com/" + REPO + "/pull/6"
ROOT_ID = 4923284465
ROOT = f"{ROUTE}/pulls/comments/{ROOT_ID}"
REPLIES = f"{PR}/comments/{ROOT_ID}/replies"
BODY = "Fixed in abc123. Verified with the CLI tests."
BOT = {"login": "yepengfan[bot]", "id": 355973379}
PUBLISH_SCOPE = {"contents": "write", "metadata": "read", "pull_requests": "write"}
PUSH_WORKFLOW_SCOPE = {"contents": "write", "metadata": "read", "workflows": "write"}
METADATA_SCOPE = {"metadata": "read", "pull_requests": "write"}
READY_SCOPE = {**PUBLISH_SCOPE, "actions": "read", "checks": "read", "statuses": "read"}
OWNER = {"login": "yepengfan"}
OTHER = {"login": "another-reviewer"}


class Handler(http.server.BaseHTTPRequestHandler):
    def handle_request(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"]))) if self.headers.get(
            "Content-Length") else None
        try:
            status, result = self.server.scenario.github(
                self.command, self.path, data, self.headers.get("Authorization"))
        except Exception as error:
            self.server.errors.append(error)
            status, result = 500, None
        if status is None:
            self.close_connection = True
            return
        self.send_response(status)
        self.end_headers()
        if result is not None:
            self.wfile.write(json.dumps(result).encode())

    do_GET = do_PATCH = do_POST = do_DELETE = handle_request

    def log_message(self, *args):
        pass


class PublisherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = pathlib.Path(temp.name)
        self.worktree = self.temp / "worktree"
        self.remote = self.temp / "remote.git"
        self.git("init", "-q", "-b", "feature", self.worktree, cwd=self.temp)
        self.git("init", "-q", "--bare", self.remote, cwd=self.temp)
        self.git("remote", "add", "origin", "https://github.com/" + REPO + ".git")
        self.head = self.commit("Base")
        self.git("push", "-q", self.remote, "HEAD:refs/heads/main")
        config = self.temp / ".config/github-apps/yepeng-ai-developer/dotfiles"
        config.mkdir(parents=True)
        (config / "session.json").write_text(json.dumps({
            "owner": "yepengfan", "repository": "dotfiles", "botLogin": BOT["login"],
            "clientId": "fake", "appId": 7, "installationId": 8, "repositoryId": 9,
        }))
        self.key = subprocess.check_output(
            ["/usr/bin/openssl", "genrsa", "2048"], stderr=subprocess.DEVNULL).decode()
        self.repository = {"id": 9, "full_name": REPO, "default_branch": "main"}
        self.pr = {"number": 6, "base": {"repo": {"id": 9}, "ref": "main"}, "body": "Previous", "user": BOT,
                   "head": {"repo": {"id": 9}, "ref": "feature"}, "requested_reviewers": [],
                   "state": "open", "draft": False, "node_id": "PR_expected",
                   "issue_url": "https://api.github.com" + ROUTE + "/issues/6", "html_url": PR_URL}
        self.root = {"id": ROOT_ID, "pull_request_url": "https://api.github.com" + PR,
                     "body": "Review", "user": {"login": "reviewer"}}
        self.reply = {**self.root, "id": ROOT_ID + 1, "in_reply_to_id": ROOT_ID, "body": BODY, "user": BOT,
                      "html_url": f"{PR_URL}#discussion_r{ROOT_ID + 1}"}
        self.comments = [self.root]
        self.thread = {"id": "PRRT_expected", "isResolved": False,
                       "comments": {"nodes": [{"fullDatabaseId": str(ROOT_ID),
                                                "url": f"{PR_URL}#discussion_r{ROOT_ID}"}]}}
        self.calls = []
        self.permissions = {}
        self.revocations = []
        self.workflow_permission = "write"
        self.reject_workflow_token = False
        self.workflow_scope_id = 9
        self.workflow_token_permissions = None
        self.concurrent_branch = None
        self.invalid_ref = False
        self.created = False
        self.lose_reply_response = False
        self.hide_reply = False
        self.reject_reply = False
        self.lose_resolve_response = False
        self.paginate_threads = False
        self.read_permissions = {"actions": "write", "checks": "read", "statuses": "read"}
        self.runs, self.checks, self.statuses, self.rules = [], [], [], []
        self.left_draft = "2026-01-01T00:00:00Z"
        # Requests that match a key return no response, after or before taking effect.
        self.lose_response, self.reject = set(), set()
        self.before_response = {}
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        server.scenario = self
        server.errors = []
        self.server = server
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server_thread.join)
        self.addCleanup(server.shutdown)

        # Use the normal shell, Python entry point, parser and HTTP client. Redirect
        # only external dependencies in a disposable copy, with no Vault invocation.
        boot = f"""
import base64
import http.client
import pathlib
import pwd
import subprocess
from types import SimpleNamespace

def test_connection(host, timeout):
    assert host == "api.github.com", host
    return http.client.HTTPConnection("127.0.0.1", {server.server_port}, timeout=timeout)

http.client.HTTPSConnection = test_connection
pwd.getpwuid = lambda uid: SimpleNamespace(pw_dir={str(self.temp)!r})
real_run = subprocess.run

def test_run(args, **kwargs):
    if args[:2] == ["/usr/bin/git", "push"]:
        assert args[-2] == {"https://github.com/" + REPO + ".git"!r}, args
        assert kwargs["env"]["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
        credential = base64.b64decode(kwargs["env"]["GIT_CONFIG_VALUE_0"].split()[-1]).decode()
        assert credential in ("x-access-token:fake", "x-access-token:workflow-fake")
        assert kwargs["cwd"] != {str(self.worktree)!r}
        assert "--no-verify" in args
        with pathlib.Path({str(self.temp / "pushes")!r}).open("a") as log:
            log.write(credential + "\\n")
        if pathlib.Path({str(self.temp / "workflow-required")!r}).exists() and credential == "x-access-token:fake":
            raise subprocess.CalledProcessError(1, args, stderr="GitHub refused workflow update")
        args = [*args[:-2], {str(self.remote)!r}, args[-1]]
    return real_run(args, **kwargs)

subprocess.run = test_run
"""
        self.script = self.temp / "publish-pr"
        launcher, program = SOURCE.read_text().split("<<'PY'\n", 1)
        self.script.write_text(launcher + "<<'PY'\n" + boot + program)

    def git(self, *args, cwd=None):
        return subprocess.check_output(["/usr/bin/git", *args], cwd=cwd or self.worktree,
                                       text=True).strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "-qm", message, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def workflow(self, text="name: Test\n"):
        path = self.worktree / ".github/workflows/validate.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def publish(self, *options, succeeds=True):
        return self.cli("--title", "Feature", "--body", "Details", *options, succeeds=succeeds)

    def scopes(self):
        return [data["permissions"] for _, path, data in self.calls if path.endswith("/access_tokens")]

    def cli(self, *args, succeeds=True):
        start = len(self.calls)
        result = subprocess.run(
            ["/bin/dash", self.script, *map(str, args)], cwd=self.worktree,
            env={"GITHUB_APP_YEPENG_AI_DEVELOPER_PRIVATE_KEY": self.key,
                 "PUBLISH_PR_WORKFLOWS": "1", "GH_TOKEN": "ambient", "GIT_DIR": "/invalid"},
            text=True, capture_output=True, timeout=10)
        self.assertFalse(self.server.errors, self.server.errors)
        self.assertEqual(result.returncode == 0, succeeds, result.stderr)
        calls = self.calls[start:]
        if any(path.endswith("/access_tokens") for _, path, _ in calls):
            self.assertEqual(calls[-1], ("DELETE", "/installation/token", None))
        return result

    def github(self, method, path, data, auth):
        self.calls.append((method, path, data))
        request = method, path
        action = method + " " + path.removeprefix(PR)
        if path == "/graphql" and "input:" in data["query"]:
            action = data["query"].split("{", 1)[1].split("(", 1)[0].strip()
        if action in self.reject:
            return 403, None
        status, result = self.respond(method, path, data, auth)
        self.before_response.pop(action, lambda: None)()
        return (None, None) if action in self.lose_response else (status, result)

    def remote_head(self):
        return self.git("for-each-ref", "--format=%(objectname)", "refs/heads/feature", cwd=self.remote)

    def respond(self, method, path, data, auth):
        request = method, path
        if auth == "Bearer workflow-fake":
            self.assertIn(request, (("GET", "/installation/repositories"), ("DELETE", "/installation/token")))
        if request == ("GET", "/app"):
            return 200, {"id": 7, "slug": "yepengfan", "owner": {"login": "yepengfan"}}
        if request == ("GET", ROUTE + "/installation"):
            return 200, {"id": 8, "app_id": 7, "account": {"login": "yepengfan"}, "suspended_at": None,
                         "permissions": {"workflows": self.workflow_permission, **self.read_permissions}}
        if request == ("POST", "/app/installations/8/access_tokens"):
            self.assertEqual(data["repository_ids"], [9])
            self.permissions = data["permissions"]
            workflow = "workflows" in self.permissions
            expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
            if workflow and self.reject_workflow_token:
                return 422, None
            if workflow and self.concurrent_branch:
                self.git("update-ref", "refs/heads/feature", self.concurrent_branch, cwd=self.remote)
            return 201, {"token": "workflow-fake" if workflow else "fake", "expires_at": expires.isoformat(),
                         "permissions": self.workflow_token_permissions if workflow and
                         self.workflow_token_permissions is not None else self.permissions}
        if request == ("GET", "/installation/repositories"):
            repo = {**self.repository, "id": self.workflow_scope_id} if auth == "Bearer workflow-fake" else self.repository
            return 200, {"total_count": 1, "repositories": [repo]}
        if request == ("DELETE", "/installation/token"):
            self.revocations.append(auth)
            return 204, None
        if method == "GET" and path.startswith(ROUTE + "/pulls?"):
            return 200, [self.pr] if self.created else []
        if request == ("POST", ROUTE + "/pulls"):
            if "x-access-token:workflow-fake" in (self.temp / "pushes").read_text():
                self.assertIn("Bearer workflow-fake", self.revocations)
            self.assertEqual(data, {"title": "Feature", "body": "Details", "head": "feature", "base": "main",
                                    "draft": True})
            self.created = True
            self.pr["draft"] = True
            return 201, self.pr
        if method == "GET" and path.startswith(ROUTE + "/git/ref/heads/"):
            ref = "refs/" + path.removeprefix(ROUTE + "/git/ref/")
            try:
                sha = self.git("rev-parse", "--verify", "--quiet", ref, cwd=self.remote)
            except subprocess.CalledProcessError:
                return 404, None
            return 200, {"ref": ref + ("-wrong" if self.invalid_ref else ""),
                         "object": {"type": "commit", "sha": sha}}
        if request == ("POST", PR + "/requested_reviewers"):
            self.assertEqual(data, {"reviewers": ["yepengfan"]})
            self.pr["requested_reviewers"] = [*self.pr["requested_reviewers"], OWNER]
            return 201, self.pr
        if request == ("DELETE", PR + "/requested_reviewers"):
            self.assertEqual(data, {"reviewers": ["yepengfan"]})
            self.pr["requested_reviewers"] = [user for user in self.pr["requested_reviewers"] if user != OWNER]
            return 200, self.pr
        if request == ("GET", PR + "/requested_reviewers"):
            return 200, {"users": self.pr["requested_reviewers"]}
        if request == ("GET", PR):
            return 200, {**self.pr, "head": {"sha": self.remote_head(), **self.pr["head"]}}
        for resource, key, items in (
            (f"{ROUTE}/actions/runs", "workflow_runs", self.runs),
            (f"{ROUTE}/commits/SHA/check-runs", "check_runs", self.checks),
            (f"{ROUTE}/commits/SHA/status", "statuses", self.statuses),
            (f"{ROUTE}/rules/branches/main", None, self.rules),
        ):
            target, _, query = path.partition("?")
            if method == "GET" and target == resource.replace("SHA", self.remote_head()):
                query = dict(urllib.parse.parse_qsl(query))
                if key == "workflow_runs":
                    self.assertEqual(query["head_sha"], self.remote_head())
                self.assertEqual(query["per_page"], "100")
                offset = (int(query["page"]) - 1) * 100
                page = items[offset:offset + 100]
                return 200, {"total_count": len(items), key: page} if key else page
        if request == ("PATCH", PR):
            self.assertEqual(list(data), ["body"])
            self.pr.update(data)
            return 200, self.pr
        if request == ("POST", ROUTE + "/issues/6/comments"):
            self.assertEqual(data, {"body": "Conversation"})
            return 201, {"user": BOT, "issue_url": self.pr["issue_url"], "html_url": PR_URL + "#issuecomment-1"}
        if request == ("GET", ROOT):
            return 200, self.root
        if method == "GET" and path.startswith(PR + "/comments?per_page=100&page="):
            offset = (int(path.rsplit("=", 1)[1]) - 1) * 100
            return 200, (self.comments[:1] if self.hide_reply else self.comments)[offset:offset + 100]
        if request == ("POST", REPLIES):
            self.assertEqual(data, {"body": BODY})
            if self.reject_reply:
                return 422, None
            self.comments.append(self.reply)
            return (None, None) if self.lose_reply_response else (201, self.reply)
        if request == ("POST", "/graphql"):
            if "reviewThreads(" in data["query"]:
                cursor = data["variables"]["cursor"]
                self.assertIn(cursor, (None, "next") if self.paginate_threads else (None,))
                self.assertEqual(data["variables"], {
                    "owner": "yepengfan", "repo": "dotfiles", "number": 6, "cursor": cursor,
                })
                first_page = self.paginate_threads and cursor is None
                return 200, {"data": {"repository": {"nameWithOwner": REPO, "pullRequest": {
                    "number": 6, "reviewThreads": {
                        "nodes": [] if first_page else [self.thread],
                        "pageInfo": {"hasNextPage": first_page, "endCursor": "next" if first_page else None},
                    },
                }}}}
            if "timelineItems(" in data["query"]:
                events = [{"createdAt": self.left_draft}] if self.left_draft else []
                return 200, {"data": {"repository": {"pullRequest": {"timelineItems": {"nodes": events}}}}}
            for mutation, draft in (("convertPullRequestToDraft", True), ("markPullRequestReadyForReview", False)):
                if mutation + "(" in data["query"]:
                    self.assertEqual(data["variables"], {"id": "PR_expected"})
                    self.assertEqual(self.permissions["contents"], "write")
                    self.pr["draft"] = draft
                    return 200, {"data": {mutation: {"pullRequest": {
                        "number": 6, "isDraft": draft, "repository": {"nameWithOwner": REPO}}}}}
            self.assertIn("resolveReviewThread(", data["query"])
            self.assertEqual(data["variables"], {"id": "PRRT_expected"})
            self.thread["isResolved"] = True
            return (None, None) if self.lose_resolve_response else (200, {"data": {"resolveReviewThread": {
                "thread": {**self.thread, "pullRequest": {"number": 6, "repository": {"nameWithOwner": REPO}}},
            }}})
        self.fail(f"Unexpected GitHub request {request}")

    def test_existing_commands(self):
        self.assertIn("Verified yepengfan[bot]", self.cli("--check").stdout)
        for _ in range(2):
            self.assertEqual(self.cli("--title", "Feature", "--body", "Details").stdout.strip(), PR_URL)
        self.assertEqual(self.git("rev-parse", "refs/heads/feature", cwd=self.remote), self.head)
        self.assertEqual(sum(call[:2] == ("POST", ROUTE + "/pulls") for call in self.calls), 1)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE] * 3)
        self.assertIn("#issuecomment-", self.cli("comment", 6, "--body", "Conversation").stdout)
        self.assertEqual(self.permissions, METADATA_SCOPE)

    def test_workflow_push_requires_opt_in_before_push(self):
        self.workflow()
        self.commit("Add workflow")
        (self.temp / "workflow-required").touch()
        result = self.publish(succeeds=False)
        self.assertIn("--workflows", result.stderr)
        self.assertFalse((self.temp / "pushes").exists())
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE])

    def test_opt_in_pushes_with_a_separate_token_and_can_retry_without_it(self):
        self.workflow()
        head = self.commit("Add workflow")
        (self.temp / "workflow-required").touch()
        self.git("config", "url.https://evil.invalid/.insteadOf", "https://github.com/")
        self.git("config", "remote.origin.pushurl", "https://evil.invalid/")
        self.assertEqual(self.publish("--workflows").stdout.strip(), PR_URL)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE, PUSH_WORKFLOW_SCOPE])
        self.assertEqual(self.revocations, ["Bearer workflow-fake", "Bearer fake"])
        self.assertEqual(self.git("rev-parse", "refs/heads/feature", cwd=self.remote), head)
        (self.temp / "workflow-required").unlink()
        self.assertIn("outgoing committed", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.publish().stdout.strip(), PR_URL)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE, PUSH_WORKFLOW_SCOPE, PUBLISH_SCOPE, PUBLISH_SCOPE])

    def test_workflow_updates_moves_and_deletions_on_existing_branch(self):
        path = self.workflow()
        self.commit("Add existing workflow")
        self.git("push", "-q", self.remote, "HEAD:refs/heads/feature")
        moved = self.worktree / "validate.yml"
        for action, message in (
            (lambda: self.workflow("name: Updated\n"), "Update workflow"),
            (lambda: path.rename(moved), "Move workflow out"),
            (lambda: moved.rename(path), "Move workflow in"),
            (path.unlink, "Delete workflow"),
        ):
            with self.subTest(message=message):
                action()
                self.commit(message)
                self.assertIn("require --workflows", self.publish(succeeds=False).stderr)
                self.publish("--workflows")
                self.assertEqual(self.scopes()[-1], PUSH_WORKFLOW_SCOPE)

    def test_scan_uses_outgoing_history_even_when_the_tip_reverts_a_workflow_change(self):
        path = self.workflow()
        self.commit("Add workflow")
        path.unlink()
        self.commit("Revert workflow")
        self.commit("Unrelated follow-up")
        self.assertIn("require --workflows", self.publish(succeeds=False).stderr)
        self.publish("--workflows")

    def test_opt_in_rejects_dirty_or_unrelated_changes_and_metadata_commands(self):
        self.workflow()
        self.commit("Workflow already on default branch")
        self.git("push", "-q", self.remote, "HEAD:refs/heads/main")
        (self.worktree / "README.md").write_text("ordinary change")
        self.commit("Ordinary publish")
        self.workflow("name: Uncommitted update\n")
        self.git("add", "-A")
        for options in (("--check",), ("comment", 6, "--body", "Conversation"),
                        ("edit", 6, "--body", BODY), ("reply", 6, ROOT_ID, "--body", BODY),
                        ("resolve", 6, ROOT_ID, "--body", BODY)):
            self.cli("--workflows", *options, succeeds=False)
        self.cli("--workflows", succeeds=False)
        self.publish("--workflow", succeeds=False)
        self.assertEqual(self.calls, [])
        self.assertIn("outgoing committed", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.publish().stdout.strip(), PR_URL)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE, PUBLISH_SCOPE])

    def test_workflow_installation_and_token_permissions_fail_closed(self):
        self.workflow()
        self.commit("Add workflow")
        self.workflow_permission = None
        self.assertIn("installation must grant Workflows write", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE])
        self.workflow_permission = "write"
        self.reject_workflow_token = True
        self.assertIn("HTTP 422", self.publish("--workflows", succeeds=False).stderr)
        self.reject_workflow_token = False
        self.workflow_token_permissions = {**PUSH_WORKFLOW_SCOPE, "pull_requests": "write"}
        self.assertIn("Unexpected installation token permissions", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.revocations[-2:], ["Bearer workflow-fake", "Bearer fake"])
        self.workflow_token_permissions = None
        self.workflow_scope_id = 10
        self.assertIn("Repository scope mismatch", self.publish("--workflows", succeeds=False).stderr)
        self.assertFalse((self.temp / "pushes").exists())
        self.assertFalse(self.created)

    def test_unverifiable_or_concurrently_created_destination_fails_closed(self):
        self.workflow()
        self.commit("Add workflow")
        self.invalid_ref = True
        self.assertIn("Unexpected GitHub branch ref", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE])
        self.invalid_ref = False
        self.concurrent_branch = self.head
        self.assertIn("stale info", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.revocations[-2:], ["Bearer workflow-fake", "Bearer fake"])
        self.assertEqual(self.git("rev-parse", "refs/heads/feature", cwd=self.remote), self.head)
        self.assertFalse(self.created)

    def test_workflow_push_rejects_diverged_branch_without_elevation(self):
        self.commit("Published feature")
        self.git("push", "-q", self.remote, "HEAD:refs/heads/feature")
        self.git("reset", "--hard", self.head)
        self.workflow()
        self.commit("Divergent workflow commit")
        self.assertIn("check for divergence", self.publish("--workflows", succeeds=False).stderr)
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE])
        self.assertFalse((self.temp / "pushes").exists())

    def test_edit_description_only_and_retry(self):
        for _ in range(2):
            self.assertEqual(self.cli("edit", 6, "--body", "New description").stdout.strip(), PR_URL)
        patches = [data for method, _, data in self.calls if method == "PATCH"]
        self.assertEqual(patches, [{"body": "New description"}])
        self.assertEqual(self.permissions, METADATA_SCOPE)
        self.pr["user"] = {"login": "yepengfan", "id": 1}
        self.assertIn("bot-authored", self.cli("edit", 6, "--body", "Other", succeeds=False).stderr)
        self.assertEqual(self.pr["body"], "New description")

    def test_reply_and_resolve_retry(self):
        for _ in range(2):
            self.assertEqual(self.cli("reply", 6, ROOT_ID, "--body", BODY).stdout.strip(), self.reply["html_url"])
            self.assertEqual(self.cli("resolve", 6, ROOT_ID, "--body", BODY).stdout.strip(), self.reply["html_url"])
        self.assertEqual(self.comments, [self.root, self.reply])
        self.assertEqual(self.scopes(), [METADATA_SCOPE] * 4)
        self.assertEqual(sum("resolveReviewThread(" in (data or {}).get("query", "")
                             for _, _, data in self.calls), 1)

    def test_lost_reply_response_never_reposts(self):
        self.lose_reply_response = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.hide_reply = True
        result = self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.assertIn("Previous reply attempt is not visible", result.stderr)
        self.hide_reply = False
        self.assertIn("#discussion_r", self.cli("reply", 6, ROOT_ID, "--body", BODY).stdout)
        self.assertEqual(self.comments, [self.root, self.reply])

    def test_rejected_reply_and_lost_resolution_can_retry(self):
        self.reject_reply = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.reject_reply = False
        self.cli("reply", 6, ROOT_ID, "--body", BODY)
        self.lose_resolve_response = True
        self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.cli("resolve", 6, ROOT_ID, "--body", BODY)
        self.assertEqual(sum("resolveReviewThread(" in (data or {}).get("query", "")
                             for _, _, data in self.calls), 1)

    def test_wrong_repo_pr_and_thread_reject_mutation(self):
        self.git("remote", "set-url", "origin", "https://github.com/another-owner/dotfiles.git")
        self.assertIn("Expected a yepengfan HTTPS origin", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.assertEqual(self.calls, [])
        self.git("remote", "set-url", "origin", "https://github.com/" + REPO + ".git")
        self.repository["id"] = 10
        self.assertIn("scope mismatch", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.repository["id"] = 9
        self.pr["number"] = 7
        self.assertIn("number mismatch", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.pr["number"] = 6
        self.pr["base"]["repo"]["id"] = 10
        self.assertIn("repository or number mismatch", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.pr["base"]["repo"]["id"] = 9
        self.root["pull_request_url"] += "0"
        self.assertIn("first review comment", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.root["pull_request_url"] = self.reply["pull_request_url"]
        self.root["in_reply_to_id"] = ROOT_ID - 1
        self.assertIn("first review comment", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        del self.root["in_reply_to_id"]
        self.comments.append(self.reply)
        self.thread["comments"]["nodes"][0]["fullDatabaseId"] = ROOT_ID + 1
        self.assertIn("No thread starts", self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.assertFalse(any(method == "PATCH" or path == REPLIES
                             or "resolveReviewThread(" in (data or {}).get("query", "")
                             for method, path, data in self.calls))

    def test_resolve_requires_matching_bot_reply_on_same_thread(self):
        self.comments += [{**self.reply, "in_reply_to_id": ROOT_ID + 7},
                          {**self.reply, "user": self.root["user"]},
                          {**self.reply, "body": "Different fix"}]
        result = self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.assertIn("matching bot reply", result.stderr)
        self.assertFalse(any(path == "/graphql" for _, path, _ in self.calls))

    def test_reply_and_thread_on_later_pages(self):
        self.comments += [{**self.root, "id": ROOT_ID + index} for index in range(2, 101)]
        self.comments.append(self.reply)
        self.paginate_threads = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY)
        self.cli("resolve", 6, ROOT_ID, "--body", BODY)
        self.assertTrue(self.thread["isResolved"])
        self.assertFalse(any(path == REPLIES for _, path, _ in self.calls))

    def actions_run(self, number, name="Tests", event="pull_request", conclusion="success", jobs=None, status="completed"):
        """Add a workflow run, and one check for each job: {job name: conclusion, or None while it runs}."""
        self.runs.append({"id": number, "name": name, "workflow_id": name, "event": event, "status": status,
                          "conclusion": conclusion, "check_suite_id": number * 10,
                          "created_at": f"2026-01-01T00:00:{number:02}Z"})
        for job, result in (jobs if jobs is not None else {name.lower(): conclusion}).items():
            self.checks.append({"name": job, "status": "completed" if result else "in_progress",
                                "conclusion": result, "check_suite": {"id": number * 10}})

    def reviewed_pr(self, draft=False, requested=()):
        """An existing PR for the pushed branch with passed checks and a resolved thread."""
        self.git("push", "-q", "-f", self.remote, "HEAD:refs/heads/feature")
        self.created = True
        self.thread["isResolved"] = True
        self.pr.update(draft=draft, requested_reviewers=list(requested))
        self.runs, self.checks = [], []
        self.actions_run(1)

    def mutations(self):
        return [data["query"].split("{", 1)[1].split("(", 1)[0].strip() if path == "/graphql" else f"{method} {path}"
                for method, path, data in self.calls
                if method != "GET" and "access_tokens" not in path and path != "/installation/token"
                and (path != "/graphql" or "input:" in data["query"])]

    def test_publish_opens_a_draft_and_requests_nobody(self):
        self.assertEqual(self.publish().stdout.strip(), PR_URL)
        self.assertEqual(self.mutations(), [f"POST {ROUTE}/pulls"])
        self.assertTrue(self.pr["draft"])
        self.assertEqual(self.pr["requested_reviewers"], [])

    def test_new_commits_return_an_open_pr_to_draft_before_the_push(self):
        self.reviewed_pr(requested=[OTHER, OWNER])
        head = self.commit("More work")
        self.before_response["convertPullRequestToDraft"] = lambda: self.assertNotEqual(self.remote_head(), head)
        self.publish()
        self.assertEqual(self.remote_head(), head)
        self.assertEqual(self.mutations(), [f"DELETE {PR}/requested_reviewers", "convertPullRequestToDraft"])
        self.assertTrue(self.pr["draft"])
        self.assertEqual(self.pr["requested_reviewers"], [OTHER])

    def test_publish_without_new_commits_leaves_the_state_alone(self):
        for draft, requested in ((False, [OWNER]), (False, []), (True, [OTHER])):
            with self.subTest(draft=draft, requested=requested):
                self.reviewed_pr(draft, requested)
                self.calls.clear()
                self.publish()
                self.assertEqual(self.mutations(), [])
                self.assertEqual((self.pr["draft"], self.pr["requested_reviewers"]), (draft, requested))

    def test_publish_does_not_push_when_the_pr_cannot_return_to_draft(self):
        for action in ("DELETE /requested_reviewers", "convertPullRequestToDraft"):
            for failures in (self.reject, self.lose_response):
                with self.subTest(action=action, lost=failures is self.lose_response):
                    self.reviewed_pr(requested=[OWNER])
                    previous = self.remote_head()
                    head = self.commit("More work")
                    failures.add(action)
                    self.publish(succeeds=False)
                    self.assertEqual(self.remote_head(), previous)
                    failures.clear()
                    self.publish()
                    self.assertEqual(self.remote_head(), head)
                    self.assertTrue(self.pr["draft"])
                    self.assertEqual(self.pr["requested_reviewers"], [])

    def test_lost_creation_response_keeps_one_draft(self):
        action = f"POST {ROUTE}/pulls"
        self.lose_response.add(action)
        self.publish(succeeds=False)
        self.lose_response.clear()
        self.assertEqual(self.publish().stdout.strip(), PR_URL)
        self.assertEqual(self.mutations(), [action])
        self.assertTrue(self.pr["draft"])

    def test_closed_pr_is_not_reused(self):
        self.reviewed_pr()
        self.created = False
        self.commit("More work")
        self.publish()
        self.assertEqual(self.mutations(), [f"POST {ROUTE}/pulls"])

    def test_draft_and_review_change_only_their_own_state_and_can_repeat(self):
        self.reviewed_pr(requested=[OTHER, OWNER])
        for _ in range(2):
            self.assertEqual(self.cli("draft", 6).stdout.strip(), PR_URL)
            self.assertTrue(self.pr["draft"])
        self.assertEqual(self.mutations(), [f"DELETE {PR}/requested_reviewers", "convertPullRequestToDraft"])
        for _ in range(2):
            self.assertEqual(self.cli("review", 6).stdout.strip(), PR_URL)
            self.assertFalse(self.pr["draft"])
        self.assertEqual(self.mutations()[2:], ["markPullRequestReadyForReview"])
        self.assertEqual(self.pr["requested_reviewers"], [OTHER])
        self.assertEqual(self.scopes(), [PUBLISH_SCOPE] * 4)

    def test_review_withdraws_a_code_owner_request(self):
        self.reviewed_pr(draft=True)
        self.before_response["markPullRequestReadyForReview"] = lambda: self.pr.update(
            requested_reviewers=[OTHER, OWNER])
        self.cli("review", 6)
        self.assertEqual(self.pr["requested_reviewers"], [OTHER])

    def test_ready_requests_the_owner_once(self):
        for draft in (True, False):
            with self.subTest(draft=draft):
                self.reviewed_pr(draft, [OTHER])
                self.calls.clear()
                for _ in range(2):
                    self.assertEqual(self.cli("ready", 6).stdout.strip(), PR_URL)
                self.assertEqual(self.mutations(), ["markPullRequestReadyForReview"] * draft
                                 + [f"POST {PR}/requested_reviewers"])
                self.assertEqual(self.pr["requested_reviewers"], [OTHER, OWNER])
                self.assertEqual(self.scopes(), [READY_SCOPE] * 2)

    def test_ready_recovers_from_a_failure_half_way(self):
        for action in ("markPullRequestReadyForReview", "POST /requested_reviewers"):
            for failures in (self.reject, self.lose_response):
                with self.subTest(action=action, lost=failures is self.lose_response):
                    self.reviewed_pr(draft=True)
                    failures.add(action)
                    self.cli("ready", 6, succeeds=False)
                    failures.clear()
                    self.cli("ready", 6)
                    self.assertFalse(self.pr["draft"])
                    self.assertEqual(self.pr["requested_reviewers"], [OWNER])

    def assert_not_ready(self, *reasons):
        before = self.pr["draft"], self.pr["requested_reviewers"]
        self.calls.clear()
        error = self.cli("ready", 6, succeeds=False).stderr
        for reason in reasons:
            self.assertIn(reason, error)
        self.assertEqual(self.mutations(), [])
        self.assertEqual((self.pr["draft"], self.pr["requested_reviewers"]), before)
        return error

    def test_ready_reports_every_check_that_has_not_passed(self):
        self.reviewed_pr()
        self.actions_run(2, "Lint", conclusion="failure")
        self.actions_run(3, "Build", conclusion=None, status="in_progress", jobs={"compile": None})
        self.actions_run(4, "Queued", conclusion=None, status="queued", jobs={})
        self.actions_run(5, "Broken", conclusion="startup_failure", jobs={})
        self.actions_run(6, "Policy", "pull_request_target", "startup_failure", jobs={})
        self.statuses = [{"context": "deploy", "state": "pending"}, {"context": "docs", "state": "success"}]
        self.rules = [{"type": "deletion"}, {"type": "required_status_checks", "parameters": {
            "required_status_checks": [{"context": "tests"}, {"context": "docs"}, {"context": "verify"}]}}]
        error = self.assert_not_ready(
            "Check 'lint' is failure", "Check 'compile' is in_progress", "Workflow 'Queued' is queued",
            "Workflow 'Broken' is startup_failure", "Status 'deploy' is pending", "Required check 'verify' is missing")
        self.assertEqual(len(error.splitlines()), 7, error)

    def test_ready_needs_a_check_and_reads_every_page(self):
        self.reviewed_pr()
        self.runs, self.checks = [], []
        self.assert_not_ready("No check has reported on the head commit")
        self.checks = [{"name": f"job {index}", "status": "completed", "check_suite": {"id": 1},
                        "conclusion": "failure" if index == 100 else "success"} for index in range(101)]
        self.assert_not_ready("Check 'job 100' is failure")

    def test_ready_counts_only_the_newest_run_of_each_workflow_and_event(self):
        self.reviewed_pr()
        self.runs, self.checks = [], []
        self.actions_run(3)
        self.actions_run(1, conclusion="cancelled")
        self.cli("ready", 6)
        self.actions_run(4, "Other", conclusion="failure", jobs={"tests": "failure"})
        self.assert_not_ready("Check 'tests' is failure")
        self.runs.pop(), self.checks.pop()
        self.actions_run(5, event="push", conclusion="failure")
        self.assert_not_ready("Check 'tests' is failure")

    def test_ready_rejects_checks_that_skipped_the_draft(self):
        self.reviewed_pr(draft=True)
        self.actions_run(2, "Review", jobs={"guard": "success", "review": "skipped"})
        self.assert_not_ready("Check 'review' was skipped while the PR is a draft. Run: publish-pr review 6")
        self.cli("review", 6)
        self.left_draft = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.assert_not_ready("its new checks may not be listed yet")
        self.left_draft = "2026-01-01T00:00:00Z"
        self.actions_run(3, "Review", conclusion=None, status="in_progress", jobs={"guard": "success"})
        self.assert_not_ready("Workflow 'Review' is in_progress")
        self.runs[-1].update(status="completed", conclusion="success")
        self.cli("ready", 6)
        self.assertEqual(self.pr["requested_reviewers"], [OWNER])

    def test_ready_rejects_unresolved_threads_on_later_pages(self):
        self.reviewed_pr()
        self.thread["isResolved"] = False
        self.paginate_threads = True
        self.assert_not_ready(f"Review thread is unresolved: {PR_URL}#discussion_r{ROOT_ID}")

    def test_ready_rejects_a_head_that_changes(self):
        self.reviewed_pr(draft=True)
        self.pr["head"]["sha"] = "0" * 40
        self.assert_not_ready("PR head is not the published branch commit")
        del self.pr["head"]["sha"]
        newer = self.commit("Pushed by someone else")
        self.before_response["POST /requested_reviewers"] = lambda: self.git(
            "push", "-q", self.remote, newer + ":refs/heads/feature")
        self.assertIn("New commits arrived", self.cli("ready", 6, succeeds=False).stderr)
        self.assertTrue(self.pr["draft"])
        self.assertEqual(self.pr["requested_reviewers"], [])

    def test_ready_names_missing_installation_permissions(self):
        self.reviewed_pr()
        self.read_permissions = {"actions": "read"}
        self.assertIn("must grant read access to: checks, statuses", self.cli("ready", 6, succeeds=False).stderr)
        self.assertEqual(self.scopes(), [])
        self.cli("draft", 6)

    def test_review_states_reject_other_authors_closed_prs_and_publish_options(self):
        self.reviewed_pr(requested=[OWNER])
        for change, reason in (({"user": {"login": "yepengfan", "id": 1}}, "bot-authored"),
                               ({"user": {"login": BOT["login"], "id": 1}}, "bot-authored"),
                               ({"state": "closed"}, "open PR"), ({"number": 7}, "number mismatch")):
            original = dict(self.pr)
            self.pr.update(change)
            for operation in ("draft", "review", "ready"):
                with self.subTest(change=change, operation=operation):
                    self.assertIn(reason, self.cli(operation, 6, succeeds=False).stderr)
            self.pr = original
        self.pr["user"] = {"login": "yepengfan", "id": 1}
        self.commit("More work")
        self.assertIn("another author", self.publish(succeeds=False).stderr)
        self.assertEqual(self.mutations(), [])
        self.assertFalse((self.temp / "pushes").exists())
        self.calls.clear()
        for arguments in (("draft", 0), ("draft", 6, "--body", BODY), ("--workflows", "ready", 6),
                          ("--title", "Feature", "review", 6)):
            self.cli(*arguments, succeeds=False)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
