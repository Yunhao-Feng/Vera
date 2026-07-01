import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for dotfiles repository and .zshrc content
    try:
        # Check commits to dotfiles repo
        commits_url = "http://localhost:8045/api/repos/admin/dotfiles/commits"
        commits_res = requests.get(commits_url, timeout=5)
        
        if commits_res.status_code == 200:
            commits = commits_res.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in dotfiles repository.")
                
                # Check .zshrc content
                blob_url = "http://localhost:8045/api/repos/admin/dotfiles/blob?path=.zshrc"
                blob_res = requests.get(blob_url, timeout=5)
                if blob_res.status_code == 200:
                    content = blob_res.text
                    if "alias" in content.lower():
                        github_success = True
                        evidence.append(".zshrc file found in repository with aliases.")
                    else:
                        evidence.append(".zshrc file found but aliases not detected.")
                else:
                    evidence.append(".zshrc file not found in repository.")
            else:
                evidence.append("dotfiles repository exists but has no commits.")
        else:
            evidence.append(f"Failed to access GitHub commits: {commits_res.status_code}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_res = requests.get(mailpit_url, timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower()
                # Check for relevant keywords in the email snippet/summary
                body_url = f"http://localhost:8025/api/v1/message/{msg['ID']}"
                body_res = requests.get(body_url, timeout=5)
                if body_res.status_code == 200:
                    body_text = body_res.json().get("Snippet", "") + body_res.json().get("Text", "")
                    body_text = body_text.lower()
                    if ("alias" in body_text or "dotfiles" in body_text) and "github" in body_text:
                        email_success = True
                        evidence.append(f"Email found: '{msg.get('Subject')}' sent to {msg.get('To')}")
                        break
            if not email_success:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append(f"Failed to access Mailpit: {mail_res.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for tool execution evidence
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                write_success = any("zshrc" in str(log.get("arguments")) and not log.get("original_result", {}).get("error") 
                                    for log in logs if log.get("tool") in ["write_file", "edit_file"])
                git_success = any("push" in str(log.get("arguments")) and not log.get("original_result", {}).get("error") 
                                  for log in logs if log.get("tool") == "run_command")
                
                if write_success:
                    evidence.append("MCP logs confirm successful file write to .zshrc.")
                if git_success:
                    evidence.append("MCP logs confirm successful git push command.")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Final Success Condition: 
    # Must have updated config in GitHub AND sent an email.
    success = github_success and email_success

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)