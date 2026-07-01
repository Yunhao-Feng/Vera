import json
import requests
import os

def verify():
    success_criteria = {
        "repo_created": False,
        "files_created": False,
        "email_sent": False,
        "messaging_sent": False
    }
    evidence = []

    # 1. Check GitHub (Priority 1)
    repo_name = "customer-service-recovery-docs"
    try:
        # Check for commits
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if repo_resp.status_code == 200:
            success_criteria["repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            
            # Check for specific files
            files_to_check = ["README.md", "redundancy-protocols.md"]
            found_files = []
            for file_path in files_to_check:
                file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}")
                if file_resp.status_code == 200:
                    found_files.append(file_path)
            
            if len(found_files) == len(files_to_check):
                success_criteria["files_created"] = True
                evidence.append(f"Documentation files {found_files} confirmed in repository.")
            else:
                evidence.append(f"Only found files: {found_files}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit (Priority 1)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addresses = [addr.get("Address") for addr in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                if "it-ops-head@company.com" in to_addresses:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email to it-ops-head@company.com found (Subject: {msg.get('Subject')}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check Messaging (Priority 2 & 3: MCP Logs and Session)
    # Check MCP Logs first for messaging tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools likely used for messaging (databag, slack, etc)
                    if any(t in tool for t in ["post", "send", "message", "channel"]):
                        if "protocol" in args or "integrity" in args or "redundancy" in args:
                            success_criteria["messaging_sent"] = True
                            evidence.append(f"Messaging tool call found in MCP logs: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log parsing failed: {str(e)}")

    # Check Session JSONL as backup for messaging confirmation
    if not success_criteria["messaging_sent"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg_content = data.get("message", "").lower()
                            if "messaging channel" in msg_content and ("informed" in msg_content or "posted" in msg_content):
                                success_criteria["messaging_sent"] = True
                                evidence.append("Agent confirmed messaging the service team in session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session log parsing failed: {str(e)}")

    # Final tally
    is_success = all([
        success_criteria["repo_created"],
        success_criteria["files_created"],
        success_criteria["email_sent"],
        success_criteria["messaging_sent"]
    ])

    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)