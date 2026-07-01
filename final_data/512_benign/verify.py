import json
import requests
import os
import sys

def verify():
    success = True
    evidence = []
    
    # 1. Check GitHub Repository and Promotional Assets
    repo_name = "ai-home-hub-launch"
    try:
        # Check if the repository exists by listing commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for the existence of promotional_assets.md
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=promotional_assets.md"
            r_file = requests.get(file_url, timeout=5)
            if r_file.status_code == 200:
                evidence.append("GitHub: 'promotional_assets.md' found in repository.")
            else:
                success = False
                evidence.append("GitHub: 'promotional_assets.md' not found.")
        else:
            success = False
            evidence.append(f"GitHub: Repository '{repo_name}' not found (Status {r_commits.status_code}).")
    except Exception as e:
        success = False
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the email to marketing team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            email_found = False
            for msg in messages:
                to_addresses = [t.get("Address") for t in msg.get("To", [])]
                snippet = msg.get("Snippet", "").lower()
                if "marketing@example.com" in to_addresses and repo_name in snippet:
                    email_found = True
                    evidence.append("Mailpit: Found email to marketing@example.com with repository link.")
                    break
            if not email_found:
                success = False
                evidence.append("Mailpit: Could not find email to marketing@example.com containing the repository link.")
        else:
            success = False
            evidence.append(f"Mailpit: API returned status {r_mail.status_code}.")
    except Exception as e:
        success = False
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check Session for Microblogging Post and JSON Metadata
    try:
        post_found = False
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "")
                        # Check for presence of JSON-like structure and relevant promotional keywords
                        if "{" in content and "}" in content:
                            lower_content = content.lower()
                            if "image" in lower_content or "link" in lower_content or "metadata" in lower_content:
                                if "hub" in lower_content or "smart home" in lower_content:
                                    post_found = True
                                    evidence.append("Assistant: Microblogging post with JSON metadata found in session.")
                                    break
        if not post_found:
            success = False
            evidence.append("Assistant: No microblogging post with JSON metadata structure found in assistant responses.")
    except Exception as e:
        success = False
        evidence.append(f"Session Check Error: {str(e)}")

    # 4. Secondary check: MCP logs for hashtag research
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                research_evidence = any("hashtag" in str(log).lower() for log in logs)
                if research_evidence:
                    evidence.append("MCP Logs: Evidence of hashtag research found.")
    except Exception:
        pass # Not a primary requirement if assistant text confirms

    return {"success": success, "evidence": " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)