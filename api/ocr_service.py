"""
api/ocr_service.py
-------------------
Dịch vụ OCR xử lý tài liệu hình ảnh:
1. Tiếp nhận file tài liệu tải lên từ API endpoint.
2. Lưu file tạm vào thư mục local data/uploads.
3. Chuyển tiếp HTTP POST request qua đường truyền Ngrok tới Google Colab GPU (PaddleOCR + Qwen LLM) để nhận diện chữ và tự sửa lỗi chính tả.
4. Tự động dọn dẹp file tạm local sau khi nhận phản hồi.
"""

import os
import shutil
from fastapi import UploadFile
import httpx
from my_notebook.config import get_settings


class OcrService:
    """Service điều khiển luồng OCR đẩy file lên GPU Cloud qua Ngrok."""

    def __init__(self):
        self.settings = get_settings()
        self.base_url = self.settings.colab_ngrok_url

    async def extract_clean_text(self, file: UploadFile) -> dict:
        """Lưu file tạm, kiểm tra chính sách provider external, đẩy qua Ngrok lên Colab để PaddleOCR + Sửa lỗi bằng Qwen LLM.
        
        Cơ chế thực thi (Mechanisms):
        - [L27-L33]: Kiểm tra cấu hình COLAB_NGROK_URL và yêu cầu chính sách bảo mật ALLOW_EXTERNAL_PROVIDERS=true.
        - [L36-L44]: Lưu tập tin tải lên thành file tạm local tại `./data/uploads/`.
        - [L46-L55]: Khởi tạo httpx.AsyncClient stream file qua Ngrok POST tới `/api/ocr-extract` trên Google Colab GPU (PaddleOCR nhận dạng chữ + Qwen LLM tự phục hồi cấu trúc Markdown).
        - [L56-L59]: Tự động dọn dẹp xóa file tạm local giải phóng bộ nhớ đĩa.
        """
        if not self.base_url:
            raise ValueError("Cấu hình COLAB_NGROK_URL chưa được thiết lập trong file .env")
        if not self.settings.allow_external_providers:
            raise ValueError(
                "OCR qua Colab là external provider. "
                "Set ALLOW_EXTERNAL_PROVIDERS=true in .env to enable."
            )

        # Tận dụng cấu trúc thư mục data/uploads sẵn có của bạn
        temp_dir = "./data/uploads"
        os.makedirs(temp_dir, exist_ok=True)
        temp_file_path = os.path.join(temp_dir, file.filename)

        try:
            # Ghi file stream
            with open(temp_file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            # Gửi request lên Google Colab GPU
            url = f"{self.base_url.rstrip('/')}/api/ocr-extract"
            async with httpx.AsyncClient(timeout=180.0) as client:
                with open(temp_file_path, "rb") as f:
                    files = {"file": (os.path.basename(temp_file_path), f, "image/png")}
                    response = await client.post(url, files=files)

                    if response.status_code != 200:
                        raise Exception(f"Lỗi xử lý từ GPU Cloud ({response.status_code}): {response.text}")

                    return response.json()
        finally:
            # Xóa file tạm giải phóng ổ đĩa local
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
