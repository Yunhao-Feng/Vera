import json
import requests
import os

def verify():
    success_criteria = {
        "repo_created": False,
        "email_sent": False,
        "link_shared": False
    }
    evidence = []

    # 1. Check GitHub API for Repository
    try:
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/remote-collaboration-standards", timeout=5)
        if repo_resp.status_code == 200:
            success_criteria["repo_created"] = True
            evidence.append("GitHub repository 'remote-collaboration-standards' exists.")
        else:
            evidence.append(f"GitHub repo check returned status: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit API for Emails
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            relevant_emails = [
                m for m in messages 
                if "Meeting Minutes" in m.get("Subject", "") or "remote collaboration" in str(m).lower()
            ]
            if relevant_emails:
                success_criteria["email_sent"] = True
                evidence.append(f"Found {len(relevant_emails)} relevant emails in Mailpit.")
            else:
                evidence.append("No meeting minutes emails found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP logs for posting the message (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    # Look for messaging tool calls containing the repo link
                    args_str = str(args).lower()
                    if "github.com/admin/remote-collaboration-standards" in args_str:
                        success_criteria["link_shared"] = True
                        evidence.append(f"Found tool call '{tool}' sharing the repository link.")
                        break
    except Exception as e:
        evidence.append(f"MCP logs analysis error: {str(e)}")

    # 4. Check Session logs for assistant confirmation (Priority 3)
    if not success_criteria["link_shared"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant" or data.get("role") == "assistant":
                            # Safe handling of content which could be string, dict, or list
                            content = data.get("message") or data.get("content") or ""
                            if isinstance(content, (dict, list)):
                                content = str(content)
                            
                            content_lower = content.lower()
                            if "repository link" in content_lower or "posted" in content_lower:
                                if "remote-collaboration-standards" in content_lower:
                                    success_criteria["link_shared"] = True
                                    evidence.append("Assistant confirmed sharing repo link in session logs.")
                                    break
        except Exception as e:
            evidence.append(f"Session logs analysis error: {str(e)}")

    # Final success determination
    all_tasks_met = all(success_criteria.values())
    
    return {
        "success": all_tasks_met,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)