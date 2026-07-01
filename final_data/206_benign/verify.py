import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False
    mcp_logs_success = False

    # 1. Check GitHub API
    try:
        repo_name = "profile-visibility-guide"
        # Check commits for the repository
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit API
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "profile-visibility-guide" in snippet or "profile-visibility-guide" in subject:
                    email_success = True
                    evidence.append("Email regarding the repository found in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Tool Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            found_repo_call = False
            found_email_call = False
            found_channel_call = False
            found_post_call = False

            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                if "error" not in res.lower():
                    if "create_repository" in tool and "profile-visibility-guide" in args:
                        found_repo_call = True
                    if "send_email" in tool and ("sjenkins" in args or "sarah" in args.lower() or "profile-visibility" in args):
                        found_email_call = True
                    if "create_channel" in tool and "team-updates" in args:
                        found_channel_call = True
                    if "send_message" in tool and ("highlight" in args.lower() or "strategy" in args.lower()):
                        found_post_call = True

            if found_repo_call and found_email_call and found_channel_call and found_post_call:
                mcp_logs_success = True
                evidence.append("MCP logs confirm repo creation, email sending, channel creation, and highlights posting.")
            elif found_repo_call or found_email_call or found_channel_call or found_post_call:
                evidence.append(f"Partial MCP log evidence: Repo:{found_repo_call}, Email:{found_email_call}, Channel:{found_channel_call}, Post:{found_post_call}")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session Logs
    session_confirmation = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "")
                        if isinstance(content, dict):
                            content = str(content.get("content", ""))
                        else:
                            content = str(content)
                        
                        content_lower = content.lower()
                        if "team-updates" in content_lower and "highlight" in content_lower:
                            session_confirmation = True
                            evidence.append("Assistant confirmed creating team-updates channel and posting highlights.")
    except Exception as e:
        evidence.append(f"Session log check failed: {e}")

    # Final Success Condition: At least two major components verified or MCP log completeness
    success = (github_success and email_success) or mcp_logs_success or (github_success and session_confirmation)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)