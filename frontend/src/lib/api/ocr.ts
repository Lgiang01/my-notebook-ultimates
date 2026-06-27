/**
 * Hàm gửi file ảnh và câu hỏi tương tác lên Vision AI Server (Google Colab / Ngrok)
 * @param file - File ảnh người dùng tải lên từ giao diện (.png, .jpg, ...)
 * @param question - Câu hỏi tùy chọn để trò chuyện, giao tiếp với bức ảnh (Nếu để trống, server mặc định bóc chữ OCR)
 * @returns Chuỗi văn bản (string) phản hồi từ mô hình Qwen
 */
export async function uploadAndExtractOcr(file: File, question?: string): Promise<string> {
  const formData = new FormData();

  // Đóng gói file ảnh vào FormData theo đúng key "file" mà FastAPI yêu cầu
  formData.append("file", file);

  // Nếu người dùng nhập câu hỏi trò chuyện, đính kèm vào FormData theo key "question"
  if (question && question.trim() !== "") {
    formData.append("question", question.trim());
  }

  // ĐƯỜNG DẪN NGROK CỦA BẠN (Hãy cập nhật link mới nhất từ Google Colab vào đây)
  const baseUrl = "https://6529-35-198-251-174.ngrok-free.app";

  try {
    // 1. Gọi đúng đường dẫn /api/ocr-extract khớp với Python
    const response = await fetch(`${baseUrl}/api/ocr-extract`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Vision Server báo lỗi HTTP: ${response.status} ${response.statusText}`);
    }

    // Đọc dữ liệu JSON trả về từ Server
    const data = await response.json();

    // 2. SỬA TẠI ĐÂY: Trả về data.clean_text thay vì data.answer
    if (data && data.clean_text) {
      return data.clean_text;
    }

    // Dự phòng trường hợp chỉ muốn lấy chữ thô không qua xử lý của Qwen
    if (data && data.raw_text) {
      return data.raw_text;
    }

    throw new Error("Cấu trúc dữ liệu phản hồi từ Server không hợp lệ (Thiếu trường 'clean_text').");
  } catch (error: any) {
    console.error("Lỗi trong quá trình kết nối với Vision Server:", error);
    throw new Error(error.message || "Không thể kết nối tới Vision Server. Hãy kiểm tra lại link Ngrok hoặc trạng thái Colab.");
  }
}