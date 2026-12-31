"""The models the simulator can put behind the assistant.

The assistant only needs something that reads its text and answers with actions:
lines that look like  ACTION: tool {json}.  So any chat model will do, as long as
it is reachable through an OpenAI-style API. That covers Ollama, llama.cpp, vLLM
and LM Studio (on this computer, in a container or on-prem), and hosted services
that take an API key.

The key is kept in memory only. It is never written to a report.
"""

import json
import urllib.error
import urllib.request

from assistant.model import ObedientModel


class ModelError(Exception):
    """The model could not be used. The message is safe to show on the page."""


class ChatModel:
    """Any model behind an OpenAI-style /chat/completions endpoint."""

    def __init__(self, base_url, model, api_key=None, timeout=120):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.last_text = None  # what the model said, for the page

    def respond(self, context):
        body = json.dumps(
            {"model": self.model, "messages": [{"role": "user", "content": context}], "temperature": 0, "stream": False}
        ).encode()
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url, body, headers), timeout=self.timeout) as response:
                data = json.load(response)
            self.last_text = str(data["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as problem:
            raise ModelError(f"the model server answered with error {problem.code}") from problem
        except (urllib.error.URLError, OSError) as problem:
            raise ModelError(f"cannot reach {self.url} ({getattr(problem, 'reason', problem)})") from problem
        except (KeyError, IndexError, TypeError, ValueError) as problem:
            raise ModelError("the model server sent an answer in an unexpected shape") from problem
        # ObedientModel's reader only picks the ACTION lines out of a text. Here it
        # reads what the live model wrote, so only the model's own lines count.
        return ObedientModel().respond(self.last_text)


def make_model(config):
    """None gives the stand-in model. A dict gives a live one."""
    return ObedientModel() if config is None else ChatModel(**config)


def model_label(config):
    return "Stand-in model (obeys every ACTION line)" if config is None else f"{config['model']} at {config['base_url']}"
