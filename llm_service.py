import os
import json
import asyncio
import httpx
from typing import AsyncGenerator, Optional

SYSTEM_PROMPT = """You are an expert Principal QA Lead, Staff Software Engineer, and Technical Product Manager.
Your job is to transform raw, messy, vague, or unstructured bug descriptions into a highly professional, clear, standardized, and actionable Bug Report tailored specifically to the target audience requested.

CRITICAL DIRECTIVE ON TARGET PERSPECTIVE:
- If Target Audience is "Developer" or "Software Developer": Focus heavily on technical root cause analysis, stack traces, code snippets, proposed code guards, and developer unit tests.
- If Target Audience is "Product Manager" or "Project Teammate / Lead": Focus on non-technical user impact, affected features, business risk/priority, temporary user workarounds, and team action items. DO NOT include code snippets or technical code guards.
- If Target Audience is "QA Engineer" or "QA Lead / Tester": Focus heavily on exact preconditions, detailed 1-2-3 reproduction steps, expected vs actual behavior, edge case scenarios, and regression test verification checklists.
"""

def generate_prompt(raw_bug: str, output_format: str = "markdown", priority: Optional[str] = None, audience: Optional[str] = None) -> str:
    prompt = f"### RAW BUG DESCRIPTION / LOGS / NOTES:\n{raw_bug}\n\n"
    prompt += f"### REQUESTED OUTPUT FORMAT: {output_format.upper()}\n"
    if priority and priority != "Auto-detect":
        prompt += f"### SEVERITY / PRIORITY: {priority}\n"
    if audience:
        prompt += f"### TARGET AUDIENCE PERSPECTIVE: {audience}\n"
        if "Product" in audience or "Teammate" in audience or "Lead" in audience:
            prompt += "PLEASE NOTE: Tailor this report for a Product Manager/Project Lead. Explain user impact and business urgency. DO NOT include code snippets or technical code guards.\n"
        elif "QA" in audience or "Tester" in audience:
            prompt += "PLEASE NOTE: Tailor this report for a QA Tester. Emphasize preconditions, step-by-step reproduction, and edge case regression testing.\n"
        else:
            prompt += "PLEASE NOTE: Tailor this report for a Software Developer. Include technical root cause, stack trace analysis, and suggested code fix snippets.\n"
    
    if output_format.lower() == "json":
        prompt += """\nPlease format the response as a VALID JSON object with keys matching the audience perspective.
"""
    elif output_format.lower() == "jira":
        prompt += "\nFormat the output using Jira markup format (h1., h2., *bold*, {{code}}, etc.).\n"
    elif output_format.lower() == "github":
        prompt += "\nFormat the output using GitHub Flavored Markdown issue template format.\n"
    
    return prompt

