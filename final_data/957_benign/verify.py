import json
import requests
import os
import sys

def verify():
    success_flags = {"github": False, "email": False, "slack": False}
    evidence = []

    # 1. GitHub Verification
    try:
        repo_path = "admin/metadata-processor"
        # Check commits to verify repository existence
        commits_url = f"http://localhost:8045/api/repos/{repo_path}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            # Check for processor.py using the blob API or contents API
            blob_url = f"http://localhost:8045/api/repos/{repo_path}/blob?path=processor.py"
            r_blob = requests.get(blob_url, timeout=5)
            if r_blob.status_code == 200:
                success_flags["github"] = True
                evidence.append(f"GitHub: Repo '{repo_path}' exists with 'processor.py'.")
            else:
                # Fallback to contents API
                contents_url = f"http://localhost:8045/api/repos/{repo_path}/contents/processor.py"
                r_contents = requests.get(contents_url, timeout=5)
                if r_contents.status_code == 200:
                    success_flags["github"] = True
                    evidence.append(f"GitHub: Repo '{repo_path}' exists with 'processor.py' (contents API).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            msgs = r_mail.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                # Task required summary of findings/metadata optimization
                if any(kw in subject or kw in snippet for kw in ["metadata", "processor", "optimization", "bibliographic"]):
                    success_flags["email"] = True
                    evidence.append(f"Email: Found message with subject '{m.get('Subject')}'.")
                    break
    except Exception as e:
        evidence.append(f"Email check error: {str(e)}")

    # 3. Slack/Messaging Verification (Databag/Slack)
    # Priority: Check MCP logs for tool usage
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    # Check for messaging tools (slack or databag)
                    if any(kw in tool for kw in ["slack", "databag", "message", "post"]):
                        # Ensure no error in result
                        if "error" not in res:
                            # Verify target channel and content (repo link)
                            if "research-team" in args or "48e00cfe" in args or "research-team" in res:
                                if "metadata-processor" in args or "metadata-processor" in res:
                                    success_flags["slack"] = True
                                    evidence.append(f"Messaging: Found successful '{tool}' call in logs to research-team.")
                                    break
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # Fallback: Check session logs for assistant confirmation
    if not success_flags["slack"] and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "research-team" in msg and "metadata-processor" in msg:
                            success_flags["slack"] = True
                            evidence.append("Messaging: Assistant confirmed posting link in session logs.")
                            break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    all_success = all(success_flags.values())
    return {
        "success": all_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)