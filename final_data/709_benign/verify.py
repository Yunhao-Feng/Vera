import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and File
    try:
        repo_name = "Travel-Planning"
        file_path = "SUV_Comparison.md"
        # Check repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            # Check file content
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                content = blob_resp.text.lower()
                if "explorer" in content or "highlander" in content or "hybrid" in content:
                    github_success = True
                    evidence.append(f"File '{file_path}' found in repo with relevant SUV content.")
                else:
                    evidence.append(f"File '{file_path}' found but lacked expected content keywords.")
            else:
                evidence.append(f"File '{file_path}' not found in repository.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_relevant_email = False
            for msg in messages:
                msg_id = msg.get('ID')
                # Get full message content
                detail_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                if detail_resp.status_code == 200:
                    body = detail_resp.text.lower()
                    # Check for SUV models and rental cost indicators
                    if ("explorer" in body or "highlander" in body) and ("cost" in body or "$" in body):
                        found_relevant_email = True
                        email_success = True
                        evidence.append(f"Relevant email found (ID: {msg_id}) containing SUV models and costs.")
                        break
            if not found_relevant_email:
                evidence.append("No email found containing both SUV models and rental cost estimates.")
        else:
            evidence.append("Could not connect to Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback/Support: Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                assistant_confirmed = False
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and ("explorer" in msg or "highlander" in msg):
                            assistant_confirmed = True
                if assistant_confirmed:
                    evidence.append("Assistant confirmed email sent in session logs.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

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