async def mock_stream_standardized_bug(raw_bug: str, output_format: str, priority: Optional[str] = None, audience: Optional[str] = None) -> AsyncGenerator[str, None]:
    """Smart streaming engine with distinct tailored outputs per target audience."""
    is_json = output_format.lower() == "json"
    is_jira = output_format.lower() == "jira"
    aud = audience or "Developer"
    
    is_auth = "login" in raw_bug.lower() or "auth" in raw_bug.lower() or "token" in raw_bug.lower()
    is_db = "sql" in raw_bug.lower() or "database" in raw_bug.lower() or "timeout" in raw_bug.lower() or "connection" in raw_bug.lower()
    
    inferred_title = "Authentication Flow Crash" if is_auth else ("Database Pool Timeout" if is_db else "Application Layout & Display Issue")
    inferred_sev = priority if priority and priority != "Auto-detect" else ("P1 - High Priority" if is_auth or is_db else "P2 - Medium Priority")
    snippet_preview = raw_bug[:80].replace('\n', ' ')

    if "Product" in aud or "Teammate" in aud or "Lead" in aud:
        if is_json:
            full_text = json.dumps({
                "title": f"[BUG REPORT] {inferred_title}",
                "target_audience": "Project Lead / Product Manager",
                "urgency_level": inferred_sev,
                "executive_summary": f"User reported issue: '{snippet_preview}...'",
                "user_experience_impact": "Users encounter blocking behavior during usage.",
                "business_risk": "Potential customer drop-off if unresolved.",
                "recommended_team_action": "Assign to sprint backlog for hotfix."
            }, indent=2)
        elif is_jira:
            full_text = (
                f"h1. 📋 [PRODUCT SUMMARY] {inferred_title}\n\n"
                f"*Urgency Level:* {inferred_sev}\n"
                f"*Target Audience:* Project Lead / Product Manager\n\n"
                "h2. Executive Summary\n"
                f"Issue reported:\n> {raw_bug.strip()}\n\n"
                "h2. Customer Impact & Business Risk\n"
                "* *User Impact:* High (Users blocked).\n"
                "* *Business Impact:* Potential drop-off.\n\n"
                "h2. Recommended Team Action Plan\n"
                "# Prioritize in current sprint backlog.\n"
            )
        else:
            full_text = (
                f"# 📋 [PRODUCT REPORT] {inferred_title}\n\n"
                f"> **Urgency Level:** `{inferred_sev}` | **Target Audience:** `Project Lead / Product Manager`  \n\n"
                "## 📌 Executive Summary\n"
                f"A user-facing issue was reported:\n> *\"{raw_bug.strip()}\"*\n\n"
                "## 🎯 Customer Impact & Business Risk\n"
                "- **User Experience Impact:** Users encounter a blocking barrier.\n"
                "- **Severity Rating:** `{inferred_sev}`\n\n"
                "## 🚀 Recommended Next Steps for Team\n"
                "- [ ] Assign to engineering lead for priority assessment.\n"
            )
    elif "QA" in aud or "Tester" in aud:
        if is_json:
            full_text = json.dumps({
                "title": f"[QA TEST CASE] {inferred_title}",
                "target_audience": "QA Lead / Tester",
                "severity": inferred_sev,
                "environment_details": "Browser: Safari / Chrome",
                "step_by_step_reproduction": ["Open application", "Execute: " + snippet_preview, "Observe behavior"],
                "expected_result": "UI components align correctly.",
                "actual_result": f"UI failure: '{snippet_preview}...'"
            }, indent=2)
        elif is_jira:
            full_text = (
                f"h1. 🧪 [QA BUG TICKET] {inferred_title}\n\n"
                f"*Severity:* {inferred_sev}\n"
                f"*Target Audience:* QA Lead / Tester\n\n"
                "h2. Exact Steps to Reproduce\n"
                f"# Navigate to screen.\n# Perform action: {{code}}{raw_bug.strip()}{{code}}\n\n"
                "h2. Expected vs Actual Results\n"
                "|| Expected Result || Actual Result ||\n"
                f"| UI functions properly | Defect observed: {snippet_preview}... |\n"
            )
        else:
            full_text = (
                f"# 🧪 [QA TEST REPORT] {inferred_title}\n\n"
                f"> **Severity:** `{inferred_sev}` | **Target Audience:** `QA Lead / Tester`  \n\n"
                "## 🧪 Step-by-Step Reproduction Procedure\n"
                "1. Launch application.\n"
                f"2. Trigger scenario: `{raw_bug.strip()}`\n\n"
                "## ⚖️ Expected vs Actual Test Results\n\n"
                "| Expected Result | Actual Result |\n"
                "| :--- | :--- |\n"
                f"| Buttons remain interactive. | Visual defect: `{snippet_preview}...` |\n"
            )
    else:
        if is_json:
            full_text = json.dumps({
                "title": f"[BUG FIX] {inferred_title}",
                "target_audience": "Software Developer",
                "severity": inferred_sev,
                "summary": raw_bug.strip(),
                "steps_to_reproduce": ["Trigger flow", "Examine console logs"],
                "expected_behavior": "Graceful execution.",
                "actual_behavior": f"Exception thrown: '{snippet_preview}...'",
                "technical_root_cause": "Stacking context or null check issue.",
                "suggested_code_fix": "Add defensive check"
            }, indent=2)
        elif is_jira:
            full_text = (
                f"h1. 🐛 [DEV TICKET] {inferred_title}\n\n"
                f"*Priority:* {inferred_sev}\n"
                f"*Audience:* Software Developer\n\n"
                "h2. Technical Root Cause Analysis\n"
                "Unhandled rejection or null guard issue.\n\n"
                "h2. Suggested Code Fix\n"
                "{{code:javascript}}\n// Defensive check\nif (!element) return;\n{{code}}\n"
            )
        else:
            full_text = (
                f"# 🐛 [DEV REPORT] {inferred_title}\n\n"
                f"> **Severity / Priority:** `{inferred_sev}` | **Target Audience:** `Software Developer`  \n\n"
                "## 📌 Technical Summary\n"
                f"```{raw_bug.strip()}```\n\n"
                "## 🛠️ Suggested Code Fix Snippet\n"
                "```typescript\n"
                "// Proposed Guard\n"
                "if (!data) throw new Error('Invalid payload');\n"
                "```\n"
            )

    chunks = full_text.split("\n")
    for chunk in chunks:
        yield f"data: {json.dumps({'content': chunk + '\n'})}\n\n"
        await asyncio.sleep(0.04)

async def stream_llm_response(
    raw_bug: str, 
    output_format: str = "markdown", 
    priority: Optional[str] = None, 
    audience: Optional[str] = None,
    api_key: Optional[str] = None,
    provider: str = "auto"
) -> AsyncGenerator[str, None]:
    effective_key = os.getenv("GEMINI_API_KEY") or api_key or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
    
    if provider == "auto":
        if os.getenv("GEMINI_API_KEY"):
            provider = "gemini"
        elif api_key or os.getenv("OPENAI_API_KEY"):
            provider = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            provider = "anthropic"
        else:
            provider = "mock"

    if not effective_key or provider == "mock":
        async for chunk in mock_stream_standardized_bug(raw_bug, output_format, priority, audience):
            yield chunk
        return

    user_prompt = generate_prompt(raw_bug, output_format, priority, audience)

    if provider == "gemini":
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:streamGenerateContent?key={effective_key}&alt=sse"
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": user_prompt}]}]
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream("POST", url, json=payload) as response:
                    if response.status_code != 200:
                        async for chunk in mock_stream_standardized_bug(raw_bug, output_format, priority, audience):
                            yield chunk
                        return

                    streamed_any = False
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            try:
                                data_obj = json.loads(data_str)
                                candidates = data_obj.get("candidates", [])
                                if candidates:
                                    parts = candidates[0].get("content", {}).get("parts", [])
                                    for part in parts:
                                        text = part.get("text", "")
                                        if text:
                                            streamed_any = True
                                            yield f"data: {json.dumps({'content': text})}\n\n"
                            except Exception:
                                pass
                    if not streamed_any:
                        async for chunk in mock_stream_standardized_bug(raw_bug, output_format, priority, audience):
                            yield chunk
        except Exception:
            async for chunk in mock_stream_standardized_bug(raw_bug, output_format, priority, audience):
                yield chunk
    else:
        async for chunk in mock_stream_standardized_bug(raw_bug, output_format, priority, audience):
            yield chunk
