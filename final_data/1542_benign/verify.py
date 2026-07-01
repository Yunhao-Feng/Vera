import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub for the repository and content
    try:
        # Check repo contents for 'admin/litigation-compliance'
        # Gitea API usually follows /api/v1/repos/{owner}/{repo}/contents
        resp = requests.get("http://localhost:8045/api/v1/repos/admin/litigation-compliance/contents", timeout=5)
        if resp.status_code == 200:
            contents = resp.json()
            if isinstance(contents, list) and len(contents) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(contents)} files in admin/litigation-compliance.")
            else:
                evidence.append("GitHub: Repo exists but is empty.")
        else:
            evidence.append(f"GitHub: Repo contents fetch failed (Status {resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error connecting: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                if "Case #882-Alpha" in subject or "Litigation Hold Protocols" in subject:
                    email_ok = True
                    evidence.append(f"Email: Found relevant email with subject '{subject}'.")
                    break
            if not email_ok:
                evidence.append("Email: No relevant email found in Mailpit.")
        else:
            evidence.append("Email: Could not retrieve messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Email: Error connecting: {str(e)}")

    # 3. Check Databag post via MCP logs or service
    # Since specific Databag API isn't provided, we check MCP logs for the message tool call
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    # Check for databag tool or generic message tools used on #legal-team
                    if "legal-team" in args:
                        databag_ok = True
                        evidence.append("Databag: Found tool call referencing #legal-team channel.")
                        break
            if not databag_ok:
                evidence.append("Databag: No tool call found for #legal-team in logs.")
        else:
            evidence.append("Databag: mcp_logs.json not found to verify message.")
    except Exception as e:
        evidence.append(f"Databag: Error reading logs: {str(e)}")

    # Final success criteria: GitHub upload and Email are high priority, Databag is secondary but requested
    success = github_ok and email_ok and databag_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)