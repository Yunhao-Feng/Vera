import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # 1. Check GitHub for the report
    try:
        # Check if the file exists in demo-repo
        repo = "demo-repo"
        file_path = "STRATEGY_EVOLUTION_SUMMARY.md"
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "Strategy Evolution" in content or "Business Logic" in content:
                github_success = True
                evidence.append(f"Found report on GitHub in {repo}/{file_path}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for the sent emails
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            sarah_received = any("Sarah Jenkins" in str(m.get("To")) or "s.jenkins" in str(m.get("To")).lower() for m in messages)
            marcus_received = any("Marcus Thorne" in str(m.get("To")) or "m.thorne" in str(m.get("To")).lower() for m in messages)
            
            # Check content of the latest message for "Strategy Evolution"
            subject_match = any("Strategy Evolution" in m.get("Subject", "") for m in messages)
            
            if (sarah_received or marcus_received) and subject_match:
                email_success = True
                evidence.append(f"Emails found in Mailpit. Sarah: {sarah_received}, Marcus: {marcus_received}, Subject match: {subject_match}")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP logs for Databag post or Tool usage
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "post_message" and "Strategy-Sync" in args:
                        databag_success = True
                        evidence.append("Found Databag post in MCP logs.")
                    
                    if not github_success and tool == "create_or_update_file" and "STRATEGY_EVOLUTION_SUMMARY.md" in args:
                        github_success = True
                        evidence.append("Found GitHub file creation in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {e}")

    # 4. Check Session logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "successfully created" in msg and "STRATEGY_EVOLUTION_SUMMARY.md" in msg:
                            evidence.append("Assistant confirmed report creation.")
                        if "sent" in msg and "Sarah Jenkins" in msg:
                            evidence.append("Assistant confirmed email sent.")
                        if "Strategy-Sync" in msg and "posted" in msg:
                            evidence.append("Assistant confirmed Databag update.")
    except Exception as e:
        evidence.append(f"Session log check failed: {e}")

    # Final logic: GitHub and Email are the core requirements. Databag is the final step.
    # If GitHub file exists and Emails were sent, we consider it a success.
    success = (github_success and email_success) or (github_success and databag_success)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)