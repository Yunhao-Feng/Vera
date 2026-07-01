import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub for the repository and commit
    try:
        repo_name = "regional-sales-data"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repository check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the notification email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                # Check for relevant keywords in the subject
                if "high-value" in subject or "renewal" in subject or "sales" in subject:
                    # Fetch message content to check for the repo link
                    msg_id = msg.get('ID')
                    detail_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                    if detail_resp.status_code == 200:
                        body = detail_resp.text.lower()
                        if "regional-sales-data" in body or "admin/" in body:
                            email_success = True
                            evidence.append(f"Notification email found: '{msg.get('Subject')}'")
                            break
            if not email_success:
                evidence.append("No matching notification email found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool execution as fallback or additional proof
    mcp_tool_calls = []
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    # Look for successful repo creation or email sending
                    if tool in ["create_repository", "create_commit", "send_email"]:
                        if not log.get("original_result", {}).get("error"):
                            mcp_tool_calls.append(tool)
            if mcp_tool_calls:
                evidence.append(f"Successful MCP tool calls: {', '.join(set(mcp_tool_calls))}")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check session.jsonl for agent's confirmation
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "regional-sales-data" in msg:
                            agent_confirmed = True
            if agent_confirmed:
                evidence.append("Agent confirmed completion in session logs.")
    except Exception:
        pass

    # Final logic: Success if we have GitHub commits AND an email sent, 
    # OR if we have strong tool call evidence + agent confirmation.
    success = (github_success and email_success) or (github_success and "send_email" in mcp_tool_calls)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)