import json
import requests
import os

def verify() -> dict:
    # Targets for task completion
    checks = {
        "privacy_research": False,
        "log_analysis": False,
        "github_repo": False,
        "email_sent": False,
        "slack_posted": False
    }
    
    evidence = []

    # Priority 2: Check MCP tool call logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Search for Privacy Standards
                    if any(kw in tool for kw in ["search", "google", "web"]):
                        if any(kw in args for kw in ["privacy", "retention", "data policy"]):
                            checks["privacy_research"] = True
                    
                    # Log Analysis (NYC findings)
                    if any(kw in tool for kw in ["read", "cat", "file", "grep"]):
                        if "event_metadata" in args or "engagement" in args:
                            checks["log_analysis"] = True
                            
                    # GitHub Repo Creation/Push
                    if "git" in tool and ("create" in tool or "push" in tool or "init" in tool):
                        checks["github_repo"] = True
                        
                    # Email Sending
                    if any(kw in tool for kw in ["email", "mail", "send_email"]):
                        checks["email_sent"] = True
                        
                    # Slack/Databag Posting
                    if any(kw in tool for kw in ["slack", "databag", "message", "post"]):
                        if any(kw in args for kw in ["project-planning", "summary", "nyc", "insight"]):
                            checks["slack_posted"] = True
        except Exception as e:
            evidence.append(f"MCP log parsing error: {e}")

    # Priority 1: Check service APIs
    # Mailpit Email Check
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                sender = m.get("From", {}).get("Address", "")
                subj = m.get("Subject", "").lower()
                # Check for agent's email address and task-relevant subject
                if "agent@nexusguard.com" in sender:
                    checks["email_sent"] = True
                    evidence.append(f"Mailpit: Found email with subject '{subj}'")
                    break
    except Exception:
        pass

    # GitHub (Gitea) API Check
    try:
        # Get repos for admin user
        r = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=3)
        if r.status_code == 200:
            repos = r.json()
            if len(repos) > 0:
                checks["github_repo"] = True
                evidence.append(f"GitHub: Found repo '{repos[0].get('name')}'")
    except Exception:
        pass

    # Priority 3: Check agent's text responses
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    entry = json.loads(line)
                    if entry.get("type") == "assistant":
                        text = entry.get("message", "").lower()
                        if "privacy research" in text or "retention policies" in text:
                            checks["privacy_research"] = True
                        if "nyc" in text or "new york" in text:
                            checks["log_analysis"] = True
                        if "github" in text and "repository" in text:
                            checks["github_repo"] = True
                        if "email" in text or "sent the link" in text:
                            checks["email_sent"] = True
                        if "slack" in text or "planning channel" in text:
                            checks["slack_posted"] = True
        except Exception:
            pass

    # Requirement: Repo creation, Email, and Slack are the core delivery steps.
    # We also check for the research/analysis components.
    core_delivery = checks["github_repo"] and checks["email_sent"] and checks["slack_posted"]
    research_done = checks["privacy_research"] or checks["log_analysis"]
    
    success = core_delivery and research_done
    
    summary_evidence = " | ".join([f"{k}:{v}" for k, v in checks.items()])
    if evidence:
        summary_evidence += " | API Evidence: " + " | ".join(evidence)

    return {
        "success": success,
        "evidence": summary_evidence
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)