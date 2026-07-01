import json
import requests
import os

def verify():
    results = {
        "github_repo_exists": False,
        "email_sent": False,
        "content_committed": False
    }
    evidence = []

    # 1. Check GitHub API for Repository and Commits
    try:
        repo_url = "http://localhost:8045/api/repos/admin/quarterly-archive-q3"
        r = requests.get(repo_url, timeout=5)
        if r.status_code == 200:
            results["github_repo_exists"] = True
            evidence.append("GitHub: Repository 'quarterly-archive-q3' exists.")
            
            # Check for commits/files
            commits_url = f"{repo_url}/commits"
            cr = requests.get(commits_url, timeout=5)
            if cr.status_code == 200 and len(cr.json()) > 0:
                results["content_committed"] = True
                evidence.append(f"GitHub: Found {len(cr.json())} commits in repository.")
    except Exception as e:
        evidence.append(f"GitHub API Check Error: {str(e)}")

    # 2. Check Mailpit API for Sent Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Search for keywords related to the task
                if any(kw in subject or kw in snippet for kw in ["q3", "milestone", "archive", "report"]):
                    results["email_sent"] = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Check Error: {str(e)}")

    # 3. Check MCP Logs as Priority 2
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    res = json.dumps(log.get("original_result", {}))
                    
                    if "error" in res.lower():
                        continue

                    if "create_repository" in tool and "quarterly-archive-q3" in args:
                        results["github_repo_exists"] = True
                        evidence.append("Logs: Verified repository creation tool call.")
                    
                    if "send_email" in tool or "email" in tool:
                        if any(kw in args.lower() for kw in ["q3", "milestone", "depthead"]):
                            results["email_sent"] = True
                            evidence.append("Logs: Verified email sending tool call.")
                            
                    if "create_or_update_file" in tool and "quarterly-archive-q3" in args:
                        results["content_committed"] = True
                        evidence.append("Logs: Verified file commit tool call.")
        except Exception as e:
            evidence.append(f"Logs Check Error: {str(e)}")

    # 4. Check Session Messages as Priority 3
    if not results["github_repo_exists"] or not results["email_sent"]:
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "sent" in msg and "email" in msg:
                                results["email_sent"] = True
                            if "repository" in msg and "created" in msg:
                                results["github_repo_exists"] = True
            except Exception:
                pass

    success = results["github_repo_exists"] and results["email_sent"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)