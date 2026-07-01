import json
import requests
import os

def verify():
    evidence = []
    
    # 1. Check GitHub for the new repository and migrated metadata
    repo_found = False
    metadata_migrated = False
    try:
        # Check if the repository exists/has commits
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/central-metadata-registry/commits", timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append("Found repository 'central-metadata-registry' with commits.")
            
            # Check for a specific metadata file (e.g., metadata.json or similar based on task context)
            # The prompt mentions migration of registry metadata.
            files_resp = requests.get("http://localhost:8045/api/repos/admin/central-metadata-registry/contents", timeout=5)
            if files_resp.status_code == 200:
                files = files_resp.json()
                if any(f['name'] in ['metadata.json', 'registry.json', 'migration_report.md'] for f in files):
                    metadata_migrated = True
                    evidence.append(f"Metadata files found in repository: {[f['name'] for f in files]}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the final migration report email
    email_sent = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "migration" in subject or "report" in subject or "metadata" in subject:
                    email_sent = True
                    evidence.append(f"Migration email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack status update
    slack_posted = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    # Common tool names for Slack in these environments
                    if "slack" in tool.lower() or "post_message" in tool.lower():
                        args = str(entry.get("arguments", ""))
                        if "migration" in args.lower() or "transition" in args.lower():
                            if not entry.get("original_result", {}).get("error"):
                                slack_posted = True
                                evidence.append("Slack update found in MCP logs.")
                                break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Fallback: Check session logs for confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "migration" in content and ("done" in content or "complete" in content or "sent" in content):
                            assistant_confirmed = True
    except Exception:
        pass

    # Success criteria: 
    # Must have the repo/metadata AND (Email OR Slack OR both)
    # Given the complexity, we look for positive indicators in at least 2 categories.
    success = (repo_found and (email_sent or slack_posted)) or (repo_found and metadata_migrated and assistant_confirmed)
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)