import operator
from typing import Annotated, List

from ai_prompter import Prompter
from langchain_core.output_parsers.pydantic import PydanticOutputParser
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from my_notebook.ai.provision import provision_langchain_model
from my_notebook.domain.notebook import vector_search
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class SubGraphState(TypedDict):
    question: str
    term: str
    instructions: str
    results: dict
    answer: str
    ids: list  # Added for provide_answer function


class Search(BaseModel):
    term: str
    instructions: str = Field(
        description="Tell the answering LLM what information you need extracted from this search"
    )


class Strategy(BaseModel):
    reasoning: str
    searches: List[Search] = Field(
        default_factory=list,
        description="You can add up to five searches to this strategy",
    )


class ThreadState(TypedDict):
    question: str
    strategy: Strategy
    answers: Annotated[list, operator.add]
    final_answer: str


async def call_model_with_messages(state: ThreadState, config: RunnableConfig) -> dict:
    try:
        parser = PydanticOutputParser(pydantic_object=Strategy)
        system_prompt = Prompter(prompt_template="ask/entry", parser=parser).render(  # type: ignore[arg-type]
            data=state  # type: ignore[arg-type]
        )
        model_id = config.get("configurable", {}).get("strategy_model")

        # Determine model provider mode
        provider_mode = "local"
        actual_model_id = model_id
        if not actual_model_id:
            try:
                from my_notebook.ai.models import model_manager
                defaults = await model_manager.get_defaults()
                actual_model_id = defaults.default_tools_model or defaults.default_chat_model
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

        if provider_mode == "external":
            from loguru import logger
            from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
            scan_report = scan_text_for_privacy(system_prompt)
            if not scan_report["safe"]:
                logger.warning("Phát hiện thông tin nhạy cảm trong entry prompt của ask graph. Tiến hành che mờ (Redaction).")
                system_prompt = redact_text_for_privacy(system_prompt)

        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "tools",
            max_tokens=2000,
            structured=dict(type="json"),
        )
        # First get the raw response from the model
        ai_message = await model.ainvoke(system_prompt)

        # Clean the thinking content from the response
        message_content = extract_text_content(ai_message.content)
        cleaned_content = clean_thinking_content(message_content)

        # Parse the cleaned JSON content
        strategy = parser.parse(cleaned_content)

        return {"strategy": strategy}
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


async def trigger_queries(state: ThreadState, config: RunnableConfig):
    return [
        Send(
            "provide_answer",
            {
                "question": state["question"],
                "instructions": s.instructions,
                "term": s.term,
            },
        )
        for s in state["strategy"].searches
    ]


async def provide_answer(state: SubGraphState, config: RunnableConfig) -> dict:
    try:
        payload = state
        results = await vector_search(state["term"], 10, True, True)
        if len(results) == 0:
            return {"answers": []}
        payload["results"] = results
        ids = [r["id"] for r in results]
        payload["ids"] = ids
        system_prompt = Prompter(prompt_template="ask/query_process").render(data=payload)  # type: ignore[arg-type]
        model_id = config.get("configurable", {}).get("answer_model")

        # Determine model provider mode
        provider_mode = "local"
        actual_model_id = model_id
        if not actual_model_id:
            try:
                from my_notebook.ai.models import model_manager
                defaults = await model_manager.get_defaults()
                actual_model_id = defaults.default_tools_model or defaults.default_chat_model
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

        if provider_mode == "external":
            from loguru import logger
            from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
            scan_report = scan_text_for_privacy(system_prompt)
            if not scan_report["safe"]:
                logger.warning("Phát hiện thông tin nhạy cảm trong query_process prompt của ask graph. Tiến hành che mờ (Redaction).")
                system_prompt = redact_text_for_privacy(system_prompt)

        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "tools",
            max_tokens=2000,
        )
        ai_message = await model.ainvoke(system_prompt)
        ai_content = extract_text_content(ai_message.content)
        return {"answers": [clean_thinking_content(ai_content)]}
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


async def write_final_answer(state: ThreadState, config: RunnableConfig) -> dict:
    try:
        system_prompt = Prompter(prompt_template="ask/final_answer").render(data=state)  # type: ignore[arg-type]
        model_id = config.get("configurable", {}).get("final_answer_model")

        # Determine model provider mode
        provider_mode = "local"
        actual_model_id = model_id
        if not actual_model_id:
            try:
                from my_notebook.ai.models import model_manager
                defaults = await model_manager.get_defaults()
                actual_model_id = defaults.default_tools_model or defaults.default_chat_model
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

        if provider_mode == "external":
            from loguru import logger
            from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
            scan_report = scan_text_for_privacy(system_prompt)
            if not scan_report["safe"]:
                logger.warning("Phát hiện thông tin nhạy cảm trong final_answer prompt của ask graph. Tiến hành che mờ (Redaction).")
                system_prompt = redact_text_for_privacy(system_prompt)

        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "tools",
            max_tokens=2000,
        )
        ai_message = await model.ainvoke(system_prompt)
        final_content = extract_text_content(ai_message.content)
        return {"final_answer": clean_thinking_content(final_content)}
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


agent_state = StateGraph(ThreadState)
agent_state.add_node("agent", call_model_with_messages)
agent_state.add_node("provide_answer", provide_answer)
agent_state.add_node("write_final_answer", write_final_answer)
agent_state.add_edge(START, "agent")
agent_state.add_conditional_edges("agent", trigger_queries, ["provide_answer"])
agent_state.add_edge("provide_answer", "write_final_answer")
agent_state.add_edge("write_final_answer", END)

graph = agent_state.compile()
