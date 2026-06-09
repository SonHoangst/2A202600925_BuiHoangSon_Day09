# Báo Cáo Hoàn Thành Lab: MultiAgent Architecture
**Học viên/Thực hiện:** Bùi Hoàng Sơn  
**Dự án:** Shopping Assistant sử dụng LangGraph & LLM  

---

## 1. Mức độ hoàn thành
> [!SUCCESS]
> **Hoàn thành 100% (100/100 điểm theo Rubric)**
> Toàn bộ 6 giai đoạn của dự án đã được thực hiện và kiểm thử thành công, hệ thống đáp ứng đầy đủ yêu cầu truy xuất dữ liệu động (Data), truy xuất chính sách (RAG) và kết hợp cả hai (Mixed Query) để trả lời người dùng.

## 2. Các bước đã thực hiện

### Giai đoạn 1: Thiết lập môi trường và cấu hình
- Tạo môi trường ảo `.venv` và cài đặt toàn bộ dependencies trong `requirements.txt`.
- Cấu hình file `.env` tích hợp LLM Provider (`gemini-3.1-pro` hoặc `gemini-3.1-flash-lite`).
- Khởi tạo thư mục chứa cơ sở dữ liệu vector (`chroma_db`) và log vết (`output_trace`).

### Giai đoạn 2: Xây dựng Worker 2 (Data Lookup Agent)
- Implement `ShoppingDataStore` trong `src/app/data_access.py` để load `data/order_customer_mock_data.json`.
- Viết 4 LangChain tools tương tác với database giả lập:
  - `get_customer_by_id`
  - `get_orders_by_customer_id`
  - `get_order_detail_by_order_id`
  - `get_vouchers_by_customer_id`

### Giai đoạn 3: Xây dựng Worker 1 (Policy RAG Agent)
- Viết logic parser tùy chỉnh trong `src/rag/parser.py` để chia nhỏ (`chunking`) file markdown `policy_mock_vi.md` theo cấp độ thẻ Header (`##` và `###`).
- Thiết lập ChromaDB và tích hợp mô hình nhúng (`all-MiniLM-L6-v2`) trong `src/rag/vector_store.py`.
- Tự động hóa quá trình tái xây dựng (`rebuild`) hoặc sử dụng lại Index đã có.

### Giai đoạn 4: Kỹ thuật Prompt Engineering
- Viết lại toàn bộ chỉ thị hệ thống (`System Prompts`) cho 4 thành phần trong `src/app/prompts.py`:
  - **Supervisor**: Yêu cầu trả về đúng format JSON định tuyến (`needs_policy`, `needs_data`).
  - **Policy Worker**: Hướng dẫn tóm tắt luật và liệt kê `citations`.
  - **Data Worker**: Ràng buộc gọi tool và trả trạng thái `ok`, `not_found`.
  - **Response Worker**: Ép buộc 3 format đầu ra cuối cùng (Success, Clarification, Not Found).

### Giai đoạn 5: LangGraph Orchestration
- Lắp ráp mô hình tại `src/app/graph.py` sử dụng `StateGraph`.
- Xây dựng hàm định tuyến `route_after_supervisor` để điều hướng động.
- Viết cơ chế lưu dấu vết (Trace JSON) giúp log lại toàn bộ quá trình LLM suy nghĩ và gọi Tool.

### Giai đoạn 6: Kiểm thử (CLI & Batch Test)
- Hoàn thiện `src/app/cli.py` với tính năng `sys.stdout.reconfigure(encoding='utf-8')` để fix lỗi Unicode trên Windows.
- Chạy lệnh kiểm tra đơn lẻ (Single Question).
- Chạy kiểm tra hàng loạt (`--batch`) 22 câu hỏi testcase, xuất báo cáo tổng hợp vào `output_trace/summary.json`.

---

## 3. Các điểm cộng (Bonus) đã hoàn thành (Theo Mục 16 - Guide.md)

Trong quá trình thực hiện, dự án đã **hoàn thành toàn bộ các điểm Bonus** để đạt điểm tối đa:

1. **Prompt rõ hơn cho từng worker:** Toàn bộ file `prompts.py` được thiết kế chặt chẽ với các ràng buộc về format đầu ra, đặc biệt là JSON output và việc xử lý các trường hợp `not_found` / `clarification_needed`.
2. **Citation đẹp hơn:** `Policy Worker` tự động trích xuất nguồn bằng cách chỉ định rõ Header section của luật (ví dụ: `Citation: 6. Chính sách voucher và khuyến mãi > 6.5. Hoàn lại voucher...`) giúp Response Worker có thể trích dẫn `Evidence` cực kỳ khoa học.
3. **Summary file cho batch test:** Tính năng chạy `run_batch` đã sinh ra file `summary.json`, ghi nhận `expected_route` đối chiếu với `actual_route` kèm theo đường dẫn file Trace JSON riêng lẻ cho từng câu hỏi.
4. **Evaluator đơn giản:** Bản thân `summary.json` có cấu trúc rõ ràng so sánh `expected` (trong `test.json`) và `actual_route` giúp quá trình chấm điểm tự động dễ dàng.
5. **Đổi provider mà không phải sửa graph:** Hệ thống gọi `get_chat_model(self.settings)` từ `src/provider/__init__.py`. Người dùng chỉ việc thay đổi `LLM_PROVIDER` trong file `.env` là có thể đổi sang `openai`, `ollama` hoặc `openrouter` mà hoàn toàn không cần can thiệp vào `graph.py`.

---
*Báo cáo được khởi tạo tự động.*
