from typing import Any, Optional

from ai_prompter import Prompter
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from my_notebook.ai.provision import provision_langchain_model
from my_notebook.ai.safety import enforce_model_call_policy
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class PatternChainState(TypedDict):
    prompt: str
    parser: Optional[Any]
    input_text: str
    output: str


async def call_model(state: PatternChainState, config: RunnableConfig) -> dict:
    try:
        content = state["input_text"]
        system_prompt = Prompter(
            template_text=state["prompt"], parser=state.get("parser")
        ).render(data=state)
        payload = [SystemMessage(content=system_prompt)] + [HumanMessage(content=content)]
        model_id = config.get("configurable", {}).get("model_id")
        await enforce_model_call_policy(
            text="\n".join(str(message.content) for message in payload),
            model_id=model_id,
            destination="graph:prompt",
            default_type="transformation",
            persist_report=False,
        )
        chain = await provision_langchain_model(
            str(payload),
            model_id,
            "transformation",
            max_tokens=5000,
        )

        response = await chain.ainvoke(payload)

        # Clean thinking tags from response (handles extended thinking models)
        output = clean_thinking_content(extract_text_content(response.content))
        return {"output": output}
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


agent_state = StateGraph(PatternChainState)
agent_state.add_node("agent", call_model)  # type: ignore[type-var]
agent_state.add_edge(START, "agent")
agent_state.add_edge("agent", END)

graph = agent_state.compile()
