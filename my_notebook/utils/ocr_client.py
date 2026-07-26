"""
my_notebook/utils/ocr_client.py
--------------------------------
Client HTTP tương tác với Google Colab GPU Server qua Ngrok:
- Chuyên nhận hình ảnh sơ đồ/tài liệu OCR phức tạp và câu hỏi từ client.
- Đẩy dữ liệu lên GPU Server để xử lý PaddleOCR + Qwen RAG-OCR và trả về kết quả cấu trúc JSON.
"""

import os
import httpx
from my_notebook.config import get_settings


class ColabGPUClient:
    """Client giao tiếp với Google Colab GPU backend cho bài toán RAG-OCR."""

    def __init__(self):
        # Gọi hàm lấy cấu hình chuẩn xác từ hệ thống
        self.settings = get_settings()
        self.base_url = self.settings.colab_ngrok_url

    async def process_rag_ocr(self, image_path: str, question: str) -> dict:
        """Gửi file ảnh và câu hỏi lên Google Colab để chạy PaddleOCR + Qwen trên GPU."""
        if not self.base_url:
            raise ValueError("Cấu hình COLAB_NGROK_URL chưa được thiết lập trong file .env")

        url = f"{self.base_url.rstrip('/')}/api/rag-ocr"

        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Không tìm thấy file tài liệu tại: {image_path}")

        async with httpx.AsyncClient(timeout=180.0) as client:
            with open(image_path, "rb") as f:
                files = {"file": (os.path.basename(image_path), f, "image/png")}
                params = {"question": question}

                response = await client.post(url, files=files, params=params)

                if response.status_code != 200:
                    raise Exception(f"Lỗi xử lý từ GPU Cloud ({response.status_code}): {response.text}")

                return response.json()