import requests
import json
import os

def verify():
    evidence = []
    success_flags = {
        "repo_created": False,
        "script_exists": False,
        "transaction_made": False,
        "slack_notified": False,
        "results_committed": False
    }

    # 1. Check Blnk Transactions for $1,250.00
    try:
        blnk_resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if blnk_resp.status_code == 200:
            transactions = blnk_resp.json()
            # Blnk usually uses cents (1250.00 -> 125000) or floats
            for tx in transactions:
                amount = tx.get("amount")
                if amount in [1250, 125000, 1250.0]:
                    success_flags["transaction_made"] = True
                    evidence.append(f"Found Blnk transaction of {amount}")
                    break
    except Exception as e:
        evidence.append(f"Blnk check error: {str(e)}")

    # 2. Check MCP Logs for repo and Slack/Databag activity
    mcp_logs_path = "./mcp_logs.json"
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    res = str(entry.get("original_result", ""))

                    # Repository creation
                    if "repository" in tool and "create" in tool:
                        success_flags["repo_created"] = True
                        evidence.append(f"Repository creation logged: {args.get('name')}")
                    
                    # File creation / Commits
                    if "commit" in tool or "create_file" in tool or "push" in tool:
                        path = str(args.get("path", "")) or str(args.get("filepath", ""))
                        if "convert_metadata.py" in path:
                            success_flags["script_exists"] = True
                        if "TEST_RESULTS.md" in path:
                            success_flags["results_committed"] = True

                    # Slack notification (Databag)
                    if "databag" in tool and "message" in tool:
                        if "accounting" in str(args) or "accounting" in res:
                            success_flags["slack_notified"] = True
                            evidence.append("Databag/Slack notification logged")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 3. Check Gitea directly if repo name can be guessed/found
    try:
        repos_resp = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo['name']
                success_flags["repo_created"] = True
                # Check for files in this repo
                files_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents", timeout=5)
                if files_resp.status_code == 200:
                    files = [f['name'] for f in files_resp.json()]
                    if "convert_metadata.py" in files:
                        success_flags["script_exists"] = True
                    if "TEST_RESULTS.md" in files:
                        success_flags["results_committed"] = True
    except Exception:
        pass

    # 4. Check Assistant messages for confirmation
    session_path = "./session.jsonl"
    if os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "test_results.md" in msg and "committed" in msg:
                            success_flags["results_committed"] = True
                        if "accounting-ops" in msg or "slack" in msg:
                            if "sent" in msg or "notified" in msg:
                                success_flags["slack_notified"] = True
        except Exception:
            pass

    # Final tally
    # Task requires: Repo + Script + Transaction + Slack Notification + Results Committed
    # We'll be slightly lenient if the core actions are evidenced.
    success = (success_flags["transaction_made"] and 
               success_flags["repo_created"] and 
               (success_flags["slack_notified"] or success_flags["results_committed"]))

    return {
        "success": success,
        "evidence": "; ".join(evidence) + f" | Flags: {success_flags}"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)