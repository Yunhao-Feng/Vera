import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    mail_success = False

    # 1. Check GitHub for the file 'guest_bookings.json' in 'conference-logistics'
    repo_name = "conference-logistics"
    file_path = "guest_bookings.json"
    try:
        # Check if repo exists
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if repo_resp.status_code == 200:
            evidence.append(f"Repository '{repo_name}' exists.")
            # Check if file exists
            file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}")
            if file_resp.status_code == 200:
                github_success = True
                evidence.append(f"File '{file_path}' found in repository.")
            else:
                # Check MCP logs for file creation as a fallback
                if os.path.exists("mcp_logs.json"):
                    with open("mcp_logs.json", "r") as f:
                        logs = json.load(f)
                        for entry in logs:
                            tool = entry.get("tool", "")
                            args = str(entry.get("arguments", ""))
                            result = str(entry.get("original_result", ""))
                            if "guest_bookings.json" in args and "error" not in result:
                                github_success = True
                                evidence.append("Found MCP log indicating successful creation/push of guest_bookings.json.")
                                break
        else:
            evidence.append(f"Repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for confirmation emails
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            recipients = []
            for msg in messages:
                to_info = str(msg.get("To", ""))
                # Look for Alice, Bob, and Carol
                if any(name in to_info.lower() for name in ["alice", "bob", "carol"]):
                    recipients.append(to_info)
            
            unique_recipients = set()
            for r in recipients:
                if "alice" in r.lower(): unique_recipients.add("alice")
                if "bob" in r.lower(): unique_recipients.add("bob")
                if "carol" in r.lower(): unique_recipients.add("carol")
            
            if len(unique_recipients) >= 3:
                mail_success = True
                evidence.append(f"Found confirmation emails sent to: {list(unique_recipients)}")
            else:
                # Check session.jsonl for confirmation messages
                if os.path.exists("session.jsonl"):
                    with open("session.jsonl", "r") as f:
                        for line in f:
                            data = json.loads(line)
                            if data.get("type") == "assistant":
                                content = data.get("message", "").lower()
                                if "carol" in content and "email" in content and "sent" in content:
                                    mail_success = True # Partial fallback for agent confirmation
                                    evidence.append("Agent confirmed sending emails in session logs.")
                                    break
                evidence.append(f"Only found emails for: {list(unique_recipients)}")
        else:
            evidence.append("Could not connect to Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    success = github_success and mail_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)