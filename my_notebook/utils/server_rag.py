"""
my_notebook/utils/server_rag.py
--------------------------------
FastAPI Microservice xử lý luồng RAG độc lập:
1. /api/rag-upload: Nạp file PDF, đọc text, chia chunk, nhúng vector bằng Sentence-Transformers và lưu vào SurrealDB.
2. /api/rag-sources: Liệt kê danh sách nguồn tri thức đã nạp.
3. /api/rag-chat: Tìm kiếm vector cosine similarity trên SurrealDB và chuyển ngữ cảnh đến Colab GPU LLM (Qwen) để trả lời.
4. /api/rag-youtube: Ủy quyền cho Colab trích xuất transcript từ đường dẫn YouTube.
5. /api/digest/*: Quản lý bản tổng hợp tri thức hàng ngày (Daily Digest).
"""

import os
import shutil
import requests
import asyncio
import re
import unicodedata
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from surrealdb import Surreal
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv

app = FastAPI()

# CẤU HÌNH CORS CHUẨN: Cho phép mọi kết nối từ Frontend vào không bị chặn
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print("⏳ Đang nạp Embedding Model phù hợp với cấu hình SurrealDB...")
embed_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

load_dotenv()

SURREAL_URL = os.getenv("SURREAL_URL", "ws://localhost:8000/rpc")
SURREAL_USER = os.getenv("SURREAL_USER", "root")
SURREAL_PASS = os.getenv("SURREAL_PASSWORD", "root")
# Dùng namespace từ .env (biến SURREAL_NAMESPACE)
SURREAL_NS = os.getenv("SURREAL_NAMESPACE", "my_notebook")
SURREAL_DB = os.getenv("SURREAL_DATABASE", "my_notebook")

COLAB_URL = "https://6529-35-198-251-174.ngrok-free.app/api/ocr-extract"


def run_db_task(task_fn, *args, **kwargs):
    """Hàm bổ trợ chạy tác vụ database bất đồng bộ trên Threadpool để tránh làm treo Event Loop chính của FastAPI."""
    def wrapper():
        # Dùng with để mở kết nối
        with Surreal(SURREAL_URL) as db:
            # BẮT BUỘC: Đăng nhập và chọn database ở mỗi task
            db.signin({"user": SURREAL_USER, "pass": SURREAL_PASS})
            db.use(SURREAL_NS, SURREAL_DB)

            # Kiểm tra xem đã vào đúng database chưa (Log này sẽ hiện trong Terminal)
            print(f"DEBUG: Đang truy vấn tại NS: {SURREAL_NS}, DB: {SURREAL_DB}")

            return task_fn(db, *args, **kwargs)
    return asyncio.to_thread(wrapper)


def remove_vietnamese_sign(text: str) -> str:
    """Loại bỏ dấu tiếng Việt và ký tự đặc biệt để tạo ID hợp lệ."""
    text = unicodedata.normalize('NFD', text)
    text = ''.join([c for c in text if unicodedata.category(c) != 'Mn'])
    text = text.replace('đ', 'd').replace('Đ', 'D')
    text = re.sub(r'[^a-zA-Z0-9_]', '_', text)
    text = re.sub(r'_+', '_', text)
    return text.strip('_')


