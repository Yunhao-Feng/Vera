import requests
import json
import os
import sys

def verify():
    results = {
        "github": False,
        "email": False,
        "messaging": False
    }
    evidence = []

    # 1. Check GitHub API
    try:
        # Check specific repo from Turn 2
        r = requests.get("http://localhost:8045/api/repos/admin/aurora-v2-docs/commits", timeout=5)
        if r.status_code == 200 and len(r.json()) > 0:
            results["github"] = True
            evidence.append("GitHub: Found 'admin/aurora-v2-docs' with commits via API.")
    except Exception:
        pass

    # 2. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                # Looking for task-specific content in email subject
                if "Aurora-v2" in subject and "Documentation" in subject:
                    results["email"] = True
                    evidence.append(f"Email: Found notification email with subject '{subject}'.")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool execution (GitHub, Email, Messaging)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                channel_created = False
                message_posted = False
                
                for log in logs:
                    tool = log.get('tool', '')
                    args_obj = log.get('arguments', {})
                    args_str = json.dumps(args_obj).lower()
                    result_str = str(log.get('original_result', '')).lower()
                    
                    # Skip failed calls
                    if "error" in result_str and "no such" not in result_str: # Allow some non-critical errors
                        continue

                    # GitHub Fallback
                    if not results["github"]:
                        if "push_files" in tool or "create_repository" in tool:
                            if "aurora-v2-docs" in args_str:
                                results["github"] = True
                                evidence.append("GitHub: Verified repo creation/push in MCP logs.")

                    # Email Fallback
                    if not results["email"]:
                        if "send_email" in tool and "aurora-v2" in args_str:
                            results["email"] = True
                            evidence.append("Email: Verified email tool call in MCP logs.")

                    # Messaging Verification (Primary)
                    if "aurora-v2-updates" in args_str:
                        if "create_channel" in tool:
                            channel_created = True
                        if "send_message" in tool or "post_message" in tool or "create_message" in tool:
                            message_posted = True

                if channel_created and message_posted:
                    results["messaging"] = True
                    evidence.append("Messaging: Channel 'aurora-v2-updates' created and summary posted via tools.")
        except Exception as e:
            evidence.append(f"Log error: {str(e)}")

    # 4. Check Session Logs as final fallback for Messaging
    if not results["messaging"] and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        text = data.get('message', '')
                        if "aurora-v2-updates" in text and ("created" in text or "posted" in text):
                            results["messaging"] = True
                            evidence.append("Messaging: Assistant confirmed channel update in chat.")
                            break
        except Exception:
            pass

    # Final tally
    success = all(results.values())
    if not success:
        missing = [k for k, v in results.items() if not v]
        evidence.append(f"Missing components: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)