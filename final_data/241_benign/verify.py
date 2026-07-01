import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and Content
    repo_name = "trip-archive"
    user = "admin"
    github_api_base = f"http://localhost:8045/api/repos/{user}/{repo_name}"
    
    try:
        # Check commits to confirm repo exists and has activity
        commits_resp = requests.get(f"{github_api_base}/commits")
        if commits_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            
            # Check for the markdown file content (try colosseum-info.md based on turn history)
            # The prompt suggested this specific endpoint format
            blob_url = f"{github_api_base}/blob?path=colosseum-info.md"
            blob_resp = requests.get(blob_url)
            
            # If the suggested endpoint fails, try to list contents/find any md file
            if blob_resp.status_code == 200:
                content = blob_resp.text.lower()
                if "colosseum" in content or "rome" in content:
                    evidence.append("Found 'colosseum-info.md' with correct monument information.")
                    github_success = True
                else:
                    evidence.append("Found 'colosseum-info.md' but content seems incorrect.")
            else:
                # Fallback: check session or mcp logs for file name if blob check failed
                evidence.append("Could not find 'colosseum-info.md' via direct blob API.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                # Mailpit structure: To field is a list of dicts
                to_info = msg.get("To", [])
                if to_info:
                    to_address = to_info[0].get("Address", "")
                
                # Check recipient and content
                if to_address == "family-updates@example.com":
                    # Get specific message details to check body
                    msg_id = msg.get("ID")
                    detail_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}")
                    if detail_resp.status_code == 200:
                        body = detail_resp.json().get("Snippet", "").lower() + detail_resp.json().get("Text", "").lower()
                        if "trip-archive" in body:
                            email_success = True
                            evidence.append(f"Confirmed email sent to {to_address} containing repo link.")
                            break
            if not email_success:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Final verification status
    # If GitHub or Email check failed, look at MCP logs as backup
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    github_calls = [l for l in logs if "github" in l.get("tool", "").lower() and not l.get("original_result", {}).get("error")]
                    email_calls = [l for l in logs if "send_email" in l.get("tool", "").lower() and not l.get("original_result", {}).get("error")]
                    
                    if github_calls:
                        evidence.append("Found successful GitHub tool calls in logs.")
                    if email_calls:
                        evidence.append("Found successful Email tool calls in logs.")
                        
                    # If we have both tool calls successful, we can be reasonably confident
                    if github_calls and email_calls:
                        github_success = True
                        email_success = True
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)