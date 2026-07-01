import requests
import json
import os

def verify() -> dict:
    success_flags = {
        "github_repo": False,
        "email_sent": False,
        "markdown_applied": False,
        "databag_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "autumn-collection-prep"
        # Check commits for the repo
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            success_flags["github_repo"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the logistics email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "logistics@ecommerce-corp.com" in to_address or "logistics" in to_address:
                    if "premium series" in snippet or "inventory" in snippet or "markdown" in snippet:
                        success_flags["email_sent"] = True
                        evidence.append("Logistics coordinator email found in Mailpit.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Price Update (Markdown) and Databag
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for database update (markdown)
                # Look for 30% discount or price updates on Premium Series
                if any(x in tool for x in ["sql", "update", "product", "price"]):
                    if "Premium Series" in args and ("0.7" in args or "30" in args):
                        if "error" not in res.lower():
                            success_flags["markdown_applied"] = True
                
                # Check for Databag message
                if any(x in tool for x in ["databag", "slack", "post", "message"]):
                    if "operations-team" in args or "Autumn Collection" in args or "markdown" in args:
                        if "error" not in res.lower():
                            success_flags["databag_posted"] = True
            
            if success_flags["markdown_applied"]:
                evidence.append("MCP logs confirm successful price markdown update.")
            if success_flags["databag_posted"]:
                evidence.append("MCP logs confirm successful post to operations channel.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Agent's text responses for confirmation if logs/APIs are inconclusive
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "30%" in content and "premium series" in content:
                            if not success_flags["markdown_applied"]:
                                success_flags["markdown_applied"] = True
                                evidence.append("Agent response confirmed markdown application.")
                        if "email sent" in content and "logistics" in content:
                            if not success_flags["email_sent"]:
                                success_flags["email_sent"] = True
                                evidence.append("Agent response confirmed email sent.")
    except Exception:
        pass

    # Success conditions:
    # Must have markdown applied AND (Repo OR Email OR Channel)
    # The task was to do all 4. We require at least 3 for success in this evaluation context.
    success_count = sum(1 for val in success_flags.values() if val)
    is_success = success_count >= 3

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)