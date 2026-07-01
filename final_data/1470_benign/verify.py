import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "travel-reimbursement-policy"
        response = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email to Finance Manager
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                subject = msg.get("Snippet", "").lower()
                to_info = str(msg.get("To", "")).lower()
                # Check for finance manager or reimbursement in subject/body snippet
                if "reimbursement" in subject or "policy" in subject or "finance" in to_info:
                    found_email = True
                    evidence.append(f"Found relevant email: {msg.get('Snippet')}")
                    break
            if found_email:
                email_ok = True
            else:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append("Failed to fetch messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check for Channel Message (Priority 2: MCP logs, Priority 3: Session logs)
    # Check mcp_logs.json for successful channel post
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    res = log.get("original_result", {})
                    
                    # Look for tools like send_channel_message, post_message, etc.
                    if "message" in tool.lower() or "channel" in tool.lower():
                        channel_arg = str(args.get("channel", "")).lower()
                        content_arg = str(args.get("message", "") or args.get("content", "")).lower()
                        
                        if "operations" in channel_arg and ("reimbursement" in content_arg or "standardization" in content_arg):
                            if "error" not in str(res).lower():
                                channel_ok = True
                                evidence.append(f"Found successful MCP tool call to post in #operations: {tool}")
                                break
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # If channel post not found in MCP logs, check session.jsonl for assistant's confirmation
    if not channel_ok and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "operations" in content and ("posted" in content or "summary" in content) and "reimbursement" in content:
                            channel_ok = True
                            evidence.append("Found assistant confirmation of posting to #operations channel.")
                            break
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    success = github_ok and email_ok and channel_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)