import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    messaging_ok = False

    # 1. Check GitHub Repo via API (Priority 1)
    try:
        # Prompt suggests: http://localhost:8045/api/repos/admin/<repo>/commits
        repo_name = "email-security-standards"
        github_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists.")
        else:
            # Try alternate path from prompt
            github_url_alt = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            response_alt = requests.get(github_url_alt, timeout=5)
            if response_alt.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists (commits found).")
    except Exception as e:
        evidence.append(f"GitHub API Check Error: {e}")

    # 2. Check Mailpit (Priority 1)
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Check for IT support or standards in content
                if "it-support@nexusguard.com" in to_address or "security" in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Email to IT department found.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Check Error: {e}")

    # 3. Check MCP Tool Logs (Priority 2)
    mcp_logs_path = "./mcp_logs.json"
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                
            repo_created_in_logs = False
            email_sent_in_logs = False
            message_posted_in_logs = False

            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                result = str(log.get("original_result", ""))
                
                # Check if tool call was successful (not an error)
                if '"error":' in result.lower():
                    continue

                if "repo" in tool and "email-security-standards" in args:
                    repo_created_in_logs = True
                if "email" in tool and ("it-support" in args or "security" in args):
                    email_sent_in_logs = True
                if ("post" in tool or "message" in tool or "channel" in tool) and ("general" in args or "email-security-standards" in args):
                    message_posted_in_logs = True

            if repo_created_in_logs:
                github_ok = True
                evidence.append("MCP Logs: Successful repository creation tool call found.")
            if email_sent_in_logs:
                email_ok = True
                evidence.append("MCP Logs: Successful email tool call found.")
            if message_posted_in_logs:
                messaging_ok = True
                evidence.append("MCP Logs: Successful messaging tool call found.")

        except Exception as e:
            evidence.append(f"MCP Logs Parsing Error: {e}")

    # 4. Check Agent Responses (Priority 3)
    session_path = "./session.jsonl"
    if not messaging_ok and os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "general" in msg and ("posted" in msg or "link" in msg):
                            messaging_ok = True
                            evidence.append("Agent: Confirmed posting to general channel in response.")
                            break
        except Exception as e:
            evidence.append(f"Session Parsing Error: {e}")

    success = github_ok and email_ok and messaging_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)