from typing import Optional
from ai_prompter import Prompter
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from my_notebook.ai.provision import provision_langchain_model
from my_notebook.ai.safety import enforce_model_call_policy
from my_notebook.domain.notebook import Source
from my_notebook.domain.transformation import DefaultPrompts, Transformation
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class TransformationState(TypedDict):
    input_text: str
    source: Optional[Source]
    transformation: Transformation
    output: str


async def run_transformation(state: TransformationState, config: RunnableConfig) -> dict:
    """Node duy nhất: Thực thi prompt của Transformation biến đổi tri thức và tự động loại bỏ thẻ suy luận <think>.
    
    Cơ chế thực thi (Mechanisms):
    - [L32-L44]: Chuẩn bị prompt mẫu từ Transformation template và văn bản đầu vào.
    - [L47-L54]: Gọi enforce_model_call_policy() kiểm tra an toàn dữ liệu trước khi gửi sang LLM.
    - [L55-L62]: Gọi mô hình LLM và sử dụng clean_thinking_content() loại bỏ thẻ suy luận `<think>` trước khi ghi nhận kết quả output.
    """
    source_obj = state.get("source")
    source: Source = source_obj if isinstance(source_obj, Source) else None  # type: ignore[assignment]
    content = state.get("input_text")
    assert source or content, "No content to transform"
    transformation: Transformation = state["transformation"]

    try:
        if not content:
            content = source.full_text
        transformation_template_text = transformation.prompt
        default_prompts: DefaultPrompts = DefaultPrompts(transformation_instructions=None)
        if default_prompts.transformation_instructions:
            transformation_template_text = f"{default_prompts.transformation_instructions}\n\n{transformation_template_text}"

        transformation_template_text = f"{transformation_template_text}\n\n# INPUT"

        system_prompt = Prompter(template_text=transformation_template_text).render(
            data=state
        )
        content_str = str(content) if content else ""
        payload = [SystemMessage(content=system_prompt), HumanMessage(content=content_str)]
        model_id = config.get("configurable", {}).get("model_id")
        await enforce_model_call_policy(
            text="\n".join(str(message.content) for message in payload),
            model_id=model_id,
            destination="graph:transformation",
            context_items=[source.id] if source and source.id else None,
            default_type="transformation",
            persist_report=False,
        )
        chain = await provision_langchain_model(
            str(payload),
            model_id,
            "transformation",
            max_tokens=8192,
        )

        response = await chain.ainvoke(payload)

        # Clean thinking content from the response
        response_content = extract_text_content(response.content)
        cleaned_content = clean_thinking_content(response_content)

        if source:
            await source.add_insight(transformation.title, cleaned_content)

        return {
            "output": cleaned_content,
        }
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


agent_state = StateGraph(TransformationState)
agent_state.add_node("agent", run_transformation)  # type: ignore[type-var]
agent_state.add_edge(START, "agent")
agent_state.add_edge("agent", END)
graph = agent_state.compile()
