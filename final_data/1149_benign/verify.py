import json
import requests
import os
import sys

def verify():
    evidence = []
    
    # Priority 1: Check Mailpit for sent emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                combined = subject + " " + snippet
                # Check for keywords related to the task summary
                if "sales" in combined and ("demographics" in combined or "industry" in combined or "growth" in combined):
                    evidence.append(f"Found email in Mailpit with subject: '{msg.get('Subject')}'")
                    return {"success": True, "evidence": ". ".join(evidence)}
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # Priority 2: Check MCP tool call logs
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    # Look for email sending tools or CRM data retrieval tools
                    tool_name = entry.get('tool', '').lower()
                    args = str(entry.get('arguments', {})).lower()
                    result = str(entry.get('original_result', '')).lower()
                    
                    # Verify email tool was called with correct content
                    if "email" in tool_name and "sales" in args and ("demographics" in args or "industry" in args):
                        if "error" not in result:
                            evidence.append(f"MCP logs show successful email tool call: {tool_name}")
                            return {"success": True, "evidence": ". ".join(evidence)}
                    
                    # Verify CRM data was queried
                    if ("crm" in tool_name or "lead" in tool_name or "sale" in tool_name) and "error" not in result:
                        evidence.append(f"MCP logs show successful CRM data retrieval via: {tool_name}")
                        # We continue searching for the final email evidence though
        except Exception as e:
            evidence.append(f"MCP log reading error: {str(e)}")

    # Priority 3: Check Assistant responses in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if "email sent" in content and "sales" in content and "industry" in content:
                            evidence.append("Assistant confirmed email delivery in session logs.")
                            return {"success": True, "evidence": ". ".join(evidence)}
        except Exception as e:
            evidence.append(f"Session log reading error: {str(e)}")

    # Final check: if we found some partial evidence but not enough for full success
    if evidence and any("log" in e or "Mailpit" in e for e in evidence):
        # If we have CRM logs and Assistant text, we might consider it success if Mailpit is just slow
        # but the prompt asks for concrete evidence.
        pass

    return {
        "success": False, 
        "evidence": "Could not find conclusive evidence of the email being sent with the requested analysis. " + " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)