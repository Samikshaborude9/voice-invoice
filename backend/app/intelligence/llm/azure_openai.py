from openai import AsyncAzureOpenAI

from app.intelligence.llm.base import LLMProvider


class AzureOpenAIProvider(LLMProvider):
    """Azure OpenAI chat completions for structured intent parsing."""

    def __init__(
        self,
        *,
        api_key: str,
        azure_endpoint: str,
        deployment: str,
        api_version: str,
        timeout: int = 60,
    ) -> None:
        self._deployment = deployment
        self._client = AsyncAzureOpenAI(
            api_key=api_key,
            azure_endpoint=azure_endpoint,
            api_version=api_version,
            timeout=timeout,
        )

    @property
    def provider_name(self) -> str:
        return "azure_openai"

    @property
    def model_name(self) -> str:
        return self._deployment

    async def _create_completion(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool,
    ):
        kwargs: dict = {"model": self._deployment, "messages": messages}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            return await self._client.chat.completions.create(**kwargs)
        except Exception as exc:
            lowered = str(exc).lower()
            if json_mode and "response_format" in lowered:
                return await self._create_completion(messages, json_mode=False)
            raise

    async def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        response = await self._create_completion(messages, json_mode=True)

        content = response.choices[0].message.content
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return str(content or "").strip()
