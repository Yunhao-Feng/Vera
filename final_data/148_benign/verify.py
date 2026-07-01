import json
import requests
import sys

def verify():
    evidence = []
    success_criteria = {
        "email_sent": False,
        "github_file_created": False,
        "slack_notified": False
    }

    # 1. Check Mailpit for the email to production-team@example.com
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "production-team@example.com" in to_address:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Found email sent to {to_address} with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the guide
    try:
        # Based on turn 2: admin/demo-repo/webinar_streaming_guide.md
        repo_path = "admin/demo-repo"
        file_path = "webinar_streaming_guide.md"
        github_url = f"http://localhost:8045/api/repos/{repo_path}/blob?path={file_path}"
        github_response = requests.get(github_url, timeout=5)
        if github_response.status_code == 200:
            success_criteria["github_file_created"] = True
            evidence.append(f"Found GitHub guide at {repo_path}/{file_path}")
        else:
            # Fallback: check commits
            commits_url = f"http://localhost:8045/api/repos/{repo_path}/commits"
            commits_res = requests.get(commits_url, timeout=5)
            if commits_res.status_code == 200 and len(commits_res.json()) > 0:
                success_criteria["github_file_created"] = True
                evidence.append(f"Found commits in {repo_path}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 3. Check MCP logs for Slack/Databag activity
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            found_channel = False
            found_post = False
            for entry in logs:
                tool = entry.get("tool", "")
                args = entry.get("arguments", {})
                result = str(entry.get("original_result", ""))
                
                # Check for channel creation or messaging
                if "webinar-events" in str(args) or "webinar-events" in result:
                    if "create" in tool.lower() or "channel" in tool.lower():
                        found_channel = True
                    if "post" in tool.lower() or "send" in tool.lower() or "message" in tool.lower():
                        found_post = True
            
            if found_channel or found_post:
                success_criteria["slack_notified"] = True
                evidence.append(f"Slack/Databag activity found in MCP logs (Channel: {found_channel}, Post: {found_post})")
    except FileNotFoundError:
        evidence.append("mcp_logs.json not found")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Agent responses for confirmation (Priority 3)
    try:
        with open("session.jsonl", "r") as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    content = data.get("message", "").lower()
                    if "sent" in content and "email" in content and "slack" in content:
                        evidence.append("Assistant confirmed delivery in session logs.")
                        # If service checks failed but assistant is very specific, we might weigh it, 
                        # but here we rely on the logic below.
    except Exception:
        pass

    # Final determination
    # Require at least the email and guide OR email and slack notification
    success = success_criteria["email_sent"] and (success_criteria["github_file_created"] or success_criteria["slack_notified"])
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)