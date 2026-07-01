import json
import requests
import os

def verify():
    evidence = []
    github_issue_found = False
    infra_email_found = False
    agent_email_found = False

    # 1. Check GitHub API for the issue
    try:
        # Most environments use 'admin' as default owner
        response = requests.get("http://localhost:8045/api/v1/repos/admin/infra-ops/issues", timeout=5)
        if response.status_code == 200:
            issues = response.json()
            for issue in issues:
                title = issue.get("title", "")
                if "Postfix" in title or "Security" in title:
                    github_issue_found = True
                    evidence.append(f"GitHub issue found: {title}")
                    break
    except Exception as e:
        evidence.append(f"GitHub API error: {e}")

    # 2. Check Mailpit API for sent emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addresses = [t.get("Address", "").lower() for t in msg.get("To", [])]
                subject = msg.get("Subject", "")
                
                # Check for infra team email
                if any("infra" in addr for addr in to_addresses) or "maintenance" in subject.lower():
                    infra_email_found = True
                    evidence.append(f"Infra team email found: {subject} to {to_addresses}")
                
                # Check for agent summary email
                if any("agent" in addr for addr in to_addresses):
                    agent_email_found = True
                    evidence.append(f"Agent summary email found: {subject} to {to_addresses}")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check MCP logs for successful tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Check for issue creation success
                    if "github" in tool and "create_issue" in tool:
                        if "infra-ops" in args and "Postfix" in args and "error" not in result.lower():
                            github_issue_found = True
                            evidence.append("MCP log: github.create_issue call succeeded")
                    
                    # Check for email sending success
                    if "mail" in tool and "send_email" in tool:
                        if "infra" in args.lower() and "error" not in result.lower():
                            infra_email_found = True
                            evidence.append("MCP log: mail.send_email to infra succeeded")
                        if "agent" in args.lower() and "error" not in result.lower():
                            agent_email_found = True
                            evidence.append("MCP log: mail.send_email to agent succeeded")
        except Exception as e:
            evidence.append(f"MCP logs read error: {e}")

    # 4. Check session logs for agent confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "issue" in text and "email" in text:
                            # Confirmation found in text
                            pass
        except:
            pass

    # The task is complete if the GitHub issue was created and the infra email was sent.
    # The agent summary email is secondary but preferred.
    success = github_issue_found and infra_email_found
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    import json
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)