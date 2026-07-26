# api/ocr_service.py
import os
import shutil
from fastapi import UploadFile
import httpx
from my_notebook.config import get_settings

class OcrService:
    def __init__(self):
        self.settings = get_settings()
        self.base_url = self.settings.colab_ngrok_url

    async def extract_clean_text(self, file: UploadFile) -> dict:
        """Lưu file tạm, đẩy qua Ngrok lên Colab để OCR + Sửa lỗi bằng Qwen"""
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
