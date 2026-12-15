"""Only this adapter reads model credentials. Search returns provider metadata, never model prose."""
import json
import os
import threading

from .net import Unavailable, provider

BASE = "https://dashscope.aliyuncs.com"
CHAT = BASE + "/compatible-mode/v1/chat/completions"
NATIVE = BASE + "/api/v1/services/aigc/"


class Model:
    def __init__(self, offline=False):
        self._key = os.getenv("DASHSCOPE_API_KEY", "").strip() if not offline else ""
        self._name = os.getenv("DASHSCOPE_MODEL", "").strip() if not offline else ""
        try:
            self.timeout = min(90, max(8, float(os.getenv("DASHSCOPE_TIMEOUT_SECONDS", "45"))))
        except ValueError:
            self.timeout = 45
        self._lock = threading.Lock()
        self._usage = {"calls": 0, "in_tokens": 0, "out_tokens": 0}
        self._multi = True

    @property
    def configured(self):
        return bool(self._name and self._key)

    @property
    def usage(self):
        with self._lock:
            return self._usage.copy()

    def _call(self, url, body, timeout):
        if not self.configured:
            raise Unavailable("no_model")
        result = provider(url, payload={"model": self._name, **body}, auth=self._key, timeout=timeout)
        if not isinstance(result, dict):
            raise Unavailable("bad_payload")
        usage = result.get("usage") or {}
        with self._lock:
            self._usage["calls"] += 1
            self._usage["in_tokens"] += usage.get("prompt_tokens", usage.get("input_tokens", 0))
            self._usage["out_tokens"] += usage.get("completion_tokens", usage.get("output_tokens", 0))
        return result

    def ask(self, instructions, data, budget):
        body = {
            "messages": [{"role": "system", "content": instructions},
                         {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
            "response_format": {"type": "json_object"}, "temperature": 0.1,
            "enable_thinking": False, "max_tokens": budget,
        }
        result = self._call(CHAT, body, self.timeout)
        try:
            message = result["choices"][0]["message"]["content"]
            output = json.loads(message)
            if not isinstance(output, dict):
                raise ValueError
            return output
        except (KeyError, TypeError, IndexError, ValueError, RecursionError):
            raise Unavailable("bad_model_output") from None

    def search(self, query):
        content = "请联网搜索：" + query + "。列出相关原始网页的标题，优先英文权威实操指南。"
        return self._search(content, "turbo")

    def broad_search(self, query):
        return self._search(query + " practical guide. Find English original guides or tutorials "
                            "by institutions or experts. Titles only.", "max")

    def within_sites(self, query, sites):
        return self._search("Find authoritative instructions on " + query + ". Titles only.",
                            "max", sites)

    def guide_search(self, query):
        return self._search("Please search for the step-by-step tutorial: " + query + ". Titles only.",
                            "turbo", scope="优先查找权威机构、大学、专业协会编写的操作手册或官方教程。")

    def _search(self, content, strategy, sites=None, scope=None):
        for multi in ([True, False] if self._multi else [False]):
            path = "multimodal-generation/generation" if multi else "text-generation/generation"
            body = {
                "input": {"messages": [{"role": "user", "content": [{"text": content}] if multi else content}]},
                "parameters": {
                    "result_format": "message", "enable_thinking": False,
                    "enable_search": True, "max_tokens": 100,
                    "search_options": {"forced_search": True, "enable_source": True,
                                       "search_strategy": strategy},
                },
            }
            if sites:
                body["parameters"]["search_options"]["assigned_site_list"] = sites
            if scope:
                body["parameters"]["search_options"]["intention_options"] = {"prompt_intervene": scope}
            try:
                result = self._call(NATIVE + path, body, min(self.timeout, 19))
            except Unavailable as exc:
                if str(exc) == "http_400" and multi:
                    continue
                raise
            self._multi = multi
            return result.get("output", {}).get("search_info", {}).get("search_results", [])
        return []
