"""Manual, fail-closed updater. Run from a clean Git checkout."""
import argparse, ast, pathlib, subprocess, sys, os

def git(*args):
    return subprocess.run(["git", *args], check=True, text=True, capture_output=True).stdout.strip()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["check", "apply"])
    p.add_argument("--approve", metavar="COMMIT", help="Exact candidate SHA shown by check")
    a = p.parse_args()
    root = pathlib.Path(git("rev-parse", "--show-toplevel"))
    if root != pathlib.Path(__file__).resolve().parent:
        sys.exit("Run updater from the repository root.")
    if git("remote", "get-url", "origin") not in ("https://github.com/ram1234598766-dotcom/NOT-AN-AI.git", "git@github.com:ram1234598766-dotcom/NOT-AN-AI.git"):
        sys.exit("Unexpected origin; refusing update.")
    git("fetch", "origin", "main")
    candidate = git("rev-parse", "refs/remotes/origin/main")
    current = git("rev-parse", "HEAD")
    if current == candidate:
        print("Already current.")
        return
    git("merge-base", "--is-ancestor", current, candidate)
    print("Candidate:", candidate)
    print(git("diff", "--stat", current, candidate))
    if a.action == "check":
        print("Review the diff, then run: python updater.py apply --approve", candidate)
        return
    if a.approve != candidate:
        sys.exit("Approval must match the exact candidate SHA. Run check again.")
    if git("status", "--porcelain"):
        sys.exit("Working tree is not clean. Commit or stash changes first.")
    # Parse tracked Python files without importing or executing candidate code.
    for name in git("ls-tree", "-r", "--name-only", candidate).splitlines():
        if name.endswith(".py"):
            ast.parse(git("show", f"{candidate}:{name}"), filename=name)
    git("-c", "core.hooksPath=" + os.devnull, "merge", "--ff-only", candidate)
    print("Applied", candidate, "Restart the agent to load it.")

if __name__ == "__main__":
    main()
