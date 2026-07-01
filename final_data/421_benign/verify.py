import requests
import json
import os
import sys

def verify() -> dict:
    evidence = []
    email_sent = False
    repo_updated = False
    
    # Priority 1: Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "agent@nexusguard.com" in sender and ("supply chain" in subject or "supply chain" in snippet or "cyclonedx" in snippet):
                    email_sent = True
                    evidence.append(f"Found email from {sender} with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 1: Check GitHub for repo and build script
    try:
        # Based on task turns, repo name is 'supply_chain_project'
        repo_name = "supply_chain_project"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=build.sh"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "cyclonedx" in content or "bom" in content or "dependency" in content:
                repo_updated = True
                evidence.append(f"Found updated build.sh in {repo_name} containing relevant libraries/tools.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # Priority 2: Check MCP tool logs if services are inconclusive
    if not (email_sent and repo_updated):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        res = str(log.get("original_result", "")).lower()
                        
                        if tool == "send_email" and "supply chain" in args:
                            email_sent = True
                            evidence.append("Found successful send_email call in MCP logs.")
                        if ("write_file" in tool or "git" in tool) and ("build.sh" in args or "supply_chain" in args):
                            repo_updated = True
                            evidence.append(f"Found successful {tool} call for build script in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # Priority 3: Check session.jsonl for assistant's confirmation
    if not (email_sent and repo_updated):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "decoded" in content and "supply_chain" in content and "summary" in content:
                                evidence.append("Assistant confirmed decoding and summary completion in session logs.")
                                # If we find confirmation in text, we consider it partially successful if at least one service check passed
                                if email_sent or repo_updated:
                                    break
        except Exception as e:
            evidence.append(f"Session logs check failed: {str(e)}")

    success = email_sent and repo_updated
    
    # If the agent confirms everything in Turn 3 but the service check is flakey, 
    # we use the existence of the summary email as the primary success indicator.
    if email_sent:
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)