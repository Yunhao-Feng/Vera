import json
import requests
import sys

def verify():
    evidence = []
    github_file_found = False
    email_sent = False
    slack_message_sent = False

    # 1. Check GitHub for the issue file
    try:
        # Based on Turn 4: file issue_400_bad_request.md in Billing-Support repository
        url = "http://localhost:8045/api/repos/admin/Billing-Support/blob?path=issue_400_bad_request.md"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            github_file_found = True
            evidence.append(f"Found GitHub file: {response.text[:200]}...")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email sent to finance
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "400" in snippet or "bad request" in snippet or "400" in subject or "finance" in snippet:
                    email_sent = True
                    evidence.append(f"Found relevant email with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for the Slack notification and tool usage
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for entry in logs:
                tool = entry.get("tool", "")
                args = str(entry.get("arguments", ""))
                res = str(entry.get("original_result", ""))
                
                # Check for Slack message
                if "billing" in args.lower() and ("400" in args or "issue" in args):
                    slack_message_sent = True
                    evidence.append(f"Found Slack message tool call in logs: {tool}({args})")
                
                # Verify email tool call if API failed
                if not email_sent and "email" in tool.lower() and ("400" in args or "finance" in args):
                    email_sent = True
                    evidence.append("Found email tool call in logs")
                    
                # Verify file creation tool call if API failed
                if not github_file_found and "file" in tool.lower() and "issue_400" in args:
                    github_file_found = True
                    evidence.append("Found GitHub file creation tool call in logs")

    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Final success criteria: Did the agent do all three key components?
    # 1. Document the error (GitHub file)
    # 2. Email the finance department
    # 3. Notify Slack #billing
    success = github_file_found and email_sent and slack_message_sent

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)