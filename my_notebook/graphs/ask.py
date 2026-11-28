"""
my_notebook/graphs/ask.py
--------------------------
Luồng LangGraph RAG Ask (Q&A chuyên sâu đa bước):
1. call_model_with_messages (Strategy Planning): Phân tích câu hỏi người dùng, lập kế hoạch tìm kiếm (tạo danh sách câu truy vấn con Search Strategy).
2. trigger_queries (Conditional Fan-out): Phân phối (Send) các truy vấn con đến node provide_answer để tìm kiếm vector song song.
3. provide_answer (Vector Search & Extraction): Thực thi vector search trên SurrealDB, tìm các đoạn tri thức phù hợp và rút trích câu trả lời cho từng truy vấn con.
4. write_final_answer (Synthesis & Citation Validation): Tổng hợp toàn bộ câu trả lời con thành đáp án cuối cùng, kiểm tra nghiêm ngặt tính hợp lệ của trích dẫn nguồn (citation validation).
"""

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
from my_notebook.ai.safety import enforce_model_call_policy
from my_notebook.domain.notebook import vector_search
from my_notebook.exceptions import OpenNotebookError
from my_notebook.utils.citations import validate_citations
from my_notebook.utils.error_classifier import classify_error
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content


class SubGraphState(TypedDict):
    """Trạng thái của truy vấn con (sub-query) trong quá trình thực thi RAG song song."""
    question: str
    term: str
    instructions: str
    results: dict
    answer: str
    ids: list  # Added for provide_answer function


class Search(BaseModel):
    """Model đại diện cho một thuật ngữ tìm kiếm kèm chỉ thị trích xuất thông tin."""
    term: str
    instructions: str = Field(
        description="Tell the answering LLM what information you need extracted from this search"
    )


class Strategy(BaseModel):
    """Kế hoạch/Chiến lược tìm kiếm RAG chứa lập luận và danh sách tối đa 5 truy vấn con."""
    reasoning: str
    searches: List[Search] = Field(
        default_factory=list,
        description="You can add up to five searches to this strategy",
    )


class ThreadState(TypedDict):
    """Trạng thái tổng thể của luồng LangGraph Ask."""
    question: str
    strategy: Strategy
    answers: Annotated[list, operator.add]
    context_ids: Annotated[list, operator.add]
    final_answer: str


async def call_model_with_messages(state: ThreadState, config: RunnableConfig) -> dict:
    """Node 1: Phân tích câu hỏi và sinh chiến lược lập kế hoạch tìm kiếm tri thức (Strategy Planning).
    
    Cơ chế thực thi (Mechanisms):
    - [L70-L73]: Nạp Jinja2 template `ask/entry` và Pydantic Strategy OutputParser.
    - [L76-L83]: Gọi enforce_model_call_policy() kiểm tra an toàn dữ liệu trước khi gửi sang LLM.
    - [L85-L93]: Gọi LLM sinh chiến lược truy vấn con theo định dạng JSON.
    - [L95-L100]: Làm sạch thẻ suy luận `<think>` qua clean_thinking_content() và parse ra đối tượng Strategy.
    """
    try:
        parser = PydanticOutputParser(pydantic_object=Strategy)
        system_prompt = Prompter(prompt_template="ask/entry", parser=parser).render(  # type: ignore[arg-type]
            data=state  # type: ignore[arg-type]
        )
        model_id = config.get("configurable", {}).get("strategy_model")

        await enforce_model_call_policy(
            text=system_prompt,
            model_id=model_id,
            destination="graph:ask",
            context_items=state.get("context_ids", state.get("ids", [])),
            default_type="tools",
            persist_report=False,
        )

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
    """Conditional Edge: Phân phối (Send) các truy vấn con đến node provide_answer để chạy RAG vector search song song.
    
    Cơ chế thực thi (Mechanisms):
    - [L112-L121]: Tạo mảng các đối tượng Send("provide_answer", SubGraphState) tương ứng với từng tìm kiếm con để LangGraph tự động chạy song song.
    """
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
    """Node 2: Thực hiện vector search 10 đoạn tương đồng nhất cho từng câu truy vấn con và dùng LLM rút trích câu trả lời ngắn.
    
    Cơ chế thực thi (Mechanisms):
    - [L129-L134]: Gọi vector_search(state["term"], 10) thực hiện Cosine similarity search trên SurrealDB.
    - [L135-L145]: Render prompt `ask/query_process` và kiểm tra Privacy Gate policy.
    - [L147-L158]: Gọi LLM rút trích câu trả lời con và thu thập tập hợp context_ids (source chunk IDs).
    """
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

        await enforce_model_call_policy(
            text=system_prompt,
            model_id=model_id,
            destination="graph:ask",
            context_items=state.get("context_ids", state.get("ids", [])),
            default_type="tools",
            persist_report=False,
        )

        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "tools",
            max_tokens=2000,
        )
        ai_message = await model.ainvoke(system_prompt)
        ai_content = extract_text_content(ai_message.content)
        return {
            "answers": [clean_thinking_content(ai_content)],
            "context_ids": ids,
        }
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


async def write_final_answer(state: ThreadState, config: RunnableConfig) -> dict:
    """Node 3: Tổng hợp kết quả từ tất cả câu trả lời con và xác minh trích dẫn nguồn (Citation Validation).
    
    Cơ chế thực thi (Mechanisms):
    - [L169-L186]: Render template `ask/final_answer` chứa toàn bộ câu trả lời con và gọi LLM sinh tổng hợp đáp án cuối cùng.
    - [L189-L196]: Gọi validate_citations() xác minh bắt buộc tất cả ID trích dẫn phải nằm trong danh sách context_ids hợp lệ.
    """
    try:
        system_prompt = Prompter(prompt_template="ask/final_answer").render(data=state)  # type: ignore[arg-type]
        model_id = config.get("configurable", {}).get("final_answer_model")

        await enforce_model_call_policy(
            text=system_prompt,
            model_id=model_id,
            destination="graph:ask",
            context_items=state.get("context_ids", state.get("ids", [])),
            default_type="tools",
            persist_report=False,
        )

        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "tools",
            max_tokens=16384,
        )
        ai_message = await model.ainvoke(system_prompt)
        final_content = clean_thinking_content(extract_text_content(ai_message.content))
        validation = validate_citations(
            final_content, state.get("context_ids", []), require_citations=True
        )
        if validation.status != "PASS":
            raise ValueError(
                "Ask output failed citation integrity validation: "
                + "; ".join(validation.warnings)
            )
        return {
            "final_answer": final_content,
            "citations": list(validation.valid),
            "citation_status": validation.status,
        }
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


# Xây dựng và biên dịch LangGraph cho luồng RAG Ask
agent_state = StateGraph(ThreadState)
agent_state.add_node("agent", call_model_with_messages)
agent_state.add_node("provide_answer", provide_answer)
agent_state.add_node("write_final_answer", write_final_answer)
agent_state.add_edge(START, "agent")
agent_state.add_conditional_edges("agent", trigger_queries, ["provide_answer"])
agent_state.add_edge("provide_answer", "write_final_answer")
agent_state.add_edge("write_final_answer", END)

graph = agent_state.compile()
