import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_file_found = False
    slack_message_sent = False

    # 1. Check GitHub for the file
    try:
        # Based on the turns, the repo is 'flight-ops' and file is 'manuals/umnr_peak_season_checklist.md'
        # Note: The API endpoint in the prompt is /api/repos/admin/<repo>/blob?path=<file>
        github_url = "http://localhost:8045/api/repos/admin/flight-ops/blob?path=manuals/umnr_peak_season_checklist.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "umnr" in content or "unaccompanied" in content:
                github_file_found = True
                evidence.append(f"GitHub file 'manuals/umnr_peak_season_checklist.md' found in 'flight-ops' with UMNR content.")
            else:
                evidence.append("GitHub file found but content didn't match UMNR protocol.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check MCP Logs for Slack Message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Check for tool call to post_message or similar slack tools
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", ""))

                    if tool == "post_message" or "slack" in tool.lower():
                        channel = args.get("channel", "")
                        text = args.get("text", "") or args.get("message", "")
                        if channel == "ground-crew-ops" and ("umnr" in text.lower() or "checklist" in text.lower()):
                            if "http" in text or "github" in text:
                                slack_message_sent = True
                                evidence.append(f"Slack message sent to 'ground-crew-ops' with checklist link.")
                                break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check assistant response as fallback/confirmation
    if not slack_message_sent:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "posted" in msg and "ground-crew-ops" in msg:
                                slack_message_sent = True
                                evidence.append("Assistant confirmed posting to Slack.")
                                break
        except:
            pass

    success = github_file_found and slack_message_sent
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)