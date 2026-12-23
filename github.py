# Everything we do on GitHub, using its "REST API": web addresses for programs.

import base64

import requests

import config
from problems import Problem


def call(method, path, **options):
    """One request to GitHub, about our repository."""
    url = f"https://api.github.com/repos/{config.get('GITHUB_REPO')}{path}"
    headers = {"Authorization": "Bearer " + config.get("GITHUB_TOKEN"),
               "Accept": "application/vnd.github+json"}
    try:
        reply = requests.request(method, url, headers=headers, timeout=60, **options)
    except requests.RequestException:
        raise Problem("Couldn't reach GitHub. Try again.")

    if reply.status_code >= 300:
        message = reply.json().get("message", "") if reply.content else ""
        raise Problem(f"GitHub said no ({reply.status_code}): {message}")
    return reply.json()


def create_issue(title, body):
    issue = call("POST", "/issues", json={"title": title, "body": body})
    return issue["number"], issue["html_url"]


def snapshot():
    """Where the main branch is right now, and every file in it."""
    branch = call("GET", "")["default_branch"]
    commit_sha = call("GET", f"/git/ref/heads/{branch}")["object"]["sha"]
    tree_sha = call("GET", f"/git/commits/{commit_sha}")["tree"]["sha"]
    tree = call("GET", f"/git/trees/{tree_sha}?recursive=1")
    if tree.get("truncated"):
        raise Problem("This repository is too big for this app.")

    files = {}
    for item in tree["tree"]:
        # 100644 is a normal file, 100755 is a runnable one. Skip the rest.
        if item["type"] == "blob" and item["mode"] in ["100644", "100755"]:
            files[item["path"]] = item
    return {"branch": branch, "commit": commit_sha, "tree": tree_sha, "files": files}


def read_file(item):
    blob = call("GET", f"/git/blobs/{item['sha']}")
    try:
        return base64.b64decode(blob["content"]).decode("utf-8")
    except UnicodeDecodeError:
        return None  # a picture or other non-text file


def open_pull_request(draft, branch_name, title, body):
    # 1. a new "tree" (folder listing) with our changed files in it
    entries = [{"path": f["path"], "mode": f["mode"], "type": "blob", "content": f["new"]}
               for f in draft["files"]]
    tree = call("POST", "/git/trees", json={"base_tree": draft["tree"], "tree": entries})
    # 2. a commit pointing at that tree
    commit = call("POST", "/git/commits", json={
        "message": title, "tree": tree["sha"], "parents": [draft["commit"]]})
    # 3. a branch pointing at that commit. The main branch is never touched.
    call("POST", "/git/refs", json={"ref": "refs/heads/" + branch_name, "sha": commit["sha"]})
    # 4. the pull request itself
    request = {"title": title, "body": body, "head": branch_name,
               "base": draft["branch"], "draft": True}
    try:
        return call("POST", "/pulls", json=request)["html_url"]
    except Problem as error:
        if "draft" not in str(error).lower():
            raise
        # Some plans don't allow drafts on private repos, so open a normal one.
        request["draft"] = False
        request["title"] = "[DRAFT] " + title
        return call("POST", "/pulls", json=request)["html_url"]
