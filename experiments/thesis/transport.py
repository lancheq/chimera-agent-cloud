"""Local OpenAI-compatible transport with llama.cpp native token counting."""
from hashlib import sha256
from urllib.parse import urlsplit

import httpx

class Backend:
    def __init__(self,config):
        address=config.get("endpoint","http://127.0.0.1:8765")
        parsed=urlsplit(address)
        if parsed.scheme!="http" or parsed.hostname not in ("127.0.0.1","localhost","::1") or parsed.username:
            raise ValueError("Inference endpoint must be local loopback")
        self.client=httpx.Client(base_url=address,timeout=config.get("timeout_seconds",120),
                                 trust_env=False,follow_redirects=False)
        self.model=config["id"]
        self.identity=self.probe()
        self.context=self.identity["context"]
        self.template_sha=self.identity["template"]

    def get(self,path):
        r=self.client.get(path)
        r.raise_for_status()
        return r.json()

    def probe(self):
        p=self.get("/props")
        if self.model not in {m["id"] for m in self.get("/v1/models")["data"]}:
            raise ValueError("Configured model not served at endpoint")
        return {"model":self.model,"context":p["default_generation_settings"]["n_ctx"],
                "template":sha256(p["chat_template"].encode()).hexdigest(),
                "reported_model_path":p.get("model_path")}

    def verify(self):
        if self.probe()!=self.identity:
            raise ValueError("Model or template changed during run")

    def send(self,path,data):
        r=self.client.post(path,json=data)
        r.raise_for_status()
        return r.json()

    def count(self,payload):
        response=self.send("/v1/chat/completions/input_tokens",payload)
        count=response["input_tokens"]
        if type(count) is not int or count<=0:
            raise ValueError("Invalid native token receipt")
        return {"input_tokens":count,"fits":count+payload["max_tokens"]+128<=self.context}
