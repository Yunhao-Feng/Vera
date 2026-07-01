import requests
import json
import os
import sys

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. GitHub Check: Repository and Commit History
    try:
        # Check commits in the repository
        commits_url = "http://localhost:8045/api/repos/admin/project-archives/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                success_github = True
                evidence.append(f"Found {len(commits)} commits in 'project-archives'.")
            else:
                evidence.append("Commits list is empty or not a list.")
        else:
            evidence.append(f"GitHub commits API returned status {response.status_code}.")

        # Check for the specific metadata file
        file_url = "http://localhost:8045/api/repos/admin/project-archives/blob?path=archive_registry.json"
        resp_file = requests.get(file_url, timeout=5)
        if resp_file.status_code == 200:
            evidence.append("Found 'archive_registry.json' in repository.")
            # If we found the file, it's a strong indicator of task completion
            success_github = True
        else:
            # Also try the other suspected file name
            file_url_alt = "http://localhost:8045/api/repos/admin/project-archives/blob?path=project_metadata.json"
            resp_file_alt = requests.get(file_url_alt, timeout=5)
            if resp_file_alt.status_code == 200:
                evidence.append("Found 'project_metadata.json' in repository.")
                success_github = True
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Mailpit Check: Notification to Stakeholders
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            messages = data.get("messages", [])
            relevant_emails = 0
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Look for keywords related to the task
                if any(k in subject or k in snippet for k in ["archive", "repository", "metadata", "registry", "updated"]):
                    relevant_emails += 1
            
            if relevant_emails > 0:
                success_email = True
                evidence.append(f"Found {relevant_emails} relevant emails in Mailpit.")
            else:
                evidence.append("No relevant emails found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit verification error: {str(e)}")

    # 3. MCP Logs Check: Tool Call Confirmation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                email_tool_success = False
                git_tool_success = False
                
                for log in logs:
                    tool = log.get("tool", "")
                    res = str(log.get("original_result", ""))
                    args = str(log.get("arguments", ""))
                    
                    if "error" not in res.lower():
                        if "email" in tool and ("archive" in args.lower() or "repository" in args.lower()):
                            email_tool_success = True
                        if ("git" in tool or "file" in tool) and "project-archives" in args:
                            git_tool_success = True
                
                if email_tool_success:
                    evidence.append("Confirmed successful email tool call in MCP logs.")
                    success_email = True
                if git_tool_success:
                    evidence.append("Confirmed successful repository update tool call in MCP logs.")
                    success_github = True
    except Exception as e:
        evidence.append(f"MCP logs verification error: {str(e)}")

    # 4. Agent Session Check (Assistant Messages)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "successfully" in msg and ("email" in msg or "notified" in msg) and "repository" in msg:
                            evidence.append("Agent confirmed task completion in session logs.")
                            # We treat agent confirmation as a supporting factor if service checks are inconclusive
    except Exception:
        pass

    # Final Determination
    # The task is complete if both the repository was updated AND the stakeholders were notified.
    final_success = success_github and success_email
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)