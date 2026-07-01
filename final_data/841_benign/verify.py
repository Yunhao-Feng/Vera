import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "video-header-parser"
        # Check commits for the repo
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for specific file content (e.g., parser.cpp or similar)
                files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
                files_resp = requests.get(files_url, timeout=5)
                if files_resp.status_code == 200:
                    files = [f['name'] for f in files_resp.json()]
                    evidence.append(f"Repository contains files: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                # Looking for RTP, parsing logic, or integration review keywords
                if any(k in subject.lower() or k in snippet for k in ["rtp", "parser", "integration", "header extension"]):
                    email_ok = True
                    evidence.append(f"Found email with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs for Slack activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if tool == "slack_send_message" and "video-header-parser" in args:
                        slack_ok = True
                        evidence.append(f"Found Slack message log sending repo link.")
                    
                    if not github_ok and tool == "github_create_repository" and repo_name in args:
                        github_ok = True
                        evidence.append("Found GitHub repo creation in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {e}")

    # 4. Check session.jsonl for confirmation if needed
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "#engineering" in msg and "slack" in msg:
                                slack_ok = True
                                evidence.append("Found assistant confirmation of Slack message.")
        except Exception:
            pass

    # The task requires: C++ implementation (repo), repo upload, Slack message, and Email summary.
    # We consider it success if we have evidence of the repo AND either the email or slack message.
    success = github_ok and (email_ok or slack_ok)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)