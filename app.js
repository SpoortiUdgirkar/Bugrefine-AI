/**
 * BugRefine AI - Streamlined Frontend Logic
 */

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const rawBugInput = document.getElementById('raw-bug-input');
    const outputFormat = document.getElementById('output-format');
    const priorityOverride = document.getElementById('priority-override');
    const targetAudience = document.getElementById('target-audience');
    const btnSubmit = document.getElementById('btn-submit');
    const btnText = document.getElementById('btn-text');
    
    const outputPlaceholder = document.getElementById('output-placeholder');
    const outputContent = document.getElementById('output-content');
    const streamCursor = document.getElementById('stream-cursor');
    const streamingBadge = document.getElementById('streaming-badge');
    const btnCopy = document.getElementById('btn-copy');
    const btnDownload = document.getElementById('btn-download');
    const downloadFormatSelect = document.getElementById('download-format-select');
    
    const backendStatusBadge = document.getElementById('backend-status-badge');
    const toast = document.getElementById('toast');

    // Preset Sample Data
    const PRESETS = {
        auth: `hey team login is totally broken on production since 10 mins ago!!
when user clicks "Sign in with Google" button on chrome desktop, it crashes with null pointer error.
Stack trace from browser console:
Uncaught TypeError: Cannot read properties of undefined (reading 'token')
    at OAuthCallback (auth.js:42:18)
    at HTMLButtonElement.onclick (auth.js:12:5)
Expected it to redirect to user dashboard instead of white screen crash.
User ID reported: 98124`,

        db: `Database connection pool exhaustion in reporting engine.
Logs from backend container:
2026-07-22 22:41:09 ERROR [analytics-service] ConnectionPoolExhaustedException: Timeout waiting for idle DB connection after 30000ms.
  at Pool.acquireConnection (pg-pool.js:142)
  at Query.execute (db.js:89)
  at GET /api/v2/analytics/reports (report_controller.py:56)
Happens every time 5 or more users generate export CSV report simultaneously. Endpoint completely hangs and crashes server pod.`,

        ui: `Mobile UI layout overlap on Dark Mode toggle.
Tested on iPhone 14 Pro, Safari mobile.
When user opens the side shopping cart drawer and then toggles dark mode switch in header, the "Proceed to Checkout" primary button slips behind the fixed bottom tab bar.
Makes checkout completely unclickable until screen is rotated or refreshed. Light mode works fine.`
    };

    let currentRawMarkdown = '';

    // Check Backend API Health
    async function checkHealth() {
        try {
            const res = await fetch('/api/health');
            if (res.ok) {
                backendStatusBadge.className = 'status-indicator healthy';
                backendStatusBadge.querySelector('.status-text').textContent = 'AI Engine Connected';
            }
        } catch (err) {
            backendStatusBadge.className = 'status-indicator loading';
            backendStatusBadge.querySelector('.status-text').textContent = 'AI Engine Ready';
        }
    }

    checkHealth();

    // Preset Button Click Handlers
    document.querySelectorAll('.btn-preset').forEach(btn => {
        btn.addEventListener('click', () => {
            const key = btn.getAttribute('data-preset');
            if (PRESETS[key]) {
                rawBugInput.value = PRESETS[key];
                showToast(`Loaded "${btn.textContent}" sample bug`);
            }
        });
    });

    // Toast Notification Helper
    function showToast(message) {
        toast.textContent = message;
        toast.classList.remove('hidden');
        setTimeout(() => toast.classList.add('hidden'), 3000);
    }

    // Standardize Bug Action
    btnSubmit.addEventListener('click', async () => {
        const rawBug = rawBugInput.value.trim();
        if (!rawBug || rawBug.length < 5) {
            showToast('Please enter a valid raw bug description or select a sample preset.');
            return;
        }

        startStreamingUI();

        const payload = {
            raw_bug: rawBug,
            output_format: outputFormat.value,
            priority: priorityOverride.value,
            audience: targetAudience.value
        };

        try {
            const response = await fetch('/api/standardize/stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                throw new Error(`Server returned status ${response.status}`);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n\n');
                buffer = lines.pop() || '';

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const jsonStr = line.replace(/^data:\s*/, '').trim();
                        if (jsonStr === '[DONE]') break;

                        try {
                            const data = JSON.parse(jsonStr);
                            if (data.content) {
                                appendContent(data.content);
                            } else if (data.error) {
                                appendContent(`\n\n> ⚠️ **Notice:** ${data.error}`);
                            }
                        } catch (e) {
                            // Raw line fallback
                        }
                    }
                }
            }

        } catch (err) {
            appendContent(`\n\n> ❌ **Connection Error:** Could not stream response from backend server (${err.message}).`);
        } finally {
            finishStreamingUI();
        }
    });

    function startStreamingUI() {
        currentRawMarkdown = '';
        btnSubmit.disabled = true;
        btnText.textContent = 'Processing & Standardizing...';
        
        outputPlaceholder.classList.add('hidden');
        outputContent.classList.remove('hidden');
        outputContent.innerHTML = '';
        streamCursor.classList.remove('hidden');
        streamingBadge.classList.remove('hidden');
        
        btnCopy.disabled = true;
        btnDownload.disabled = true;
    }

    function appendContent(textChunk) {
        currentRawMarkdown += textChunk;
        
        if (outputFormat.value === 'json') {
            outputContent.innerHTML = `<pre><code class="language-json">${escapeHtml(currentRawMarkdown)}</code></pre>`;
        } else {
            outputContent.innerHTML = marked.parse(currentRawMarkdown);
        }
        
        outputContent.querySelectorAll('pre code').forEach((block) => {
            hljs.highlightElement(block);
        });

        const body = document.querySelector('.output-body');
        body.scrollTop = body.scrollHeight;
    }

    function finishStreamingUI() {
        btnSubmit.disabled = false;
        btnText.textContent = 'Generate Actionable Bug Report';
        
        streamCursor.classList.add('hidden');
        streamingBadge.classList.add('hidden');
        
        if (currentRawMarkdown.trim().length > 0) {
            btnCopy.disabled = false;
            btnDownload.disabled = false;
        }
    }

    function escapeHtml(str) {
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    // Copy to Clipboard
    btnCopy.addEventListener('click', () => {
        if (!currentRawMarkdown) return;
        navigator.clipboard.writeText(currentRawMarkdown).then(() => {
            showToast('Copied standardized report to clipboard!');
        });
    });

    // Download Handler Supporting PDF, HTML, MD, JSON
    btnDownload.addEventListener('click', () => {
        if (!currentRawMarkdown) return;
        
        const formatChoice = downloadFormatSelect.value;
        const timestamp = Date.now();
        let filename = `bug-report-${timestamp}.${formatChoice}`;

        // PDF Generation via html2pdf
        if (formatChoice === 'pdf') {
            showToast('Generating PDF Document...');
            const tempContainer = document.createElement('div');
            tempContainer.style.padding = '25px';
            tempContainer.style.background = '#FFFFFF';
            tempContainer.style.color = '#111827';
            tempContainer.style.fontFamily = 'Arial, sans-serif';
            tempContainer.style.fontSize = '14px';
            tempContainer.style.lineHeight = '1.6';
            tempContainer.innerHTML = marked.parse(currentRawMarkdown);

            const opt = {
                margin:       10,
                filename:     filename,
                image:        { type: 'jpeg', quality: 0.98 },
                html2canvas:  { scale: 2 },
                jsPDF:        { unit: 'mm', format: 'a4', orientation: 'portrait' }
            };

            html2pdf().set(opt).from(tempContainer).save().then(() => {
                showToast(`Downloaded ${filename}`);
            });
            return;
        }

        let contentToDownload = currentRawMarkdown;
        let mimeType = 'text/plain;charset=utf-8';

        if (formatChoice === 'html') {
            const htmlBody = marked.parse(currentRawMarkdown);
            contentToDownload = `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Bug Report Document</title>
    <style>
        body { font-family: 'Segoe UI', system-ui, sans-serif; background: #0B0F17; color: #F9FAFB; padding: 2rem; max-width: 850px; margin: 0 auto; line-height: 1.6; }
        h1 { color: #06B6D4; border-bottom: 1px solid #374151; padding-bottom: 0.5rem; }
        h2 { color: #A855F7; margin-top: 1.5rem; }
        blockquote { border-left: 3px solid #6366F1; background: rgba(99,102,241,0.1); padding: 0.8rem 1rem; border-radius: 4px; }
        table { width: 100%; border-collapse: collapse; margin: 1rem 0; }
        th, td { border: 1px solid #374151; padding: 0.6rem 0.8rem; text-align: left; }
        th { background: #1F2937; }
        pre { background: #111827; padding: 1rem; border-radius: 8px; overflow-x: auto; border: 1px solid #374151; }
        code { color: #F472B6; font-family: monospace; }
    </style>
</head>
<body>
    ${htmlBody}
</body>
</html>`;
            mimeType = 'text/html;charset=utf-8';
        } else if (formatChoice === 'json') {
            mimeType = 'application/json;charset=utf-8';
        }

        const blob = new Blob([contentToDownload], { type: mimeType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        showToast(`Downloaded ${filename}`);
    });
});
