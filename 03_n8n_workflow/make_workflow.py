import json
from pathlib import Path

system_prompt = (
    "Ты — AI-ассистент первой линии поддержки. Классифицируй обращение клиента и верни СТРОГО JSON без markdown:\n"
    '{"category": "returns|delivery|billing|other", '
    '"priority": "low|medium|high", '
    '"summary": "краткая суть в 1 предложении", '
    '"needs_clarification": true|false, '
    '"questions": ["уточняющий вопрос"]}\n'
    "Если в тексте не хватает данных (номер заказа, суть проблемы), ставь needs_clarification=true и добавь вопросы."
)

js_code = r"""
const res = $input.item.json;
const webhookBody = $('Webhook').item.json.body || {};

// Если HTTP-узел упал (onError = continueErrorOutput)
if (res.error) {
  return {
    json: {
      status: "manual_review",
      route: "manual_review",
      reason: "LLM request failed: " + JSON.stringify(res.error),
      original: webhookBody
    }
  };
}

const content = res?.choices?.[0]?.message?.content || "";
if (!content.trim()) {
  return {
    json: {
      status: "manual_review",
      route: "manual_review",
      reason: "Empty LLM response",
      original: webhookBody
    }
  };
}

let parsed;
try {
  const cleaned = String(content).replace(/```json/g, "").replace(/```/g, "").trim();
  parsed = JSON.parse(cleaned);
} catch (e) {
  return {
    json: {
      status: "manual_review",
      route: "manual_review",
      reason: "Invalid JSON from LLM: " + e.message,
      raw: content,
      original: webhookBody
    }
  };
}

const validCategories = ["returns", "delivery", "billing", "other"];
const validPriorities = ["low", "medium", "high"];

if (!parsed.category || !validCategories.includes(parsed.category)) {
  return {
    json: {
      status: "manual_review",
      route: "manual_review",
      reason: "Invalid category: " + parsed.category,
      raw: content,
      original: webhookBody
    }
  };
}

return {
  json: {
    status: "auto",
    route: "auto",
    data: {
      category: parsed.category,
      priority: validPriorities.includes(parsed.priority) ? parsed.priority : "medium",
      summary: parsed.summary || "",
      needs_clarification: Boolean(parsed.needs_clarification),
      questions: Array.isArray(parsed.questions) ? parsed.questions : []
    },
    original: webhookBody
  }
};
""".strip()

http_body_expr = (
    '={{ JSON.stringify({'
    'model: "qwen2.5:3b",'
    'temperature: 0,'
    'response_format: { type: "json_object" },'
    'messages: ['
    '{ role: "system", content: ' + json.dumps(system_prompt) + ' },'
    '{ role: "user", content: $json.body.text || "" }'
    ']'
    '}) }}'
)

workflow = {
    "name": "AI Triage — Webhook to Ollama with Fallback",
    "nodes": [
        {
            "id": "node-webhook",
            "name": "Webhook",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "position": [200, 300],
            "parameters": {
                "httpMethod": "POST",
                "path": "ai-triage",
                "responseMode": "responseNode",
                "options": {}
            }
        },
        {
            "id": "node-http",
            "name": "Ollama LLM",
            "type": "n8n-nodes-base.httpRequest",
            "typeVersion": 4.2,
            "position": [460, 300],
            "retryOnFail": True,
            "maxTries": 3,
            "waitBetweenTries": 2000,
            "onError": "continueErrorOutput",
            "parameters": {
                "method": "POST",
                "url": "http://127.0.0.1:11434/v1/chat/completions",
                "sendHeaders": True,
                "headerParameters": {
                    "parameters": [
                        {"name": "Authorization", "value": "Bearer ollama"},
                        {"name": "Content-Type", "value": "application/json"}
                    ]
                },
                "sendBody": True,
                "specifyBody": "json",
                "jsonBody": http_body_expr,
                "options": {}
            }
        },
        {
            "id": "node-code",
            "name": "Validate & Route",
            "type": "n8n-nodes-base.code",
            "typeVersion": 2,
            "position": [720, 240],
            "parameters": {
                "mode": "runOnceForEachItem",
                "jsCode": js_code
            }
        },
        {
            "id": "node-switch",
            "name": "Auto or Manual",
            "type": "n8n-nodes-base.switch",
            "typeVersion": 3.2,
            "position": [980, 240],
            "parameters": {
                "rules": {
                    "values": [
                        {
                            "conditions": {
                                "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                                "conditions": [
                                    {
                                        "leftValue": "={{ $json.route }}",
                                        "rightValue": "auto",
                                        "operator": {"type": "string", "operation": "equals"}
                                    }
                                ],
                                "combinator": "and"
                            },
                            "renameOutput": True,
                            "outputKey": "auto"
                        }
                    ]
                },
                "options": {}
            }
        },
        {
            "id": "node-auto",
            "name": "Auto Queue",
            "type": "n8n-nodes-base.noOp",
            "typeVersion": 1,
            "position": [1240, 160],
            "parameters": {}
        },
        {
            "id": "node-manual",
            "name": "Manual Review",
            "type": "n8n-nodes-base.noOp",
            "typeVersion": 1,
            "position": [1240, 320],
            "parameters": {}
        },
        {
            "id": "node-manual-err",
            "name": "HTTP Error Fallback",
            "type": "n8n-nodes-base.noOp",
            "typeVersion": 1,
            "position": [720, 440],
            "parameters": {}
        },
        {
            "id": "node-respond",
            "name": "Respond to Webhook",
            "type": "n8n-nodes-base.respondToWebhook",
            "typeVersion": 1.1,
            "position": [1520, 240],
            "parameters": {
                "respondWith": "json",
                "responseBody": "={{ $json }}",
                "options": {}
            }
        }
    ],
    "connections": {
        "Webhook": {
            "main": [[{"node": "Ollama LLM", "type": "main", "index": 0}]]
        },
        "Ollama LLM": {
            "main": [
                [{"node": "Validate & Route", "type": "main", "index": 0}],
                [{"node": "HTTP Error Fallback", "type": "main", "index": 0}]
            ]
        },
        "Validate & Route": {
            "main": [[{"node": "Auto or Manual", "type": "main", "index": 0}]]
        },
        "Auto or Manual": {
            "main": [
                [{"node": "Auto Queue", "type": "main", "index": 0}],
                [{"node": "Manual Review", "type": "main", "index": 0}]
            ]
        },
        "Auto Queue": {
            "main": [[{"node": "Respond to Webhook", "type": "main", "index": 0}]]
        },
        "Manual Review": {
            "main": [[{"node": "Respond to Webhook", "type": "main", "index": 0}]]
        },
        "HTTP Error Fallback": {
            "main": [[{"node": "Respond to Webhook", "type": "main", "index": 0}]]
        }
    },
    "settings": {"executionOrder": "v1"}
}

Path("03_n8n_workflow/workflow.json").write_text(
    json.dumps(workflow, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("workflow.json создан")
