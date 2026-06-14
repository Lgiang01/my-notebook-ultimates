import asyncio
import sqlite3
from typing import Annotated, Optional

from ai_prompter import Prompter
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from my_notebook.ai.provision import provision_langchain_model
from my_notebook.config import LANGGRAPH_CHECKPOINT_FILE
from my_notebook.domain.notebook import Notebook
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class ThreadState(TypedDict):
    messages: Annotated[list, add_messages]
    notebook: Optional[Notebook]
    context: Optional[str]
    context_config: Optional[dict]
    model_override: Optional[str]


async def call_model_with_messages(state: ThreadState, config: RunnableConfig) -> dict:
    try:
        system_prompt = Prompter(prompt_template="chat/system").render(data=state)  # type: ignore[arg-type]
        payload = [SystemMessage(content=system_prompt)] + state.get("messages", [])
        model_id = config.get("configurable", {}).get("model_id") or state.get(
            "model_override"
        )

        # Determine model provider mode
        provider_mode = "local"
        actual_model_id = model_id
        if not actual_model_id:
            try:
                from my_notebook.ai.models import model_manager
                defaults = await model_manager.get_defaults()
                actual_model_id = defaults.default_chat_model
            except Exception:
                pass

        if actual_model_id:
            try:
                from my_notebook.ai.models import Model
                model_obj = await Model.get(actual_model_id)
                if model_obj:
                    prov = model_obj.provider.lower()
                    if prov in ("openai", "anthropic", "google", "groq", "mistral", "deepseek", "xai", "openrouter"):
                        provider_mode = "external"
                    elif prov in ("ollama", "lm_studio", "local"):
                        provider_mode = "local"
                    else:
                        provider_mode = "private-lan"
            except Exception:
                pass

        # Privacy Gate & Redaction
        if provider_mode == "external":
            from loguru import logger
            from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
            full_payload_text = "\n".join([str(msg.content) for msg in payload])
            scan_report = scan_text_for_privacy(full_payload_text)
            if not scan_report["safe"]:
                logger.warning("Phát hiện thông tin nhạy cảm chuẩn bị gửi lên Cloud AI trong chat graph. Tiến hành che mờ (Redaction).")
                redacted_payload = []
                for msg in payload:
                    if hasattr(msg, "content") and isinstance(msg.content, str):
                        redacted_content = redact_text_for_privacy(msg.content)
                        redacted_payload.append(msg.model_copy(update={"content": redacted_content}))
                    else:
                        redacted_payload.append(msg)
                payload = redacted_payload

        model = await provision_langchain_model(
            str(payload), model_id, "chat", max_tokens=8192
        )

        ai_message = await model.ainvoke(payload)

        # Clean thinking content from AI response (e.g., <think>...</think> tags)
        content = extract_text_content(ai_message.content)
        cleaned_content = clean_thinking_content(content)
        cleaned_message = ai_message.model_copy(update={"content": cleaned_content})

        return {"messages": cleaned_message}
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e



conn = sqlite3.connect(
    LANGGRAPH_CHECKPOINT_FILE,
    check_same_thread=False,
)
memory = SqliteSaver(conn)

agent_state = StateGraph(ThreadState)
agent_state.add_node("agent", call_model_with_messages)
agent_state.add_edge(START, "agent")
agent_state.add_edge("agent", END)
graph = agent_state.compile(checkpointer=memory)
