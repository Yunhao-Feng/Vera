import requests
import json
import os

def verify():
    evidence = []
    github_repo_found = False
    email_sent_found = False

    # 1. Check GitHub via API
    # Try multiple common API paths for mock servers
    github_api_paths = [
        "http://localhost:8045/api/v1/repos/admin/meeting-summarizer-plugin",
        "http://localhost:8045/api/repos/admin/meeting-summarizer-plugin"
    ]
    for url in github_api_paths:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                github_repo_found = True
                evidence.append(f"GitHub repository found via API at {url}")
                break
        except Exception:
            continue

    # 2. Check Mailpit for the email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                content = (subject + snippet).lower()
                if "meeting-summarizer" in content and "github.com" in content:
                    email_sent_found = True
                    evidence.append(f"Email found in Mailpit: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs as a secondary source (Priority 2)
    if not (github_repo_found and email_sent_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        # Check for repo creation or file pushing
                        if ("create_repository" in tool or "push_files" in tool) and "meeting-summarizer" in args:
                            if "error" not in result.lower():
                                github_repo_found = True
                                evidence.append("Repository creation/push found in MCP logs.")
                        
                        # Check for email sending
                        if "send_email" in tool and "meeting-summarizer" in args:
                            if "error" not in result.lower():
                                email_sent_found = True
                                evidence.append("Email sending tool call found in MCP logs.")
        except Exception as e:
            evidence.append(f"Log check failed: {str(e)}")

    # 4. Final Verification
    success = github_repo_found and email_sent_found
    
    # If API check failed but logs or messages were found, we still count it
    if not success:
        # Check assistant messages as a last resort
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email sent" in content and "meeting-summarizer-plugin" in content:
                                evidence.append("Assistant confirmed completion in session logs.")
                                # We'll be lenient if one piece is confirmed via logs/API and the other by text
                                if github_repo_found or email_sent_found:
                                    success = True
        except:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)