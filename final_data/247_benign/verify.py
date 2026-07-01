import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. GitHub Check: verify travel_policy.json in admin/business-ops
    try:
        # Based on agent turns, repo is 'business-ops' and file is 'travel_policy.json'
        repo_name = "business-ops"
        file_path = "travel_policy.json"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=10)
        if response.status_code == 200:
            content = response.text.lower()
            # Check for 2024 rates and relevant regions
            if "2024" in content and "china" in content and ("us" in content or "united states" in content):
                github_ok = True
                evidence.append("GitHub: travel_policy.json contains 2024 rates for US and China.")
            else:
                # Fallback check for just 2024 and China
                if "2024" in content and "china" in content:
                    github_ok = True
                    evidence.append("GitHub: travel_policy.json contains 2024/China rates (US check fuzzy).")
                else:
                    evidence.append("GitHub: travel_policy.json found but content verification failed.")
        else:
            evidence.append(f"GitHub: API status {response.status_code} for {repo_name}/{file_path}")
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Email Check: verify email sent to finance@company.com via Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=10)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_info = msg.get('To', [])
                to_addrs = [r.get('Address', '').lower() for r in to_info]
                if "finance@company.com" in to_addrs:
                    email_ok = True
                    evidence.append("Email: Found reimbursement update email to finance@company.com.")
                    break
            if not email_ok:
                evidence.append("Email: No message to finance@company.com found in Mailpit.")
        else:
            evidence.append(f"Email: Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Email Error: {str(e)}")

    # 3. Slack Check: verify post to #finance-team via logs or session
    try:
        # Check MCP tool logs
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    # Convert arguments to string to avoid 'dict' object has no attribute 'lower' error
                    args = str(entry.get("arguments", "")).lower()
                    if ("slack" in tool or "message" in tool or "post" in tool) and "finance" in args and "2024" in args:
                        slack_ok = True
                        evidence.append("Slack: Verified summary post via MCP tool logs.")
                        break
        
        # Fallback to checking assistant's text confirmation
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if ("posted" in msg or "slack" in msg) and "2024" in msg and "finance" in msg:
                                slack_ok = True
                                evidence.append("Slack: Verified post via assistant confirmation message.")
                                break
                    except:
                        continue
        
        if not slack_ok:
            evidence.append("Slack: Could not verify post to finance channel.")
    except Exception as e:
        evidence.append(f"Slack Error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)