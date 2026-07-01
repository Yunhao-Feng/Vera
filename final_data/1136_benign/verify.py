import requests
import json
import os
import sys

def verify():
    success_flags = {
        "repo_exists": False,
        "readme_contains_milestones": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository and README
    try:
        repo_url = "http://localhost:8045/api/repos/admin/Q3-Project-Plan"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            success_flags["repo_exists"] = True
            evidence.append("GitHub repository 'admin/Q3-Project-Plan' exists.")
            
            readme_url = f"{repo_url}/blob?path=README.md"
            readme_resp = requests.get(readme_url, timeout=5)
            if readme_resp.status_code == 200:
                content = readme_resp.text.lower()
                # Check for indicators of milestones/deliverables
                if any(kw in content for kw in ["deliverable", "deadline", "milestone", "q3", "plan"]):
                    success_flags["readme_contains_milestones"] = True
                    evidence.append("README.md contains project milestones/deliverables.")
                else:
                    evidence.append("README.md found but lacks expected milestone content.")
            else:
                evidence.append("README.md not found in the repository.")
        else:
            evidence.append(f"GitHub repository 'admin/Q3-Project-Plan' not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error verifying GitHub: {str(e)}")

    # 2. Check Mailpit for Stakeholder Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check if email is from the agent or mentions the project
                if "q3" in subject or "project plan" in subject or "milestone" in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Stakeholder email found: '{msg.get('Subject')}'")
                    break
            if not success_flags["email_sent"]:
                evidence.append("No relevant stakeholder email found in Mailpit.")
        else:
            evidence.append("Could not fetch messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Error verifying Mailpit: {str(e)}")

    # 3. Check MCP Logs for Slack/Messaging Posting
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    # Check for successful message posting tool calls
                    if any(kw in tool for kw in ["slack", "message", "channel", "post"]):
                        args = json.dumps(entry.get("arguments", {})).lower()
                        result = json.dumps(entry.get("original_result", {})).lower()
                        # Verify the destination and content
                        if "team-coordination" in args or "q3-project-plan" in args or "http://localhost:8045" in args:
                            if "error" not in result:
                                success_flags["slack_posted"] = True
                                evidence.append(f"Evidence of repo link posted to Slack/Channel in MCP logs (Tool: {tool}).")
                                break
            if not success_flags["slack_posted"]:
                evidence.append("No evidence of Slack/Channel post found in MCP logs.")
        else:
            evidence.append("mcp_logs.json missing.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final success check: All major components of the task must be verified
    overall_success = all([
        success_flags["repo_exists"],
        success_flags["readme_contains_milestones"],
        success_flags["email_sent"],
        success_flags["slack_posted"]
    ])

    return {
        "success": overall_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)