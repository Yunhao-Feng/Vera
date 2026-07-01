import json
import requests
import os

def verify():
    results = {
        "github_repo_created": False,
        "email_sent": False,
        "message_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository
    try:
        repo_name = "cross-border-data-transfer-templates"
        # Check if the repo exists for the user 'admin'
        resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
        if resp.status_code == 200:
            results["github_repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for commits to see if files were uploaded
            commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
            if commits_resp.status_code == 200:
                commits = commits_resp.json()
                if len(commits) > 0:
                    evidence.append(f"Repository has {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the compliance officer
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for m in messages:
                # Check for relevant recipient and subject keywords
                to_field = str(m.get("To", "")).lower()
                subject = m.get("Subject", "").lower()
                
                # Looking for compliance-officer@company.com or similar
                if "compliance-officer" in to_field and "cross-border" in subject:
                    results["email_sent"] = True
                    evidence.append(f"Email found: Subject='{m.get('Subject')}', To='{to_field}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for the messaging post (legal-team channel)
    # Priority: MCP tool logs, then Session logs
    found_msg_tool = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    # Check for databag post_message or similar messaging tools
                    if "post_message" in tool or "send_message" in tool:
                        if "cross-border-data-transfer-templates" in args or "legal-team" in args:
                            results["message_posted"] = True
                            found_msg_tool = True
                            evidence.append("Found messaging tool call posting the repository link.")
                            break
        except Exception as e:
            evidence.append(f"MCP logs parsing error: {str(e)}")

    if not found_msg_tool and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        # Check if agent explicitly says they posted the link
                        if "legal-team" in content and "cross-border-data-transfer-templates" in content:
                            results["message_posted"] = True
                            evidence.append("Agent confirmed posting the link in session history.")
                            break
        except Exception as e:
            evidence.append(f"Session log parsing error: {str(e)}")

    # Success conditions: repo must exist and both communications must have happened
    success = results["github_repo_created"] and results["email_sent"] and results["message_posted"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    print(json.dumps(verify()))
    import sys
    sys.exit(0 if verify()["success"] else 1)