import requests
import json
import os

def verify():
    success_email = False
    success_repo = False
    success_backup = False
    evidence = []

    # 1. Check Mailpit for confirmation email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subj = m.get("Subject", "").lower()
                to = str(m.get("To", "")).lower()
                # Task requires email to engineering lead Sarah Chen
                if "sarah" in to or "sarah" in subj or "maintenance" in subj or "backup" in subj:
                    success_email = True
                    evidence.append(f"Mailpit: Confirmation email found (Subject: {m.get('Subject')})")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check GitHub (Gitea) for repository and logs
    # We check several possible owner/repo combinations based on turn history
    repo_paths = ["admin/ops-logs", "infrastructure/ops-logs", "ops-logs"]
    for path in repo_paths:
        try:
            # Try to fetch file content directly
            file_url = f"http://localhost:8045/api/repos/{path}/blob?path=MAINTENANCE.md"
            r = requests.get(file_url, timeout=5)
            if r.status_code == 200:
                success_repo = True
                evidence.append(f"GitHub: MAINTENANCE.md found in {path}")
                break
            
            # Or check for commits if file isn't found directly
            commit_url = f"http://localhost:8045/api/repos/{path}/commits"
            r = requests.get(commit_url, timeout=5)
            if r.status_code == 200 and len(r.json()) > 0:
                success_repo = True
                evidence.append(f"GitHub: Commits found in {path}")
                break
        except:
            continue

    # 3. Check MCP logs for tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    
                    # Look for pg_dump simulation
                    if "pg_dump" in args or "pg_dump" in res:
                        success_backup = True
                        evidence.append("MCP: pg_dump activity detected")
                    
                    # Look for email tool call
                    if "send_email" in tool and ("Sarah" in args or "Sarah" in res or "lead" in args):
                        success_email = True
                        evidence.append("MCP: send_email tool called for Sarah Chen")
                        
                    # Look for repo/file creation
                    if ("create_repository" in tool or "create_file" in tool) and "ops-logs" in args:
                        success_repo = True
                        evidence.append("MCP: Repository/file tool called for ops-logs")
        except Exception as e:
            evidence.append(f"MCP log read error: {str(e)}")

    # 4. Check Session logs for assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "")
                        if "email" in content.lower() and "sent" in content.lower() and "Sarah" in content:
                            success_email = True
                        if "backup" in content.lower() and ("complete" in content.lower() or "successful" in content.lower()):
                            success_backup = True
        except:
            pass

    # Final Success Condition:
    # Must have sent the email AND (updated the repo OR performed the backup)
    is_success = success_email and (success_repo or success_backup)
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)