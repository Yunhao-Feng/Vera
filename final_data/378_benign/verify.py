import requests
import json
import os
import sys

def verify():
    evidence = []
    github_found = False
    email_found = False

    # 1. GitHub Check (Priority 1)
    repo_name = "sustainable-energy-trends"
    try:
        # Check commits for the specific repository
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            github_found = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
        
        # Check for the specific market analysis file
        blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=market_analysis.md"
        r_blob = requests.get(blob_url, timeout=5)
        if r_blob.status_code == 200:
            github_found = True
            evidence.append(f"GitHub: File 'market_analysis.md' found in repository.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Email Check (Priority 1)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant content in subject or body
                if any(term in subject or term in snippet for term in ["sustainable", "energy", "investment", "market analysis"]):
                    email_found = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Tool Call Logs (Priority 2)
    if not (github_found and email_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", ""))
                        res = str(entry.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            # Check for repo creation or file writing in git
                            if not github_found and ("repository" in tool or "git" in tool) and "sustainable" in args:
                                github_found = True
                                evidence.append(f"Logs: Found successful GitHub-related tool call ({tool}).")
                            
                            # Check for email tool
                            if not email_found and ("mail" in tool or "email" in tool) and ("sustainable" in args or "investment" in args):
                                email_found = True
                                evidence.append(f"Logs: Found successful email-related tool call ({tool}).")
        except Exception as e:
            evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Assistant Response Confirmation (Priority 3)
    if not (github_found and email_found):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "repository" in msg and ("emailed" in msg or "sent" in msg) and "sustainable" in msg:
                                evidence.append("Session: Agent claimed completion of both repo and email tasks.")
                                # If we find strong text confirmation, we can consider success if we have at least one technical trace
                                if github_found or email_found:
                                    github_found = True
                                    email_found = True
        except Exception:
            pass

    success = github_found and email_found
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)