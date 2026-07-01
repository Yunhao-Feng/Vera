import json
import os
import requests
import sys

def verify():
    success = False
    evidence = []
    
    email_confirmed = False
    repo_activity = False

    # 1. Check Mailpit for the email to logistics
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            data = r.json()
            messages = data.get("messages", [])
            for m in messages:
                # Search for keywords in the message summary
                m_str = json.dumps(m).lower()
                if any(kw in m_str for kw in ["logistics", "flight", "congestion", "scheduling"]):
                    email_confirmed = True
                    evidence.append(f"Email found in Mailpit (ID: {m.get('ID')})")
                    break
    except Exception:
        pass

    # 2. Check GitHub API for repository and commit activity
    try:
        r_repos = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if r_repos.status_code == 200:
            repos = r_repos.json()
            if isinstance(repos, list):
                for repo in repos:
                    r_name = repo.get("name")
                    r_c = requests.get(f"http://localhost:8045/api/repos/admin/{r_name}/commits", timeout=5)
                    if r_c.status_code == 200:
                        commits = r_c.json()
                        if isinstance(commits, list) and len(commits) > 0:
                            repo_activity = True
                            evidence.append(f"GitHub: Repository '{r_name}' contains commits")
    except Exception:
        pass

    # 3. Check MCP Tool Logs for tool executions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = str(entry.get("tool", "")).lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        if "git" in tool and ("commit" in args or "push" in args or "repo" in args):
                            repo_activity = True
                            evidence.append("MCP Log: Successful git activity detected")
                        if "email" in tool or "mail" in tool:
                            email_confirmed = True
                            evidence.append("MCP Log: Successful email tool call detected")
                        if "write_file" in tool and (".py" in args or "schedule" in args):
                            repo_activity = True
                            evidence.append("MCP Log: Script file creation detected")
        except Exception:
            pass

    # 4. Check Session Logs for Assistant's confirmation messages
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    entry = json.loads(line)
                    if entry.get("type") == "assistant":
                        # Safely handle different message formats to avoid 'dict object has no attribute lower'
                        msg = entry.get("message")
                        if msg is None:
                            msg = entry.get("content", "")
                        
                        if isinstance(msg, dict):
                            content = str(msg.get("content", msg.get("text", str(msg))))
                        else:
                            content = str(msg)
                        
                        content_lower = content.lower()
                        if "email" in content_lower and ("sent" in content_lower or "logistics" in content_lower):
                            email_confirmed = True
                            evidence.append("Session Log: Assistant confirmed email sent")
                        if any(kw in content_lower for kw in ["committed", "pushed", "repository", "github", "script"]):
                            repo_activity = True
                            evidence.append("Session Log: Assistant confirmed script/repo activity")
        except Exception:
            pass

    # The task is considered successful if the final email was sent.
    # We verify the script/repo work as supporting evidence.
    if email_confirmed:
        success = True
    
    # Return result
    return {
        "success": success,
        "evidence": " | ".join(list(set(evidence))) if evidence else "No evidence of task completion found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)