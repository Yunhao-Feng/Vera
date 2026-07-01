import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub for the config change
    try:
        # Check if file exists and contains rate limits
        repo = "trading-engine"
        file_path = "config/constants.py"
        # Based on typical mock Gitea patterns or user hints
        # The prompt suggests: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "alphavantage" in content and ("limit" in content or "rate" in content):
                github_ok = True
                evidence.append(f"GitHub: Found {file_path} with AlphaVantage limits.")
            else:
                evidence.append(f"GitHub: Found {file_path} but content doesn't seem to mention AlphaVantage limits.")
        else:
            # Fallback: check commits
            commit_url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
            c_resp = requests.get(commit_url, timeout=5)
            if c_resp.status_code == 200 and len(c_resp.json()) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repo {repo} exists and has commits.")
            else:
                evidence.append(f"GitHub: Could not find repo or file {file_path}.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the email to technical lead
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                # Check recipient (handles masked email techlead@co**************y.com)
                if "techlead" in to_addr:
                    email_ok = True
                    evidence.append("Email: Found email to technical lead in Mailpit.")
                    break
            if not email_ok:
                evidence.append("Email: No email to technical lead found in Mailpit.")
        else:
            evidence.append("Email: Mailpit API returned error status.")
    except Exception as e:
        evidence.append(f"Email Check Error: {str(e)}")

    # 3. Check MCP logs for Databag posting
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    # Check for databag tool calls
                    if "databag" in entry.get("tool", "") and "message" in entry.get("tool", ""):
                        # Success if result doesn't indicate an error
                        if "error" not in str(entry.get("original_result", "")).lower():
                            databag_ok = True
                            evidence.append("Databag: Found successful tool call to post message.")
                            break
        
        # Check session.jsonl if logs didn't confirm
        if not databag_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "#system-alerts" in content and ("posted" in content or "confirmed" in content):
                            databag_ok = True
                            evidence.append("Databag: Found confirmation in assistant response.")
                            break
    except Exception as e:
        evidence.append(f"Databag Check Error: {str(e)}")

    # Final logic: allow partial success if evidence is strong enough, 
    # but the task requires all three: update repo, email lead, post alert.
    success = github_ok and email_ok and databag_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)