# =====================================================================
# 1. ENDPOINT: NẠP FILE PDF (CẤU TRÚC CHUẨN - KHÔNG TREO SERVER)
# =====================================================================
@app.post("/api/rag-upload")
async def rag_upload_pdf(file: UploadFile = File(...)):
    """API Endpoint: Nạp file PDF, phân đoạn text splitter, tính embedding vector và lưu trữ vào SurrealDB.
    
    Cơ chế thực thi (Mechanisms):
    - [L91-L93]: Lưu file PDF tạm vào ổ đĩa local `./temp_docs/`.
    - [L96-L102]: Gọi PyPDFLoader và RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=40) trên Threadpool.
    - [L106-L133]: Lưu record `source` và các `source_embedding` vector chunks vào SurrealDB qua HNSW Cosine Similarity Index.
    """
    temp_dir = "./temp_docs"
    os.makedirs(temp_dir, exist_ok=True)
    temp_file_path = os.path.join(temp_dir, file.filename)

    with open(temp_file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        # Chuyển thao tác đọc file PDF nặng sang Threadpool để giải phóng luồng chính
        def load_and_split():
            loader = PyPDFLoader(temp_file_path)
            docs = loader.load()
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=40)
            return text_splitter.split_documents(docs)

        chunks = await asyncio.to_thread(load_and_split)
        clean_filename = remove_vietnamese_sign(file.filename)
        source_id = f"source:file_{clean_filename}"

        def save_pdf_to_db(db):
            db.query(
                f"""
                INSERT INTO source (id, title, type)
                VALUES (r"{source_id}", $title, 'pdf')
                ON DUPLICATE KEY UPDATE title = $title;
                """,
                {"title": file.filename}
            )

            db.query(f'DELETE source_embedding WHERE source = r"{source_id}";')

            for i, chunk in enumerate(chunks):
                text_content = chunk.page_content
                # Ép embedding chạy luồng riêng để tránh làm nghẽn CPU luồng chính của FastAPI
                vector = embed_model.embed_query(text_content)
                chunk_id = f"source_embedding:chunk_{clean_filename}_{i}"

                db.query(
                    f"""
                    INSERT INTO source_embedding (id, content, embedding, source)
                    VALUES (r"{chunk_id}", $content, $embedding, r"{source_id}")
                    ON DUPLICATE KEY UPDATE content = $content, embedding = $embedding;
                    """,
                    {"content": text_content, "embedding": vector}
                )

        await run_db_task(save_pdf_to_db)
        return {"status": "success", "message": "Đã nạp tri thức PDF thành công!"}
    except Exception as e:
        print(f"❌ LỖI TẠI RAG-UPLOAD: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


# =====================================================================
# 2. ENDPOINT: QUẢN LÝ TÀI LIỆU (ĐÃ FIX BÓC TÁCH MẢNG CHO FRONTEND)
# =====================================================================
@app.get("/api/rag-sources")
async def get_rag_sources():
    """API Endpoint: Truy vấn danh sách tất cả nguồn tài liệu đang lưu trữ trong cơ sở dữ liệu SurrealDB."""
    def fetch_sources(db):
        # 1. Thực hiện truy vấn
        result = db.query("SELECT * FROM source;")

        # 2. XỬ LÝ ĐÚNG CẤU TRÚC:
        # Log cho thấy result ĐANG LÀ danh sách các dict, không cần qua .get('result')
        data = result if isinstance(result, list) else []

        print(f"DEBUG: Số lượng item thực tế: {len(data)}")

        formatted_list = []
        for item in data:
            if isinstance(item, dict):
                # Bóc tách ID, Title, Type
                raw_id = item.get('id')
                formatted_list.append({
                    "id": str(raw_id),
                    "title": item.get("title", "Không tiêu đề"),
                    "type": item.get("type", "pdf")
                })

        print(f"DEBUG: Trả về cho Frontend {len(formatted_list)} nguồn.")
        return formatted_list
    return await run_db_task(fetch_sources)


# =====================================================================
# 3. ENDPOINT: TRÒ CHUYỆN RAG
# =====================================================================
@app.post("/api/rag-chat")
async def rag_chat_endpoint(question: str = Form(...)):
    """API Endpoint: RAG Vector Search (Cosine Similarity) & Gọi Colab LLM sinh câu trả lời kèm lưu lịch sử chat."""
    try:
        # THÊM DÒNG LOG NÀY ĐỂ CHECK VECTOR
        query_vector = await asyncio.to_thread(embed_model.embed_query, question)
        print(f"DEBUG: Vector câu hỏi có độ dài: {len(query_vector)}")
        if len(query_vector) == 0:
            print(" LỖI: Vector câu hỏi bị trống!")

        # def query_vector_search(db):
        #             try:
        #                 # Lấy dữ liệu với điều kiện embedding không rỗng
        #                 sql_query = '''SELECT *, vector::similarity::cosine(embedding, $query_vector) AS similarity
        #                 FROM source_embedding
        #                 WHERE vector::similarity::cosine(embedding, $query_vector) > 0.0
        #                 ORDER BY similarity DESC
        #                 LIMIT 3;'''
        #                 result = db.query(sql_query)

        #                 chunks = result[0].get("result", [])
        #                 print(f"DEBUG: Số lượng chunks lấy được: {len(chunks)}")

        #                 if not chunks:
        #                     return []

        #                 # Kiểm tra embedding của câu hỏi (query_vector)
        #                 if not query_vector or len(query_vector) == 0:
        #                     return []

        #                 query_vec = np.array(query_vector).reshape(1, -1)

        #                 processed_chunks = []
        #                 for chunk in chunks:
        #                     # Kiểm tra xem chunk có key 'embedding' và mảng đó có giá trị không
        #                     emb = chunk.get('embedding')
        #                     if emb and isinstance(emb, list) and len(emb) > 0:
        #                         try:
        #                             db_vec = np.array(emb).reshape(1, -1)
        #                             score = cosine_similarity(query_vec, db_vec)[0][0]
        #                             chunk['score'] = float(score)
        #                             processed_chunks.append(chunk)
        #                         except Exception as e:
        #                             print(f"DEBUG: Lỗi tính toán chunk {chunk.get('id')}: {e}")
        #                             continue

        #                 # Sắp xếp theo score
        #                 processed_chunks.sort(key=lambda x: x['score'], reverse=True)
        #                 return processed_chunks[:3]

        #             except Exception as e:
        #                 print(f"DEBUG: Lỗi nghiêm trọng trong query_vector_search: {str(e)}")
        #                 return []
        # retrieved_chunks = await run_db_task(query_vector_search)
        # if not retrieved_chunks:
        #     return {"status": "success", "answer": "Không tìm thấy nội dung nào liên quan trong kho dữ liệu tri thức.", "sources": []}

        # context_chunks = []
        # raw_source_ids = [item.get("source") for item in retrieved_chunks if item.get("source")]
        # source_ids = []
        # for sid in raw_source_ids:
        #     if isinstance(sid, dict):
        #         source_ids.append(f"{sid.get('tb')}:{sid.get('id')}")
        #     else:
        #         source_ids.append(str(sid))
        # source_ids = list(set(source_ids))

        # for item in retrieved_chunks:
        #     content = item.get("content", "")
        #     if content:
        #         context_chunks.append(content)
        def query_vector_search(db, question):
            # Tạo vector từ câu hỏi ngay trong hàm để đảm bảo biến luôn tồn tại
            query_vector = embed_model.embed_query(question)

            query = """
            SELECT content, source, id,
                vector::similarity::cosine(embedding, $query_vector) AS similarity
            FROM source_embedding
            WHERE vector::similarity::cosine(embedding, $query_vector) > 0.0
            ORDER BY similarity DESC
            LIMIT 3;
            """
            # Truyền query_vector đã tạo vào câu truy vấn
            result = db.query(query, {"query_vector": query_vector})
            chunks = result[0] if isinstance(result, list) and len(result) > 0 else []

            processed_chunks = []
            for item in chunks:
                processed_chunks.append({
                    "content": item.get("content", ""),
                    "source_ids": str(item.get("source", "")),
                    "chunk_id": str(item.get("id", "")),
                    "similarity": item.get("similarity", 0)
                })
            return processed_chunks
        def fetch_titles(db, source_ids):
            if not source_ids: return []

            unique_ids = list(set(source_ids))
            id_list_str = ", ".join([f"r'{sid}'" for sid in unique_ids])

            # Giữ nguyên câu lệnh SELECT
            query = f"SELECT title FROM source WHERE id IN [{id_list_str}];"
            result = db.query(query)

            # Lấy dữ liệu an toàn
            data = result[0] if isinstance(result, list) and len(result) > 0 else []
            print(f"DEBUG: Nội dung của data là: {data}")
            print(f"DEBUG: Kiểu dữ liệu của phần tử đầu tiên là: {type(data[0]) if data else 'Empty'}")
            titles = []
            for r in data:
                if isinstance(r, dict):
                    # Trường hợp kết quả là dict: dùng .get()
                    titles.append(r.get("title", ""))
                elif isinstance(r, str):
                    # Trường hợp kết quả là str (nếu driver trả về trực tiếp giá trị): thêm luôn
                    titles.append(r)

            # Lọc bỏ các chuỗi rỗng
            return [t for t in titles if t]

            # Gọi hàm fetch
            # 1. Tìm chunks

        # 1. Tìm chunks (truyền question vào để hàm tự tạo vector)
        chunks = await run_db_task(lambda db: query_vector_search(db, question))
        print(f"DEBUG: Số lượng chunks lấy được từ vector search: {len(chunks)}")
        context_chunks = [c['content'] for c in chunks]
        source_ids = [c['source_ids'] for c in chunks] # Chú ý: sửa thành source_ids khớp với hàm trên
        print(f"DEBUG: Danh sách source_ids truyền vào fetch_titles: {source_ids}")
        # 2. Lấy tiêu đề nguồn
        sources_used = await run_db_task(lambda db: fetch_titles(db, source_ids))
        print(f"DEBUG: Kết quả từ fetch_titles: {sources_used}")
        # 3. Xây dựng prompt
        context_text = "\n---\n".join(context_chunks)
        source_info = f"\n\nNguồn tài liệu: {', '.join(sources_used)}" if sources_used else ""

        prompt = f"Dựa vào các đoạn trích lục sau để trả lời:\n{context_text}\n{source_info}\n\nCâu hỏi: {question}"

        CURRENT_COLAB_CHAT_URL = COLAB_URL.replace("/api/ocr-extract", "/api/rag-query")

        # Đẩy request HTTP sang Colab ra luồng phụ để giải phóng luồng chính của FastAPI
        def call_colab():
            return requests.post(CURRENT_COLAB_CHAT_URL, data={"question": prompt}, timeout=90)

        response = await asyncio.to_thread(call_colab)

        if response.status_code != 200:
            raise HTTPException(status_code=500, detail="Colab lỗi kết nối")

        response_data = response.json()
        ai_answer = response_data.get("clean_text", "") or response_data.get("result", "Không thể lấy câu trả lời.")

        def save_chat_to_history(db):
            db.query(
                "CREATE chat_history SET question = $question, answer = $answer, sources = $sources, created_at = time::now();",
                {"question": question, "answer": ai_answer, "sources": sources_used}
            )
        await run_db_task(save_chat_to_history)

        return {"status": "success", "answer": ai_answer, "sources": sources_used}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/rag-sources/{source_id}")
async def delete_rag_source(source_id: str):
    full_source_id = source_id if source_id.startswith("source:") else f"source:{source_id}"
    def destroy_source(db):
        db.query(f"DELETE `{full_source_id}`;")
        db.query(f"DELETE source_embedding WHERE source = `{full_source_id}`;")
    await run_db_task(destroy_source)
    return {"status": "success", "message": "Đã xóa tài liệu thành công!"}

# Thêm vào file server_rag.py của bạn
# Cập nhật endpoint YouTube để khớp hoàn toàn với Colab
@app.post("/api/rag-youtube")
async def rag_youtube_proxy(video_url: str = Form(...)):
    try:
        # Đường dẫn tới API xử lý YouTube bên Colab (dùng đúng endpoint đã khai báo bên Colab)
        # Nếu Colab đã sửa thành /api/process-youtube thì để nguyên thế này:
        COLAB_YOUTUBE_URL = COLAB_URL.replace("/api/ocr-extract", "/api/process-youtube")

        def call_colab():
            # Gửi video_url sang Colab
            return requests.post(COLAB_YOUTUBE_URL, data={"video_url": video_url}, timeout=180)

        response = await asyncio.to_thread(call_colab)

        if response.status_code == 200:
            result = response.json()
            # Ở đây bạn có thể thêm logic lưu transcript từ result vào SurrealDB
            return result
        else:
            raise HTTPException(status_code=response.status_code, detail="Colab lỗi xử lý")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi kết nối Colab: {str(e)}")
# =====================================================================
# 4. ENDPOINT: QUẢN LÝ DIGEST (THÊM VÀO SERVER_RAG.PY)
# =====================================================================

@app.get("/api/digest/latest")
async def get_latest_digest():
    # Tạm thời trả về dữ liệu mẫu để hết lỗi 404
    # Bạn sẽ thay thế bằng logic truy vấn SurrealDB sau
    return {
        "id": "1",
        "title": "Tổng hợp hôm nay",
        "date": "2026-06-23",
        "content": "Hệ thống đang hoạt động tốt.",
        "sourcesInDigest": [],
        "notesInDigest": [],
        "openQuestions": [],
        "todoNext": [],
        "createdAt": "2026-06-23T11:00:00Z"
    }

@app.get("/api/digest/summary")
async def get_daily_summary():
    return {
        "sourcesCount": 0,
        "notesCount": 0,
        "recentSources": [],
        "recentNotes": []
    }

# Thêm vào file server_rag.py
@app.post("/api/digest/generate")
async def generate_digest_endpoint():
    try:
        # 1. Ở đây bạn sẽ thêm logic lấy dữ liệu từ SurrealDB
        # 2. Gọi Qwen để tóm tắt
        # Tạm thời trả về object giả lập để Frontend nhận được dữ liệu và hết lỗi 404
        return {
            "id": "new_digest_123",
            "title": "Tóm tắt mới sinh",
            "date": "2026-06-23",
            "content": "Đây là nội dung tóm tắt được sinh tự động.",
            "sourcesInDigest": [],
            "notesInDigest": [],
            "openQuestions": ["Câu hỏi 1?"],
            "todoNext": ["Việc cần làm 1"],
            "createdAt": "2026-06-23T11:30:00Z"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # Đảm bảo port chạy độc lập 8001 thông thoáng, không trùng port 8000 của SurrealDB gốc
    uvicorn.run("server_rag:app", host="127.0.0.1", port=5055, reload=True)