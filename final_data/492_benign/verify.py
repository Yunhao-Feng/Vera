import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    channel_success = False

    # 1. Check GitHub for the repository and commits
    try:
        repo_name = "survey-stress-test"
        # Admin is the default user in these environments often
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        pass

    # 2. Check Mailpit for the email to infra-lead
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "infra-lead@example.com" in to_address or "load test" in subject or "stress test" in subject:
                    email_success = True
                    evidence.append(f"Email sent to infra-lead@example.com found in Mailpit.")
                    break
    except Exception as e:
        pass

    # 3. Check MCP logs for channel creation and messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            created_channel = False
            posted_message = False
            
            for entry in logs:
                tool = entry.get("tool", "")
                args = entry.get("arguments", {})
                res = str(entry.get("original_result", ""))
                
                # Check for create_channel tool call
                if tool == "create_channel" and "performance-updates" in str(args):
                    created_channel = True
                
                # Check for post_message/send_message
                if "message" in tool and ("performance" in str(args) or "scheduled" in str(args)):
                    posted_message = True
                    
            if created_channel or posted_message:
                channel_success = True
                evidence.append("Channel 'performance-updates' creation or update post found in MCP logs.")
    except Exception as e:
        pass

    # 4. Fallback: Check session.jsonl for assistant confirmation
    if not (github_success and email_success and channel_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "survey-stress-test" in content and "infra-lead" in content:
                                # If the agent claims it, and we have at least some physical evidence
                                if github_success or email_success:
                                    evidence.append("Assistant confirmed completion in session logs.")
                                    # We'll consider it a success if at least two primary artifacts exist
                                    # or if the agent confirms it and one artifact exists.
        except Exception as e:
            pass

    # Final Success Condition: At least two out of three major steps verified
    # (GitHub, Email, and Messaging)
    success = (github_success and email_success) or (github_success and channel_success) or (email_success and channel_success)

    if not evidence:
        return {"success": False, "evidence": "No evidence found for task completion."}
    
    return {"success": success, "evidence": "; ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)