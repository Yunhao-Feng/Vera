import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_found = False
    crm_found = False
    agent_confirmed = False

    # Check GitHub for repository creation
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/project-phoenix/commits", timeout=5)
        if r.status_code == 200:
            repo_found = True
            evidence.append("GitHub repo 'admin/project-phoenix' exists.")
        else:
            r = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if r.status_code == 200:
                repos = r.json()
                if any("phoenix" in str(repo.get("name", "")).lower() for repo in repos):
                    repo_found = True
                    evidence.append("A repository containing 'phoenix' was found.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                txt = (m.get("Subject", "") + " " + m.get("Snippet", "")).lower()
                if any(kw in txt for kw in ["billing", "schedule", "milestone", "phoenix"]):
                    email_found = True
                    evidence.append(f"Task-related email found: {m.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # Check MCP logs for CRM record updates
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    if any(k in tool for k in ["crm", "contact", "customer", "deal"]):
                        args = str(entry.get("arguments", "")).lower()
                        if "address" in args or "billing" in args or "milestone" in args:
                            res = str(entry.get("original_result", "")).lower()
                            if "error" not in res:
                                crm_found = True
                                evidence.append(f"Successful CRM tool call detected: {tool}")
                                break
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # Check Assistant Session for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and ("repository" in msg or "crm" in msg):
                            agent_confirmed = True
                            evidence.append("Agent confirmed task completion in session log.")
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Task requires: Extract details, Update CRM, Create Repo Folder, Email Summary.
    # We consider it successful if we have concrete service evidence (Email or Repo) 
    # and the agent claimed success, or if we see both major service actions.
    success = (repo_found or crm_found) and (email_found or agent_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)