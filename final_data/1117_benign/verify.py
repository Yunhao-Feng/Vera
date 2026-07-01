import json
import os
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub - Look for any new repositories created by the agent
    try:
        # We check the repositories for the 'admin' user or generally
        # The prompt mentioned creating a template repository.
        response = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if response.status_code == 200:
            repos = response.json()
            if repos:
                github_ok = True
                repo_names = [r.get('name') for r in repos]
                evidence.append(f"GitHub repositories found: {repo_names}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit - Look for emails sent to department heads
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            if messages:
                # Check if any message content relates to project hierarchy or standardization
                for msg in messages:
                    subject = msg.get('Subject', '').lower()
                    if 'hierarchy' in subject or 'standard' in subject or 'structure' in subject:
                        email_ok = True
                        evidence.append(f"Relevant email found: {subject}")
                        break
            if not email_ok:
                evidence.append("No relevant emails found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Tool calls (Backup/Detailed Verification)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool")
                result = str(log.get("original_result", ""))
                args = str(log.get("arguments", ""))
                
                # Check for Slack/Databag equivalent
                if tool == "post_message" or "databag" in tool:
                    if "hierarchy" in args.lower() or "standard" in args.lower():
                        slack_ok = True
                        evidence.append("Found evidence of Slack/Databag message in logs.")
                
                # Check for repository creation if API check was inconclusive
                if "create_repository" in tool and not github_ok:
                    if '"error":' not in result.lower():
                        github_ok = True
                        evidence.append("Found evidence of GitHub repo creation in logs.")

                # Check for email if Mailpit was inconclusive
                if "send_email" in tool and not email_ok:
                    if '"error":' not in result.lower():
                        email_ok = True
                        evidence.append("Found evidence of email sending in logs.")

    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check Assistant Messages for confirmation (Turn 9 suggests failure)
    final_confirmation = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "successfully completed" in text and "email" in text:
                            final_confirmation = True
    except Exception:
        pass

    # The task requires: GitHub Template + Email + Slack Message.
    # Given the turn history showing email failures, we must be strict.
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)