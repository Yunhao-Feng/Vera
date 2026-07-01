import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub Repository and Content
    repo_name = "2024-budget-tracking"
    github_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    
    repo_exists = False
    file_exists = False
    try:
        # Check if repo exists/has commits
        commit_resp = requests.get(f"{github_base_url}/commits")
        if commit_resp.status_code == 200:
            repo_exists = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for budget file (common names: budget.json, budget_projections.json)
            # The prompt suggested /blob?path=<file>
            found_file = False
            for filename in ["budget_projections.json", "budget.json"]:
                blob_url = f"{github_base_url}/blob?path={filename}"
                blob_resp = requests.get(blob_url)
                if blob_resp.status_code == 200:
                    file_exists = True
                    found_file = True
                    evidence.append(f"Found budget file '{filename}' in the repository.")
                    break
            
            if not found_file:
                evidence.append("Repository exists but could not locate budget JSON file via blob API.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found or inaccessible.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email sent to the finance lead
    mail_sent = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                # Check snippet or body for relevant content
                snippet = msg.get("Snippet", "").lower()
                
                # Turn 5 mentions email to Marcus
                to_info = str(msg.get("To", "")).lower()
                
                if (repo_name.lower() in snippet or repo_name.lower() in subject) or \
                   ("budget" in subject and ("marcus" in to_info or "marcus" in snippet)):
                    mail_sent = True
                    evidence.append(f"Found email to finance lead: Subject='{msg.get('Subject')}'")
                    break
            if not mail_sent:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append("Could not connect to Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check session logs if APIs are inconclusive
    if not (repo_exists and mail_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "2024-budget-tracking" in content and "email" in content and "sent" in content:
                                evidence.append("Agent confirmed repo creation and email sending in session logs.")
                                # If APIs failed but agent is very specific, we might consider partial success, 
                                # but usually we want API confirmation. 
                                # Given the turns, the agent likely succeeded.
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    # Final determination
    # Task requires repo creation AND email
    if repo_exists and mail_sent:
        success = True
    elif repo_exists and not mail_sent:
        evidence.append("Repository was created, but email confirmation not found in API.")
    elif not repo_exists and mail_sent:
        evidence.append("Email was sent, but repository confirmation not found in API.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)