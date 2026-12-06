"""Qwen API adapter: actual provider usage, per-attempt time, and durable logs."""
import json
import time
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


class Meter:
    def __init__(self):
        self.events = []
        self.log_path = None

    def reset(self, log_path):
        self.events = []
        self.log_path = Path(log_path)
        self.log_path.write_text('', encoding='utf-8')

    def record(self, event):
        self.events.append(event)
        if self.log_path:
            with self.log_path.open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(event, ensure_ascii=False) + '\n')

    def summary(self):
        usages = [e['usage'] for e in self.events if e.get('usage')]
        return {
            'api_attempts': len(self.events),
            'api_errors': sum(e.get('error') is not None for e in self.events),
            'usage_complete': all(e.get('usage') is not None for e in self.events),
            'input_tokens': sum(u.get('prompt_tokens', 0) for u in usages),
            'output_tokens': sum(u.get('completion_tokens', 0) for u in usages),
            'total_tokens': sum(u.get('total_tokens', 0) for u in usages),
            'reasoning_tokens': sum((u.get('completion_tokens_details') or {}).get('reasoning_tokens', 0) for u in usages),
            'cached_input_tokens': sum((u.get('prompt_tokens_details') or {}).get('cached_tokens', 0) for u in usages),
            'api_seconds': round(sum(e['seconds'] for e in self.events), 3),
        }


class QwenChat(BaseChatModel):
    model_name: str = 'qwen3.7-max'
    client: Any = Field(exclude=True)
    meter: Any = Field(exclude=True)
    temperature: float = 0.0
    max_tokens: int = 8192
    retries: int = 2
    thinking: bool = False

    @property
    def _llm_type(self):
        return 'qwen-openai-compatible'

    @property
    def _identifying_params(self):
        return {'model_name': self.model_name, 'temperature': self.temperature}

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        role_map = {'human': 'user', 'ai': 'assistant', 'system': 'system'}
        payload = [{'role': role_map[m.type], 'content': m.content} for m in messages]
        # Original ChatExtract binds tiny answer limits. Thinking needs room for
        # reasoning too, so explicitly use the configured budget when enabled.
        budget = self.max_tokens if self.thinking else kwargs.get('max_tokens', self.max_tokens)
        for attempt in range(self.retries + 1):
            started = time.perf_counter()
            event = {'attempt': attempt + 1, 'model': self.model_name, 'max_tokens': budget,
                     'usage': None, 'error': None}
            response = None
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name, messages=payload, temperature=self.temperature,
                    max_tokens=budget, stop=stop, extra_body={'enable_thinking': self.thinking},
                )
                event['usage'] = response.usage.model_dump() if response.usage else None
                event['response_id'] = response.id
                choice = response.choices[0]
                event['finish_reason'] = choice.finish_reason
                if choice.finish_reason == 'length':
                    raise RuntimeError('Qwen output truncated; increase --max-tokens (or disable thinking).')
                content = choice.message.content or ''
                if not content.strip():
                    raise RuntimeError('Qwen returned no final answer.')
            except Exception as exc:
                event['error'] = str(exc)
                event['seconds'] = time.perf_counter() - started
                self.meter.record(event)
                code = getattr(exc, 'status_code', None)
                retryable = response is None and (code is None or code in (408, 409, 429) or code >= 500)
                if not retryable or attempt == self.retries:
                    raise
                time.sleep(min(2 ** attempt, 8))
                continue
            event['seconds'] = time.perf_counter() - started
            self.meter.record(event)
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))],
                              llm_output={'token_usage': event['usage'] or {}, 'model_name': self.model_name})
