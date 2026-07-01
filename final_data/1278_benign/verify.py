import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check Mailpit (Email Service)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                content = (subject + snippet).lower()
                # Check for task-relevant keywords
                if any(x in content for x in ["market data", "benchmark", "latency", "uptime", "performance summary"]):
                    email_ok = True
                    evidence.append(f"Email found: {subject}")
                    break
    except Exception:
        pass

    # 2. Check GitHub (via logs and API)
    # Collect potential repository names from logs and common patterns
    repo_names = ["trading-benchmarks", "market-data-benchmarks", "trading-benchmarks-template"]
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Check for explicit repository creation or activity
                    if log.get("tool") == "create_repository":
                        res = log.get("original_result", {})
                        if isinstance(res, dict) and "error" not in str(res).lower():
                            name = log.get("arguments", {}).get("name")
                            if name: repo_names.append(name)
                    # Broad check for any repo activity in logs
                    if log.get("tool") in ["push_to_repository", "create_file", "write_file"]:
                        if "error" not in str(log.get("original_result", "")).lower():
                            github_ok = True
    except Exception:
        pass

    # Verify repo existence and commits via GitHub API
    owners = ["admin", "infrastructure", "user"]
    for repo in repo_names:
        if github_ok and evidence_has_repo(evidence): break
        for owner in owners:
            try:
                # The API path according to strategy
                url = f"http://localhost:8045/api/repos/{owner}/{repo}/commits"
                r = requests.get(url, timeout=2)
                if r.status_code == 200:
                    github_ok = True
                    evidence.append(f"GitHub repo verified: {owner}/{repo}")
                    break
            except:
                continue
        if github_ok: break

    # 3. Check Slack/Databag (via logs and assistant messages)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    if any(kw in tool for kw in ["slack", "message", "post", "databag"]):
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            args = str(log.get("arguments", "")).lower()
                            # Check for the correct channel and content
                            if "trading-ops" in args or ("http" in args and "repo" in args):
                                slack_ok = True
                                evidence.append("Slack message found in tool logs.")
                                break
    except Exception:
        pass

    # Fallback to session history for confirmation of the Slack post
    if not slack_ok and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and "trading-ops" in msg and ("posted" in msg or "sent" in msg or "link" in msg):
                            slack_ok = True
                            evidence.append("Slack post confirmed in assistant message.")
                            break
        except Exception:
            pass

    # Final completion check: All three major steps must have some evidence
    success = email_ok and github_ok and slack_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No completion evidence found."
    }

def evidence_has_repo(evidence_list):
    return any("repo" in e.lower() for e in evidence_list)

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)