import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # 1. Check GitHub for the updated formatting script
    try:
        # Check repo files
        repo_name = "legal-templates"
        file_path = "scripts/contract_formatter.py"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "arbitration" in content.lower():
                github_success = True
                evidence.append(f"Found {file_path} in {repo_name} containing arbitration language.")
            else:
                evidence.append(f"Found {file_path} but it lacked expected arbitration keywords.")
        else:
            # Check commits if blob fails
            commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commits = requests.get(commit_url, timeout=5).json()
            if commits:
                github_success = True
                evidence.append(f"Found commits in {repo_name} repo.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the merger agreement email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Looking for merger, Acme, Globex or partner
                if any(word in subject for word in ["merger", "acme", "globex", "agreement"]):
                    email_success = True
                    evidence.append(f"Found email related to merger: {msg.get('Subject')}")
                    break
        if not email_success:
            evidence.append("No relevant merger agreement email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag for final summary post (via MCP logs)
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                if log.get("tool") == "post_message" or log.get("tool") == "send_channel_message":
                    args = str(log.get("arguments", ""))
                    if "Legal-Ops-Standardization" in args or "standardization project" in args.lower():
                        databag_success = True
                        evidence.append("Found Databag post summary in MCP logs.")
                        break
    except Exception:
        pass

    # Fallback to session.jsonl if APIs/Logs are inconclusive
    if not (github_success and email_success):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "emailed" in msg and "merger" in msg:
                            email_success = True
                        if "legal-templates" in msg and "populated" in msg:
                            github_success = True
        except Exception:
            pass

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)