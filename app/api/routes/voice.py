from fastapi import APIRouter, Response
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["voice"])


VOICE_PAGE_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Jarvis Voice Test</title>
  <style>
    :root {
      color-scheme: only light;
    }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      background: #ffffff;
      color: #111111;
    }
    .wrap {
      max-width: 720px;
      margin: 64px auto;
      padding: 24px;
    }
    h1 {
      margin: 0 0 12px;
      font-size: 2rem;
      font-weight: 700;
    }
    p {
      margin: 0 0 20px;
      line-height: 1.45;
    }
    button {
      appearance: none;
      border: 1px solid #111111;
      background: #ffffff;
      color: #111111;
      padding: 12px 18px;
      border-radius: 8px;
      font-size: 1rem;
      font-weight: 600;
      cursor: pointer;
    }
    button:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .status {
      margin-top: 18px;
      min-height: 1.5rem;
      font-size: 0.95rem;
    }
    .heard, .reply {
      margin-top: 12px;
      padding: 16px;
      border: 1px solid #d6d6d6;
      border-radius: 8px;
      min-height: 2.2rem;
      white-space: pre-wrap;
    }
  </style>
</head>
<body>
  <main class="wrap">
    <h1>Jarvis Voice Test</h1>
    <p>Click Start Listening, speak, then click Stop Listening.</p>
    <button id="listenButton" type="button">Start Listening</button>
    <div id="status" class="status" aria-live="polite">Ready.</div>
    <div id="heard" class="heard" aria-live="polite">I heard: (nothing yet)</div>
    <div id="reply" class="reply" aria-live="polite">Jarvis: (waiting for command)</div>
  </main>

  <script>
    (function () {
      var button = document.getElementById("listenButton");
      var statusEl = document.getElementById("status");
      var heardEl = document.getElementById("heard");
      var replyEl = document.getElementById("reply");

      var SpeechRecognitionClass = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRecognitionClass) {
        button.disabled = true;
        statusEl.textContent = "Speech recognition is not supported in this browser.";
        return;
      }

      var recognition = new SpeechRecognitionClass();
      recognition.lang = "en-US";
      recognition.interimResults = true;
      recognition.continuous = true;
      recognition.maxAlternatives = 1;

      var listening = false;
      var userRequestedStop = false;
      var transcriptFinal = "";
      var latestDisplayText = "";
      var pendingContext = null;
      var CANCEL_WORDS = {
        "cancel": true,
        "exit": true,
        "stop": true,
        "abort": true,
        "quit": true,
        "never mind": true,
        "nevermind": true
      };

      function setIdle() {
        listening = false;
        userRequestedStop = false;
        button.textContent = "Start Listening";
      }

      function isCancelCommand(text) {
        return !!CANCEL_WORDS[(text || "").trim().toLowerCase()];
      }

      function extractPendingContext(routed) {
        var result = routed && routed.result ? routed.result : null;
        if (
          result &&
          typeof result === "object" &&
          result.status === "needs_input" &&
          result.pending_action
        ) {
          return {
            pending_action: result.pending_action,
            collected: result.collected || {},
            missing_fields: result.missing_fields || [],
            ambiguous_time_field: result.ambiguous_time_field || null,
            ambiguous_time_value: result.ambiguous_time_value || null
          };
        }
        return null;
      }

      function renderRouterResult(routed) {
        var route = routed && routed.route ? routed.route : "";
        var tool = routed && routed.tool ? routed.tool : "";
        var result = routed && routed.result ? routed.result : null;

        if (result && typeof result === "object" && result.status === "needs_input") {
          var message = result.message || "I need more information.";
          var question = result.question ? "\\n" + result.question : "";
          return message + question + "\\nSay \\"cancel\\" to stop.";
        }

        if (tool === "lists.get_list_items" && result && Array.isArray(result.items)) {
          var listName = result.list_name || "list";
          if (!result.items.length) {
            return listName + " is empty.";
          }
          var lines = [];
          for (var i = 0; i < result.items.length; i += 1) {
            var item = result.items[i] || {};
            lines.push(String(i + 1) + ". " + ((item.item_text || "").trim() || "(blank)"));
          }
          return listName + "\\n" + lines.join("\\n");
        }

        if (tool === "lists.delete_list" && result && typeof result === "object") {
          var deleteName = result.list_name || "list";
          if ((result.status || "").toLowerCase() === "not_found") {
            return "I couldn't find a list named " + deleteName + ".";
          }
          var removedCount = Number(result.removed_item_count || 0);
          return "Deleted " + deleteName + " and removed " + String(removedCount) + " item(s).";
        }

        if (tool === "calendar.get_calendar_view" && result && result.summary) {
          return result.summary;
        }

        if (typeof result === "string") {
          return result;
        }

        if (result && typeof result === "object") {
          if ((tool === "calendar.add_calendar_event" || tool === "lists.add_list_item") && result.message) {
            return result.message;
          }
          try {
            return JSON.stringify(result, null, 2);
          } catch (error) {
            return String(result);
          }
        }

        if (route === "provider") {
          return "Provider response received.";
        }

        return "Command processed.";
      }

      function runCommand(commandText) {
        var cleanText = (commandText || "").trim();
        if (!cleanText) {
          replyEl.textContent = "Jarvis: (no speech captured)";
          statusEl.textContent = "No speech captured.";
          return;
        }

        if (isCancelCommand(cleanText)) {
          pendingContext = null;
          replyEl.textContent = "Jarvis: Canceled the current follow-up flow.";
          statusEl.textContent = "Canceled.";
          return;
        }

        statusEl.textContent = "Processing command...";
        replyEl.textContent = "Jarvis: (processing...)";

        var payload = { text: cleanText, task_type: "retrieval" };
        if (pendingContext) {
          payload.context = pendingContext;
        }

        fetch("/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(function (response) {
            if (!response.ok) {
              throw new Error("Request failed with status " + response.status);
            }
            return response.json();
          })
          .then(function (routed) {
            pendingContext = extractPendingContext(routed);
            replyEl.textContent = "Jarvis: " + renderRouterResult(routed);
            statusEl.textContent = pendingContext ? "Waiting for follow-up answer..." : "Done.";
          })
          .catch(function (error) {
            var message = error && error.message ? error.message : "Unknown error";
            replyEl.textContent = "Jarvis: I hit an error while processing that command.";
            statusEl.textContent = "Command error: " + message;
          });
      }

      function startListening() {
        transcriptFinal = "";
        latestDisplayText = "";
        listening = true;
        userRequestedStop = false;
        button.textContent = "Stop Listening";
        statusEl.textContent = "Listening...";
        heardEl.textContent = "I heard: (listening...)";
        replyEl.textContent = pendingContext
          ? "Jarvis: (waiting for your follow-up answer)"
          : "Jarvis: (waiting for command)";
        try {
          recognition.start();
        } catch (error) {
          setIdle();
          statusEl.textContent = "Speech start error: " + (error && error.message ? error.message : "Unknown error");
        }
      }

      function stopListening() {
        if (!listening) {
          return;
        }
        userRequestedStop = true;
        statusEl.textContent = "Stopping...";
        try {
          recognition.stop();
        } catch (error) {
          setIdle();
          statusEl.textContent = "Speech stop error: " + (error && error.message ? error.message : "Unknown error");
        }
      }

      button.addEventListener("click", function () {
        if (listening) {
          stopListening();
        } else {
          startListening();
        }
      });

      recognition.onresult = function (event) {
        var interim = "";
        for (var i = event.resultIndex; i < event.results.length; i += 1) {
          var result = event.results[i];
          var transcript = (result[0] && result[0].transcript ? result[0].transcript : "").trim();
          if (!transcript) {
            continue;
          }
          if (result.isFinal) {
            transcriptFinal = (transcriptFinal + " " + transcript).trim();
          } else {
            interim = (interim + " " + transcript).trim();
          }
        }

        latestDisplayText = (transcriptFinal + " " + interim).trim();
        heardEl.textContent = latestDisplayText ? "I heard: " + latestDisplayText : "I heard: (listening...)";
      };

      recognition.onerror = function (event) {
        if (event.error === "aborted" && userRequestedStop) {
          return;
        }
        if (event.error === "no-speech") {
          statusEl.textContent = "Listening... (no speech detected yet)";
          return;
        }
        statusEl.textContent = "Speech error: " + event.error;
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          setIdle();
        }
      };

      recognition.onend = function () {
        if (listening && !userRequestedStop) {
          try {
            recognition.start();
            return;
          } catch (error) {
            setIdle();
            statusEl.textContent = "Speech restart error: " + (error && error.message ? error.message : "Unknown error");
            return;
          }
        }

        var finalText = (transcriptFinal || latestDisplayText || "").trim();
        setIdle();
        if (!finalText) {
          heardEl.textContent = "I heard: (no speech captured)";
          statusEl.textContent = "No speech captured.";
          return;
        }
        heardEl.textContent = "I heard: " + finalText;
        runCommand(finalText);
      };
    })();
  </script>
</body>
</html>
"""


@router.get("/voice", response_class=HTMLResponse)
def voice_page() -> HTMLResponse:
    return HTMLResponse(content=VOICE_PAGE_HTML)


@router.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)
