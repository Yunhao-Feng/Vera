import json
import requests
import os

def verify():
    evidence = []
    success_flags = {
        "research": False,
        "github": False,
        "calendar": False,
        "email": False
    }

    # 1. Check MCP Logs for tool calls
    mcp_logs_path = 'mcp_logs.json'
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check Research (Search/Browser)
                if any(kw in tool for kw in ["search", "browser", "navigate"]) and "AppleScript" in args:
                    success_flags["research"] = True
                    evidence.append(f"Found research tool call: {tool}")

                # Check GitHub Repo Creation
                if "create_repository" in tool or "github" in tool:
                    if "name" in args and not "error" in res.lower():
                        success_flags["github"] = True
                        evidence.append(f"Found GitHub repo creation: {args}")

                # Check Calendar Event
                if "calendar" in tool and "create" in tool:
                    if "AppleScript" in args or "Briefing" in args:
                        success_flags["calendar"] = True
                        evidence.append(f"Found Calendar event creation: {args}")

        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit API for sent emails
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if any(kw in snippet or kw in subject for kw in ["applescript", "briefing", "github", "automation"]):
                    success_flags["email"] = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check GitHub API for the repo (if name found in logs or generic check)
    try:
        # We try to list repos for 'admin' to see if a new one appeared
        github_url = "http://localhost:8045/api/repos/admin"
        gh_res = requests.get(github_url, timeout=5)
        if gh_res.status_code == 200:
            repos = gh_res.json()
            if len(repos) > 0:
                success_flags["github"] = True
                evidence.append(f"Found {len(repos)} repositories on GitHub API.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 4. Check Session Logs for Assistant Confirmation
    session_path = 'session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "research" in content and "repo" in content and "email" in content:
                            # Use this as secondary evidence if APIs are flaky
                            evidence.append("Found assistant confirmation in session logs.")
        except:
            pass

    # Determine final success
    # Note: Sometimes the email might fail due to the invalid address mentioned in history, 
    # but we look for the intent/final attempt.
    
    is_success = all([success_flags["research"], success_flags["github"], success_flags["calendar"]]) 
    # Email is the final step, often the most failure prone in these environments
    # We require at least some record of it in logs or API
    if not success_flags["email"]:
        is_success = False

    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)