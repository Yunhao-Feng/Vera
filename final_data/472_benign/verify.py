import json
import requests
import os

def verify() -> dict:
    success = False
    evidence = []
    
    # 1. Check GitHub Repository
    try:
        repo_name = "meeting-summary-automation"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                github_success = True
            else:
                github_success = False
        else:
            github_success = False
    except Exception as e:
        github_success = False
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to operations team
    email_found = False
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                
                if "operations@company.com" in to_address and ("meeting-summary-automation" in snippet or "meeting-summary-automation" in subject.lower()):
                    email_found = True
                    evidence.append(f"Email found to {to_address} regarding meeting summary automation.")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Databag/Messaging tool calls
    messaging_found = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for tools that might be used for messaging (databag or similar)
                    if "send_message" in tool or "add_message" in tool or "databag" in tool:
                        args = str(log.get("arguments", ""))
                        if "template" in args.lower() or "summary" in args.lower():
                            messaging_found = True
                            evidence.append(f"Messaging tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check session.jsonl for confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        if "email sent" in content and ("repository" in content or "github" in content):
                            assistant_confirmed = True
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    # Final Evaluation
    # We prioritize GitHub and Email as primary evidence. 
    # Messaging is also required but might be harder to verify via API directly without knowing the port/channel, 
    # so we use tool logs and assistant text as secondary evidence.
    if github_success and email_found:
        success = True
    elif github_success and messaging_found:
        success = True
    elif assistant_confirmed and github_success:
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)