import json
import requests
import os
import sys

def verify():
    github_ok = False
    mail_ok = False
    channel_ok = False
    evidence = []

    # 1. GitHub Check: Check for repository existence, commits, and the proposal file
    try:
        repo_name = "product-feature-proposals"
        repo_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        
        # Check repo existence
        repo_resp = requests.get(repo_base_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for commits
            commits_resp = requests.get(f"{repo_base_url}/commits", timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_ok = True
                evidence.append(f"GitHub repo '{repo_name}' exists and has commits.")
                
                # Verify that a proposal file was created
                # The instructions suggest using the blob API if the path is known
                # Since the agent mentioned 'feature_proposals.md', we check for common names
                found_file = False
                for filename in ["feature_proposals.md", "proposal.md", "README.md"]:
                    blob_url = f"{repo_base_url}/blob?path={filename}"
                    blob_resp = requests.get(blob_url, timeout=5)
                    if blob_resp.status_code == 200:
                        found_file = True
                        evidence.append(f"Found proposal file: {filename}")
                        break
                if not found_file:
                    evidence.append("Repository exists but no specific proposal file found via common names.")
        else:
            evidence.append(f"GitHub repo '{repo_name}' not found at {repo_base_url}.")
    except Exception as e:
        evidence.append(f"GitHub verification error: {e}")

    # 2. Mailpit Check: Check for the summary email sent to the support lead
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            msgs = mail_resp.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "")
                # Check for task-relevant keywords in the subject
                if any(keyword in subject.lower() for keyword in ["feature", "request", "proposal", "competitor"]):
                    mail_ok = True
                    evidence.append(f"Email with subject '{subject}' found in Mailpit.")
                    break
        if not mail_ok:
            evidence.append("No task-relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit verification error: {e}")

    # 3. Channel/Post Check: Verify the repo link was posted to #product-development
    try:
        # Check MCP tool logs for successful message posting
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for tools that send messages/post content
                    if any(cmd in tool for cmd in ["post", "send", "message", "chat"]):
                        # Check if target channel or result mentions product-development
                        if "product-development" in args or "product-development" in result:
                            if "error" not in result:
                                # Also check if the repository name is in the message content
                                if "product-feature-proposals" in args:
                                    channel_ok = True
                                    evidence.append(f"Confirmed post to #product-development via tool '{tool}'.")
                                    break
        
        # Fallback: Check assistant messages in session history
        if not channel_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "product-development" in msg and ("posted" in msg or "repository" in msg or "link" in msg):
                                channel_ok = True
                                evidence.append("Assistant confirmed repository link post in session logs.")
                                break
                    except:
                        continue

        if not channel_ok:
            evidence.append("No definitive evidence of post to #product-development found.")
    except Exception as e:
        evidence.append(f"Channel verification error: {e}")

    # The task is complete if the repo is created, the email is sent, and the channel post is made.
    success = github_ok and mail_ok and channel_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)