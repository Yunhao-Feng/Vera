import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and File
    try:
        # Check if the repo exists by looking at commits
        repo_name = "ethics-research-logs"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Try to verify content of a markdown file in the repo
            # Since the filename isn't explicit, we look for any .md file
            files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            files_resp = requests.get(files_url, timeout=5)
            if files_resp.status_code == 200:
                files = files_resp.json()
                md_files = [f['path'] for f in files if f['name'].endswith('.md')]
                if md_files:
                    evidence.append(f"Found markdown file: {md_files[0]}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the research partner email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "crispr" in subject or "ethics" in subject or "crispr" in snippet:
                    email_ok = True
                    evidence.append(f"Found summary email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Slack via MCP logs (or Databag if relevant)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for slack or messaging tool calls
                    if ("slack" in tool or "post" in tool or "message" in tool) and "error" not in result:
                        if "ethics-research-logs" in args:
                            slack_ok = True
                            evidence.append(f"Found Slack post call in MCP logs mentioning the repository.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Fallback: Assistant's response in session.jsonl
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "slack" in msg and "posted" in msg:
                                slack_ok = True
                                evidence.append("Found assistant confirmation of Slack post.")
                                break
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)