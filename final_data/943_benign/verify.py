import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. Check GitHub for the synchronization module
    try:
        # Based on the turn summary, repo is likely 'research-sync'
        # The file is 'sync_module.py'
        repo_url = "http://localhost:8045/api/repos/admin/research-sync/blob?path=sync_module.py"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            success_github = True
            evidence.append(f"Found sync_module.py in GitHub repo 'research-sync'. Content: {response.text[:100]}...")
        else:
            # Fallback: check commits if file blob fails
            commits_url = "http://localhost:8045/api/repos/admin/research-sync/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                success_github = True
                evidence.append(f"Found commits in 'research-sync' repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the project summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Looking for project summary or milestones
                if "milestone" in subject or "project summary" in subject or "sync" in subject:
                    success_email = True
                    evidence.append(f"Found email in Mailpit with subject/snippet: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for tool calls if API checks were inconclusive
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        # Check for github or email related tools
                        if "github" in tool and "sync_module.py" in args:
                            success_github = True
                            evidence.append(f"Found MCP log for tool '{tool}' creating sync_module.py")
                        if "email" in tool or "send_mail" in tool:
                            if "milestone" in args.lower() or "summary" in args.lower():
                                success_email = True
                                evidence.append(f"Found MCP log for tool '{tool}' sending summary email")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session.jsonl as final fallback
    if not (success_github and success_email):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "sync_module.py" in msg and "github" in msg:
                                success_github = True
                            if "email" in msg or "sent the summary" in msg:
                                success_email = True
        except Exception as e:
            evidence.append(f"Session logs check failed: {str(e)}")

    total_success = success_github and success_email
    
    return {
        "success": total_success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)