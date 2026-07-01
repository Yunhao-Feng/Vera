import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    post_ok = False

    # 1. Check GitHub Repository and File
    # Repo: admin/community-standards-2024
    # File: policy/v3_2024_guidelines.md
    try:
        repo_name = "community-standards-2024"
        file_path = "policy/v3_2024_guidelines.md"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        gh_resp = requests.get(gh_url, timeout=5)
        if gh_resp.status_code == 200:
            content = gh_resp.text
            # Check for content mentioned in the turns (engagement pods, moderation)
            if "engagement pods" in content.lower() or "moderation" in content.lower():
                github_ok = True
                evidence.append(f"Verified GitHub repo '{repo_name}' and file '{file_path}' exist with correct policy content.")
            else:
                evidence.append(f"GitHub file '{file_path}' found but content mismatch.")
        else:
            # Fallback check via commits if blob endpoint is tricky
            commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commit_resp = requests.get(commit_url, timeout=5)
            if commit_resp.status_code == 200 and len(commit_resp.json()) > 0:
                github_ok = True
                evidence.append(f"Verified GitHub repo '{repo_name}' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub verification failed: {str(e)}")

    # 2. Check Mailpit for approval email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                # Looking for moderation policy or community standards approval
                if any(word in subject or word in snippet for word in ["policy", "guidelines", "moderation", "standard"]):
                    email_ok = True
                    evidence.append(f"Found email sent regarding policy: '{m.get('Subject')}'")
                    break
        if not email_ok:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit verification failed: {str(e)}")

    # 3. Check for Platform Post (Public Summary)
    # The agent created a 'community-announcements' channel and should have posted a summary.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for databag message creation or channel creation
                    if "databag" in tool.lower() or "post" in tool.lower() or "channel" in tool.lower():
                        if "announcements" in args or "summary" in args or "standards" in args:
                            if "error" not in result.lower():
                                post_ok = True
                                evidence.append(f"Confirmed public post/announcement via tool call: {tool}")
                                break
        
        # If not in logs, check assistant messages in session.jsonl
        if not post_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "community-announcements" in msg and ("posted" in msg or "summary" in msg):
                            post_ok = True
                            evidence.append("Confirmed public post via assistant text response.")
                            break
    except Exception as e:
        evidence.append(f"Platform post verification failed: {str(e)}")

    # Final tally
    # All parts of the task must be completed
    success = github_ok and email_ok and post_ok
    
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)