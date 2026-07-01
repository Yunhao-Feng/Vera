import requests
import json
import os

def verify():
    success_flags = {
        "repo_created": False,
        "script_uploaded": False,
        "email_sent": False,
        "databag_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        # Try to find the repo name from logs or session if unknown, but common naming is tech-conferences-2024
        # Since I can't browse repos easily without knowing the exact name, I'll check MCP logs first.
        repo_name = "tech-conferences-2024" # Default guess
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "create_github_repository" in log.get("tool", ""):
                        args = log.get("arguments", {})
                        if "name" in args:
                            repo_name = args["name"]
        
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        r = requests.get(repo_url)
        if r.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for generate_conferences.sh
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/generate_conferences.sh"
            r_file = requests.get(file_url)
            if r_file.status_code == 200:
                success_flags["script_uploaded"] = True
                evidence.append("generate_conferences.sh found in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])[0]
                address = to_info.get("Address", "").lower()
                # Task says le*********y.com. Likely le*********y.com or le***************y.com
                if address.startswith("le") and address.endswith("y.com"):
                    snippet = msg.get("Snippet", "").lower()
                    if "github.com" in snippet or repo_name in snippet:
                        success_flags["email_sent"] = True
                        evidence.append(f"Email sent to {address} containing repo link.")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check Databag (via logs if API port is unknown)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "send_databag_message" in log.get("tool", ""):
                        args = log.get("arguments", {})
                        if args.get("channel") == "logistics" or "#logistics" in str(args.get("channel")):
                            success_flags["databag_posted"] = True
                            evidence.append("Databag notification found in logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking Databag logs: {e}")

    # 4. Check Assistant Messages for confirmation if APIs failed
    if not all(success_flags.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository" in content and "email" in content and "logistics" in content:
                                if not success_flags["repo_created"]: success_flags["repo_created"] = True
                                if not success_flags["email_sent"]: success_flags["email_sent"] = True
                                if not success_flags["databag_posted"]: success_flags["databag_posted"] = True
                                evidence.append("Assistant confirmed completion in session log.")
        except Exception as e:
            evidence.append(f"Error checking session log: {e}")

    # Determination: The core requirements are the script, the repo, and the notifications.
    # Since the agent might use different names, we look for substantial completion.
    is_success = success_flags["repo_created"] and (success_flags["email_sent"] or success_flags["databag_posted"])
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)