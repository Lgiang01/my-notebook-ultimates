"""
my_notebook/graphs/chat.py
---------------------------
Luồng LangGraph RAG Chat (Hội thoại có trạng thái bộ nhớ):
1. call_model_with_messages: Tiếp nhận ngữ cảnh notebook/nguồn tài liệu, gọi LLM xử lý chat và loại bỏ thẻ suy luận <think>.
2. SurrealDBSaver: Lưu trữ và phục hồi bộ nhớ hội thoại theo thread_id trực tiếp trong SurrealDB.
"""

import asyncio
from typing import Annotated, Optional

from ai_prompter import Prompter
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from my_notebook.ai.provision import provision_langchain_model
from my_notebook.ai.safety import enforce_model_call_policy
from my_notebook.database.checkpoint import SurrealDBSaver
from my_notebook.domain.notebook import Notebook
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class ThreadState(TypedDict):
    """Trạng thái phiên hội thoại Chat bao gồm danh sách tin nhắn và ngữ cảnh Notebook."""
    messages: Annotated[list, add_messages]
    notebook: Optional[Notebook]
    context: Optional[str]
    context_config: Optional[dict]
    model_override: Optional[str]


async def call_model_with_messages(state: ThreadState, config: RunnableConfig) -> dict:
    """Node duy nhất: Thực thi lời gọi mô hình AI Chat kèm kiểm tra chính sách an toàn bảo mật dữ liệu.
    
    Cơ chế thực thi (Mechanisms):
    - [L40-L44]: Render Jinja2 system prompt `chat/system` và đóng gói toàn bộ lịch sử hội thoại `messages`.
    - [L46-L52]: Gọi enforce_model_call_policy() kiểm tra an ninh dữ liệu trước khi gửi request tới LLM.
    - [L54-L58]: Khởi tạo mô hình bất đồng bộ và thực thi model.ainvoke(payload).
    - [L60-L64]: Sử dụng clean_thinking_content() loại bỏ thẻ suy luận `<think>` trước khi trả về kết quả lưu vào bộ nhớ.
    """
    try:
        system_prompt = Prompter(prompt_template="chat/system").render(data=state)  # type: ignore[arg-type]
        payload = [SystemMessage(content=system_prompt)] + state.get("messages", [])
        model_id = config.get("configurable", {}).get("model_id") or state.get(
            "model_override"
        )

        await enforce_model_call_policy(
            text="\n".join(str(message.content) for message in payload),
            model_id=model_id,
            destination="graph:chat",
            default_type="chat",
            persist_report=False,
        )

        model = await provision_langchain_model(
            str(payload), model_id, "chat", max_tokens=16384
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


# Bộ lưu trữ checkpoint trạng thái hội thoại trên SurrealDB
memory = SurrealDBSaver()

# Xây dựng và biên dịch graph Chat có checkpointer
agent_state = StateGraph(ThreadState)
agent_state.add_node("agent", call_model_with_messages)
agent_state.add_edge(START, "agent")
agent_state.add_edge("agent", END)
graph = agent_state.compile(checkpointer=memory)
