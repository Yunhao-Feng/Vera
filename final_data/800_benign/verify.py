import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the ground operations log
    repo = "ground-crew-ops"
    file_path = "ground_ops_log.txt"
    github_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
    
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "AX78" in content and "B12" in content and "Delayed" in content:
                github_success = True
                evidence.append(f"Found log in GitHub repository '{repo}' with content: {content[:100]}...")
            else:
                evidence.append(f"Found log in GitHub but content didn't match AX78/B12/Delayed. Content: {content[:100]}")
        else:
            evidence.append(f"GitHub file not found or error: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to the terminal manager
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "")
                subject = msg.get("Subject", "")
                # Check for AX78 in subject or snippet
                if "AX78" in subject or "AX78" in snippet:
                    email_success = True
                    evidence.append(f"Found email regarding AX78. Subject: {subject}")
                    break
            if not email_success:
                evidence.append("No email found regarding flight AX78 in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned error: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs for internal portal tool usage if needed, 
    # but the task requires the final state (GitHub + Email).
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        if "AX78" in args and tool in ["search_flights", "get_flight_details"]:
                            evidence.append(f"Found flight info tool call: {tool}")
                            # If GitHub/Mail failed but tool was used, we still fail, but it's good context.
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)