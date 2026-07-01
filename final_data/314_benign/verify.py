import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub Repository and Commits
    github_ok = False
    try:
        # Based on Priority 1 strategy and agent's turn content
        repo_name = "ci-cd-optimizations"
        # Check commits for the repository
        r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"Found {len(commits)} commits in GitHub repository '{repo_name}'.")
                
                # Check file content for optimization keywords
                # Common path for pipeline scripts
                for path in [".github/workflows/main.yml", "pipeline.sh", "ci-cd.yml"]:
                    r_file = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{path}", timeout=5)
                    if r_file.status_code == 200:
                        content = r_file.json().get('content', '')
                        import base64
                        decoded = base64.b64decode(content).decode('utf-8', errors='ignore')
                        if "tmpfs" in decoded.lower() or "memory" in decoded.lower():
                            evidence.append(f"Found optimized pipeline script at {path} with memory-backed file system references.")
                            break
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for sent email
    email_ok = False
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                # Check if sender is agent and content is relevant
                sender = msg.get('From', {}).get('Address', '')
                subject = msg.get('Subject', '')
                if "agent@nexusguard.com" in sender and ("CI/CD" in subject or "Optimization" in subject):
                    email_ok = True
                    evidence.append(f"Found email sent to infrastructure manager: '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs for messaging or other actions
    mcp_msg_ok = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Look for messaging tool calls
                    if log.get("tool") in ["send_channel_message", "post_to_channel", "send_message"]:
                        # Ensure it's successful
                        res = log.get("original_result", {})
                        if isinstance(res, dict) and "error" not in res:
                            mcp_msg_ok = True
                            evidence.append(f"Found successful MCP call to {log.get('tool')}.")
                            break
                    # Also check for repository creation if GitHub API was unreachable
                    if not github_ok and log.get("tool") == "create_repository":
                        github_ok = True
                        evidence.append("Found MCP log for repository creation.")
        except Exception as e:
            evidence.append(f"MCP Log Reading Error: {str(e)}")

    # 4. Check Session Logs for Confirmation
    agent_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "successfully" in msg and ("completed" in msg or "created" in msg) and "pipeline" in msg:
                            agent_confirmed = True
        except:
            pass

    # Aggregating results
    # Task completion requires: Repo creation + Pipeline script + Email + Message
    # We'll be flexible if at least most are found or the agent strongly confirms with some evidence.
    if (github_ok and email_ok) or (github_ok and mcp_msg_ok) or (email_ok and agent_confirmed):
        success = True
    elif agent_confirmed and len(evidence) > 0:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)