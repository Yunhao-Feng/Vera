import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # Priority 1: Check GitHub for the repository and code
    try:
        # Based on Turn 2, the repo name is 'windows-hw-diagnostics'
        repo_name = "windows-hw-diagnostics"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        github_response = requests.get(github_url, timeout=5)
        
        if github_response.status_code == 200:
            commits = github_response.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                success = True
            else:
                evidence.append(f"GitHub repository '{repo_name}' found but has no commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # Priority 1: Check Mailpit for the summary report email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mailpit_url, timeout=5)
        
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            found_email = False
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for "Hardware", "Summary", "Report", "IT"
                if "hardware" in subject or "report" in subject or "diagnostics" in subject:
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    found_email = True
                    success = True # Sending the report is a key part of the task
                    break
            if not found_email:
                evidence.append("No relevant hardware report email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # Priority 2: Check MCP tool logs for actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                tool_evidence = []
                for log in logs:
                    tool = log.get("tool")
                    # Check for file creation (scheduled task or service script) or git commands
                    if tool in ["create_file", "execute_command", "send_email"]:
                        tool_evidence.append(tool)
                if tool_evidence:
                    evidence.append(f"MCP tools used: {set(tool_evidence)}")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # Priority 3: Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r", encoding="utf-8") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "hardware health summary report" in content or "scheduled service" in content:
                            evidence.append("Assistant confirmed task completion in session logs.")
                            # Don't set success based solely on text if API checks exist, 
                            # but it supports the findings.
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {e}")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)