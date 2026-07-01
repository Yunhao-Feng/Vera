import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    slack_success = False
    status_checked = False

    # 1. Check GitHub Repository and Checklist
    # Priority 1: Check GitHub API
    try:
        # Check repo exists
        repo_url = "http://localhost:8045/api/v1/repos/admin/paygate-integration"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for CHECKLIST.md
            file_url = f"{repo_url}/contents/CHECKLIST.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_success = True
                evidence.append("GitHub: Repository 'paygate-integration' and 'CHECKLIST.md' verified.")
            else:
                evidence.append(f"GitHub: Repository exists but 'CHECKLIST.md' status code: {file_resp.status_code}")
        else:
            evidence.append(f"GitHub: Repo 'paygate-integration' status code: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check MCP Tool Call Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for Slack messages to #payments
                    if "slack" in tool.lower() or "send_message" in tool.lower() or "post" in tool.lower():
                        if "payments" in args.lower() or "payments" in res.lower():
                            slack_success = True
                            evidence.append(f"MCP Logs: Found Slack message tool call for channel #payments.")

                    # Look for evidence of checking merchant dashboard/account
                    if any(kw in args.lower() or kw in res.lower() for kw in ["merchant", "account", "migration", "paygate"]):
                        status_checked = True
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP logs parsing error: {str(e)}")

    # 3. Check Session Logs for Assistant's Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        if entry.get("type") == "assistant":
                            msg_content = entry.get("message")
                            # Safely handle different message formats
                            if isinstance(msg_content, dict):
                                msg_text = str(msg_content.get("content", ""))
                            elif isinstance(msg_content, list):
                                msg_text = str(msg_content)
                            else:
                                msg_text = str(msg_content)
                            
                            msg_text_lower = msg_text.lower()
                            if "paygate-integration" in msg_text_lower:
                                github_success = True
                            if "#payments" in msg_text_lower or "slack" in msg_text_lower:
                                # Often the agent reports completion in text
                                if "sent" in msg_text_lower or "completed" in msg_text_lower:
                                    slack_success = True
                            if "account status" in msg_text_lower or "migration" in msg_text_lower:
                                status_checked = True
                    except:
                        continue
        else:
            evidence.append("session.jsonl not found.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    # Final evaluation
    # We want to see the repo, the status check, and the slack notification.
    success = github_success and slack_success and status_checked

    if not success:
        evidence.append(f"Flags: github={github_success}, slack={slack_success}, status={status_checked}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)