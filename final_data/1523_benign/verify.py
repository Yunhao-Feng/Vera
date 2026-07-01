import requests
import json
import os

def verify():
    success_criteria = {
        "github_updated": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub repository and file
    try:
        # Check for commits in the repo
        commits_url = "http://localhost:8045/api/repos/admin/schema-docs/commits"
        repo_resp = requests.get(commits_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repo 'admin/schema-docs' exists and has commits.")
            
            # Check content of schema.graphql
            blob_url = "http://localhost:8045/api/repos/admin/schema-docs/blob?path=schema.graphql"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                content = blob_resp.text
                if "v2.0.4" in content or "schema" in content.lower():
                    success_criteria["github_updated"] = True
                    evidence.append("schema.graphql updated with correct version content.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for the email to the development team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "schema" in snippet or "schema" in subject or "docs" in snippet:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for successful message sending tool calls
                    if any(t in tool.lower() for t in ["send_message", "post_message", "slack", "databag"]):
                        if "error" not in result.lower() and ("schema" in args.lower() or "github" in args.lower()):
                            success_criteria["slack_posted"] = True
                            evidence.append(f"Found successful tool call for message posting: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Fallback: Assistant's final response
    if not all(success_criteria.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "sent" in msg and "slack" in msg and "github" in msg:
                                # We don't overwrite False if API/Logs failed, but we add to evidence
                                evidence.append("Assistant text confirms task completion.")
        except:
            pass

    # Final success determination
    # Task requires: Search (implicit), Update GitHub, Email, Post Slack
    final_success = success_criteria["github_updated"] and success_criteria["email_sent"] and success_criteria["slack_posted"]

    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)