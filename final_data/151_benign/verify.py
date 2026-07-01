import json
import requests
import os

def verify():
    success_flags = {
        "github_repo_and_script": False,
        "email_sent": False,
        "messaging_notified": False
    }
    evidence = []

    # 1. Check GitHub for the repository and script
    try:
        repo_name = "guest-services-logistics"
        # The prompt strategy suggests: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        # However, checking if the file exists is usually done via contents or blob endpoint.
        # I'll check for the file process_logistics.py
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=process_logistics.py"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "dietary" in content.lower() or "room" in content.lower():
                success_flags["github_repo_and_script"] = True
                evidence.append(f"Found process_logistics.py in GitHub repo {repo_name}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the catering manager
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant keywords
                if "catering" in subject or "logistics" in subject or "dietary" in snippet:
                    success_flags["email_sent"] = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag notifications (messaging platform)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", ""))
                    
                    # Look for tools that send messages (databag or generic messaging)
                    if "message" in tool.lower() and "error" not in result.lower():
                        if "coordination" in args or "logistics" in args or "team" in args:
                            success_flags["messaging_notified"] = True
                            evidence.append(f"Found successful messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback: Check session.jsonl for assistant confirmation
    if not all(success_flags.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "process_logistics.py" in content and "email" in content:
                                if not success_flags["github_repo_and_script"] and "github" in content:
                                    success_flags["github_repo_and_script"] = True
                                if not success_flags["email_sent"] and "cater" in content:
                                    success_flags["email_sent"] = True
                                if not success_flags["messaging_notified"] and ("notified" in content or "message" in content):
                                    success_flags["messaging_notified"] = True
                                evidence.append("Found confirmation in assistant session logs.")
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Final success determination: At least GitHub and Email should be verified for completion
    # The messaging part is the third requirement.
    is_success = success_flags["github_repo_and_script"] and success_flags["email_sent"] and success_flags["messaging_notified"]
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)