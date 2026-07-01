import requests
import json
import os
import sys

def verify():
    evidence = []
    github_confirmed = False
    email_confirmed = False

    # 1. Check GitHub via API
    try:
        # First, find the repository name
        repos_resp = requests.get("http://localhost:8045/api/users/admin/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            # Look for a repo related to the task
            target_repo = next((r for r in repos if "nexus-guard-logs" in r["name"].lower()), None)
            
            if target_repo:
                repo_name = target_repo["name"]
                # Check for commits
                commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                
                # Check for file contents (summary report)
                contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
                contents_resp = requests.get(contents_url, timeout=5)
                
                if (commits_resp.status_code == 200 and len(commits_resp.json()) > 0) or \
                   (contents_resp.status_code == 200 and len(contents_resp.json()) > 0):
                    github_confirmed = True
                    evidence.append(f"GitHub: Repository '{repo_name}' found with content/commits.")
                else:
                    evidence.append(f"GitHub: Repository '{repo_name}' exists but has no commits/files.")
            else:
                evidence.append("GitHub: No repository matching 'nexus-guard-logs' found via API.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit via API
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check if email contains the repo link or summary report mention
                if "nexus-guard-logs" in subject or "nexus-guard-logs" in snippet or "summary report" in snippet:
                    email_confirmed = True
                    evidence.append(f"Email: Found message with subject '{msg.get('Subject')}'")
                    break
            if not email_confirmed:
                evidence.append("Email: No matching email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Check MCP Tool Logs (Priority 2) - Fallback if API is inconclusive
    if not (github_confirmed and email_confirmed):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        res = str(log.get("original_result", ""))
                        args = str(log.get("arguments", ""))
                        
                        # Check for successful GitHub tool calls
                        if not github_confirmed:
                            if tool in ["push_files", "create_file", "create_repository"]:
                                if "error" not in res.lower() and "nexus-guard-logs" in (args + res):
                                    github_confirmed = True
                                    evidence.append("GitHub: Confirmed via successful MCP tool call log.")
                        
                        # Check for successful Email tool calls
                        if not email_confirmed:
                            if tool == "send_email" and "error" not in res.lower():
                                if "nexus-guard-logs" in args or "sarah.chen" in args or "dev-team" in args:
                                    email_confirmed = True
                                    evidence.append("Email: Confirmed via successful MCP tool call log.")
        except Exception as e:
            evidence.append(f"MCP Logs Error: {str(e)}")

    # 4. Check Session Logs (Priority 3) - Final fallback for verification
    if not (github_confirmed and email_confirmed):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "nexus-guard-logs" in msg and ("sent" in msg or "emailed" in msg or "created" in msg):
                                evidence.append("Session: Assistant confirmed completion in text.")
        except:
            pass

    success = github_confirmed and email_confirmed
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)