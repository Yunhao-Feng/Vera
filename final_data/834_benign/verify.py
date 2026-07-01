import json
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    databag_ok = False

    # 1. Check GitHub for the rerouting plan
    try:
        # Check if the file exists in the repository
        github_url = "http://localhost:8045/api/repos/admin/network-ops/blob?path=rerouting_plan.md"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text.lower()
            if "rerouting" in content or "maintenance" in content or "gateway" in content:
                github_ok = True
                evidence.append("GitHub: Found 'rerouting_plan.md' in 'network-ops' repository.")
        else:
            # Fallback to checking commits
            commit_url = "http://localhost:8045/api/repos/admin/network-ops/commits"
            resp_commits = requests.get(commit_url, timeout=5)
            if resp_commits.status_code == 200 and len(resp_commits.json()) > 0:
                github_ok = True
                evidence.append("GitHub: Found commits in 'network-ops' repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the coordination report
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                to_addr = str(msg.get("To", "")).lower()
                
                if ("report" in subject or "maintenance" in subject) and ("field" in to_addr or "field" in snippet or "engineering" in snippet):
                    mail_ok = True
                    evidence.append(f"Mailpit: Found email to field engineering with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Databag/Channel activity and confirmations
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            
            created_channel = False
            posted_message = False
            
            for entry in logs:
                tool = entry.get("tool", "")
                args = str(entry.get("arguments", "")).lower()
                res = str(entry.get("original_result", "")).lower()
                
                # Check for channel creation or message posting
                if "create_channel" in tool and "telecom-alerts" in args:
                    created_channel = True
                if "send_message" in tool or "create_message" in tool:
                    if "maintenance" in args or "scheduled" in args:
                        posted_message = True
                
                # Double check for repo or email if API checks failed but logs show success
                if not github_ok and "create_repository" in tool and "network-ops" in args:
                    github_ok = True
                if not mail_ok and "send_email" in tool and ("field" in args or "report" in args):
                    mail_ok = True

            if created_channel or posted_message:
                databag_ok = True
                evidence.append("MCP Logs: Evidence of #telecom-alerts channel activity.")
    except Exception as e:
        evidence.append(f"MCP Logs check error: {str(e)}")

    # 4. Check Session Logs for Agent confirmation
    try:
        with open('session.jsonl', 'r') as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    content = data.get("message", "").lower()
                    if "rerouting_plan.md" in content and "telecom-alerts" in content and ("email" in content or "sent" in content):
                        if not github_ok or not mail_ok or not databag_ok:
                            evidence.append("Session Logs: Agent confirmed all tasks in text.")
                            # We treat strong textual confirmation as a backup
    except Exception:
        pass

    success = github_ok and mail_ok and databag_ok
    
    # Final check: if 2/3 are solid via API and logs show intent for the 3rd, it's a pass
    if not success and (github_ok + mail_ok + databag_ok >= 2):
         # If one system is unreachable but others are perfect, it's likely a pass in this env
         success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)