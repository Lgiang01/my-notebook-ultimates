# Tutorial đưa My Notebook vào vận hành

Tài liệu này mô tả các việc cần làm để đưa My Notebook từ trạng thái “build pass” sang trạng thái “vận hành thật” trên môi trường local-first. Thứ tự bên dưới đi theo mức độ ưu tiên: cấu hình runtime, database, schema, seed dữ liệu, model, worker, frontend/backend, kiểm thử luồng thật, rồi đóng gói để người dùng không chuyên kỹ thuật có thể chạy dễ dàng.

## Mục tiêu

Sau khi hoàn thành tutorial này, môi trường vận hành cần có:

- File `.env` thật, không dùng placeholder.
- SurrealDB đang chạy và đã apply migrations.
- Schema đủ field cho Inbox, RAG và model registry.
- Ít nhất một Notebook thật để thao tác trong UI.
- Recipe/Transformation thật, khớp với các recipe mà frontend đang gọi.
- Model local/Ollama được đăng ký trong DB.
- Default model được cấu hình.
- Worker embedding/background command đang chạy.
- Frontend trỏ đúng backend.
- Các mock/demo frontend không che mất lỗi runtime thật.
- Một đường đóng gói đơn giản hơn cho người dùng non-tech.

## 1. Chuẩn bị `.env`

Tạo `.env` từ `.env.example`, sau đó chỉnh các giá trị quan trọng:

```env
API_HOST=127.0.0.1
API_PORT=5055
API_RELOAD=false
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

SURREAL_URL=ws://localhost:8000/rpc
SURREAL_USER=root
SURREAL_PASSWORD=root
SURREAL_NAMESPACE=my_notebook
SURREAL_DATABASE=my_notebook

MY_NOTEBOOK_ENCRYPTION_KEY=<chuoi-bi-mat-dai-tu-sinh>
MY_NOTEBOOK_PASSWORD=<password-local-neu-can>
MY_NOTEBOOK_CLIPPER_TOKEN=<token-co-dinh-cho-web-clipper>

MY_NOTEBOOK_PROVIDER_MODE=local
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_API_BASE=http://localhost:11434
```

Lưu ý:

- Nếu chỉ chạy trên máy local, `API_HOST=127.0.0.1` là an toàn nhất.
- Nếu expose API ra LAN bằng `API_HOST=0.0.0.0`, bắt buộc set `MY_NOTEBOOK_PASSWORD`.
- `MY_NOTEBOOK_ENCRYPTION_KEY` phải là chuỗi mạnh và cố định. Nếu đổi key sau khi đã lưu credential, dữ liệu credential cũ có thể không giải mã được.
- `MY_NOTEBOOK_CLIPPER_TOKEN` nên cố định. Nếu để trống, app sẽ tự sinh token mới mỗi lần restart.

## 2. Khởi động database và Ollama

Chạy SurrealDB:

```bash
make database
```

Nếu dùng Ollama trong Docker Compose:

```bash
docker compose --profile local-ai up -d ollama
```

Nếu đã cài Ollama ngoài Docker:

```bash
ollama serve
```

Pull model tối thiểu:

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

Có thể thay model chat bằng model phù hợp với máy, ví dụ `qwen2.5`, `mistral`, hoặc `llama3.2`.

## 3. Chạy migration DB

Hiện tại `Makefile` chưa tự chạy migration khi `make database` hoặc `make api`, nên cần chạy thủ công:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.async_migrate import MigrationManager

async def main():
    applied = await MigrationManager().apply_pending()
    print("Applied migrations:", [m.name for m in applied])

asyncio.run(main())
PY
```

Sau đó chạy API:

```bash
uv run python run_api.py
```

Ở terminal khác, kiểm tra readiness:

```bash
curl http://localhost:5055/ready
```

Kết quả mong muốn:

```json
{"status":"ok","checks":{"config":{"status":"ok"},"database":{"status":"ok"}}}
```

## 4. Bổ sung schema còn thiếu cho vận hành thật

Trước khi ingest dữ liệu, cần thêm migration mới vì app đang ghi các field chưa có trong schema `source` và bảng `model` chưa được định nghĩa rõ trong migrations hiện tại.

Tạo file:

```text
my_notebook/database/migrations/019_operational_readiness.surrealql
```

Nội dung đề xuất:

```sql
DEFINE FIELD IF NOT EXISTS original_hash ON TABLE source TYPE option<string>;
DEFINE FIELD IF NOT EXISTS source_type ON TABLE source TYPE option<string>;
DEFINE FIELD IF NOT EXISTS status ON TABLE source TYPE option<string> DEFAULT "unprocessed";
DEFINE FIELD IF NOT EXISTS tags ON TABLE source TYPE array DEFAULT [];
DEFINE FIELD IF NOT EXISTS tags.* ON TABLE source TYPE string;
DEFINE FIELD IF NOT EXISTS extraction_report ON TABLE source FLEXIBLE TYPE option<object>;
DEFINE FIELD IF NOT EXISTS command ON TABLE source TYPE option<record<command>>;
DEFINE INDEX IF NOT EXISTS idx_source_status ON TABLE source COLUMNS status;
DEFINE INDEX IF NOT EXISTS idx_source_original_hash ON TABLE source COLUMNS original_hash;

DEFINE TABLE IF NOT EXISTS model SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS name ON TABLE model TYPE string;
DEFINE FIELD IF NOT EXISTS provider ON TABLE model TYPE string;
DEFINE FIELD IF NOT EXISTS type ON TABLE model TYPE string;
DEFINE FIELD IF NOT EXISTS credential ON TABLE model TYPE option<record<credential>>;
DEFINE FIELD IF NOT EXISTS created ON TABLE model TYPE option<datetime> DEFAULT time::now();
DEFINE FIELD IF NOT EXISTS updated ON TABLE model TYPE option<datetime> DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS idx_model_provider_type ON TABLE model COLUMNS provider, type;
```

Sau khi tạo file, chạy lại migration:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.async_migrate import MigrationManager

async def main():
    applied = await MigrationManager().apply_pending()
    print("Applied migrations:", [m.name for m in applied])

asyncio.run(main())
PY
```

## 5. Seed Notebook đầu tiên

Vì UI hiện chưa tạo Notebook thật, seed một notebook ban đầu:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.domain.notebook import Notebook

async def main():
    nb = Notebook(
        name="Sổ tay cá nhân",
        description="Notebook mặc định để lưu tài liệu, ghi chú và chạy RAG.",
        archived=False,
    )
    await nb.save()
    print("Notebook:", nb.id)

asyncio.run(main())
PY
```

Ghi lại ID dạng `notebook:<id>` để dùng khi test Inbox, Studio và export.

## 6. Đăng ký model local

Đồng bộ model từ Ollama:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.ai.model_discovery import sync_provider_models

async def main():
    result = await sync_provider_models("ollama", auto_register=True)
    print("Ollama sync:", result)

asyncio.run(main())
PY
```

Xem danh sách model trong DB:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.repository import repo_query

async def main():
    models = await repo_query("SELECT * FROM model;")
    for m in models:
        print(m["id"], m["provider"], m["type"], m["name"])

asyncio.run(main())
PY
```

Cần có ít nhất:

- Một model `type = "language"` cho chat, ask, recipe, digest và podcast transcript.
- Một model `type = "embedding"` cho vector search.

## 7. Set default models

Chọn ID model chat và embedding từ bước trên, rồi set default:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.repository import repo_query

CHAT_MODEL_ID = "model:REPLACE_WITH_CHAT_MODEL_ID"
EMBED_MODEL_ID = "model:REPLACE_WITH_EMBED_MODEL_ID"

async def main():
    await repo_query(
        """
        UPSERT my_notebook:default_models MERGE {
            default_chat_model: $chat,
            default_transformation_model: $chat,
            default_tools_model: $chat,
            large_context_model: $chat,
            default_embedding_model: $embed
        };
        """,
        {"chat": CHAT_MODEL_ID, "embed": EMBED_MODEL_ID},
    )
    print("Default models configured.")

asyncio.run(main())
PY
```

Kiểm tra lại:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.repository import repo_query

async def main():
    defaults = await repo_query("SELECT * FROM ONLY my_notebook:default_models;")
    print(defaults)

asyncio.run(main())
PY
```

## 8. Seed Recipe/Transformation khớp frontend

Frontend hiện gọi các recipe id:

- `summarize`
- `extract-qa`
- `action-items`

Backend lại tìm `Transformation.get(recipe_id)`, nên cần seed các record có ID khớp:

```bash
uv run python - <<'PY'
import asyncio
from my_notebook.database.repository import repo_query

async def main():
    await repo_query("""
    UPSERT transformation:summarize MERGE {
      name: "summarize",
      title: "Tóm tắt tài liệu nguồn",
      description: "Tạo một bản tóm tắt có cấu trúc.",
      prompt: "Hãy tóm tắt nội dung đầu vào thành các ý chính, kết luận và điểm cần lưu ý.",
      apply_default: false,
      created: time::now(),
      updated: time::now()
    };

    UPSERT transformation:extract-qa MERGE {
      name: "extract-qa",
      title: "Trích xuất Q&A",
      description: "Trích xuất các cặp câu hỏi và trả lời hữu ích.",
      prompt: "Từ nội dung đầu vào, hãy trích xuất các câu hỏi và câu trả lời tương ứng.",
      apply_default: false,
      created: time::now(),
      updated: time::now()
    };

    UPSERT transformation:action-items MERGE {
      name: "action-items",
      title: "Trích xuất công việc",
      description: "Liệt kê các đầu việc cần làm.",
      prompt: "Từ nội dung đầu vào, hãy trích xuất các action items, việc cần làm, người phụ trách nếu có và thời hạn nếu có.",
      apply_default: false,
      created: time::now(),
      updated: time::now()
    };
    """)
    print("Recipes seeded.")

asyncio.run(main())
PY
```

## 9. Chạy worker embedding/background command

`Source.save()` và `Note.save()` submit job qua `surreal_commands`, gồm:

- `embed_source`
- `embed_note`
- `create_insight`

Cần chạy worker riêng:

```bash
uv run surreal-commands-worker
```

Nếu worker cần tham số app/project, xem help:

```bash
uv run surreal-commands-worker --help
```

Trong vận hành thật, nên đưa worker vào `Makefile` hoặc `docker-compose.yml` để tránh quên chạy.

## 10. Chạy backend và frontend

Backend:

```bash
API_RELOAD=false uv run python run_api.py
```

Frontend:

```bash
cd frontend
NEXT_PUBLIC_API_BASE_URL=http://localhost:5055 npm run dev
```

Mở các URL:

```text
http://localhost:3000
http://localhost:5055/health
http://localhost:5055/ready
```

## 11. Test luồng dữ liệu thật

Tạo source vào Notebook:

```bash
curl -X POST http://localhost:5055/api/inbox/items \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Tài liệu test vận hành",
    "text": "Đây là nội dung test cho My Notebook. Hệ thống cần ingest, lưu source, tạo embedding và cho phép hỏi đáp.",
    "notebook_id": "notebook:REPLACE_WITH_NOTEBOOK_ID"
  }'
```

Sau đó vào UI và kiểm tra:

- Mở `/notebooks`.
- Mở Notebook đã seed.
- Chọn source vừa ingest.
- Hỏi trong Copilot.
- Tạo Context Pack.
- Chạy recipe `summarize`.
- Export markdown/json.

## 12. Dọn mock/demo trước khi xem là production

Các điểm nên xử lý tiếp:

- `frontend/src/lib/api/inbox.ts`: bỏ fallback mock data khi backend rỗng/lỗi.
- `frontend/src/lib/api/recipes.ts`: thay hardcoded recipe bằng API list transformations thật.
- `frontend/src/app/(dashboard)/settings/page.tsx`: settings save hiện là giả lập.
- `api/podcast_service.py`: audio đang dummy MP3, chưa TTS thật.
- `my_notebook/utils/embedding.py`: cần bổ sung để `vector_search()` hoạt động thật.

## Checklist hoàn thành

Chạy các lệnh verify:

```bash
uv run python -m compileall api my_notebook
uv run pytest tests/api tests/database
cd frontend && npm run test
cd frontend && npm run build
curl http://localhost:5055/ready
```

Sản phẩm có thể xem là sẵn sàng vận hành local khi:

- Notebook có record thật.
- Inbox không hiện mock item.
- Source ingest thành công.
- Note tạo, sửa, xóa được.
- Chat/Ask gọi model local thành công.
- Recipe tạo output note.
- Daily Digest tạo được note tổng hợp khi có dữ liệu.
- Export sinh file trong `data/exports` hoặc `MY_NOTEBOOK_EXPORT_DIR`.
- Worker embedding không báo lỗi.
- `/ready` trả về database `ok`.

## 13. Công bố cho người dùng non-tech

Sau khi checklist vận hành local đã pass, bước tiếp theo không nên là đưa người dùng một danh sách lệnh dài. Mục tiêu công bố sản phẩm nên là: người dùng tải về, mở một file hoặc chạy một lệnh duy nhất, sau đó truy cập UI và bắt đầu dùng.

### Mục tiêu đóng gói

Phiên bản công bố cho người dùng khác nên đạt các tiêu chí:

- Không yêu cầu người dùng tự viết `.env`.
- Không yêu cầu người dùng tự chạy migration.
- Không yêu cầu người dùng biết SurrealDB, Ollama, worker, backend, frontend là gì.
- Có một lệnh `start` duy nhất để bật toàn bộ hệ thống.
- Có một lệnh `stop` duy nhất để tắt toàn bộ hệ thống.
- Có health screen hoặc status command để biết app đã sẵn sàng.
- Có dữ liệu khởi tạo tối thiểu: Notebook mặc định, recipes mặc định, default model nếu có model local.
- Có hướng dẫn rõ khi máy chưa có Docker/Ollama hoặc thiếu model.

### Gói phân phối đề xuất

Nên ưu tiên một trong hai hướng sau.

Hướng 1: Docker Compose đầy đủ

- Phù hợp nhất cho người dùng có Docker Desktop.
- Đóng gói các service: `api`, `frontend`, `surrealdb`, `worker`, optional `ollama`.
- User chỉ cần chạy:

```bash
docker compose up
```

Hoặc một script thân thiện hơn:

```bash
./start-my-notebook.sh
```

Hướng 2: Desktop launcher

- Phù hợp hơn cho người rất non-tech.
- Dùng Electron/Tauri hoặc một launcher script có giao diện nhỏ.
- Launcher kiểm tra Docker/Ollama, tạo `.env`, chạy migration, bật app, rồi mở trình duyệt.
- Đây là hướng tốt cho bản public beta, nhưng tốn công hơn Docker Compose.

Khuyến nghị thực tế: làm Docker Compose đầy đủ trước, sau đó mới làm desktop launcher.

### Việc cần bổ sung vào codebase trước khi công bố

1. Tạo script bootstrap tự động

Thêm script ví dụ:

```text
scripts/bootstrap-local.sh
scripts/bootstrap-local.ps1
```

Script cần làm:

- Kiểm tra Docker có chạy không.
- Kiểm tra `.env`; nếu chưa có thì tạo từ `.env.example`.
- Tự sinh `MY_NOTEBOOK_ENCRYPTION_KEY`.
- Tự sinh `MY_NOTEBOOK_PASSWORD` nếu chạy LAN mode.
- Tự sinh `MY_NOTEBOOK_CLIPPER_TOKEN`.
- Chạy `uv sync` hoặc build Docker image.
- Chạy migrations.
- Seed Notebook mặc định.
- Seed recipes mặc định.
- Đồng bộ model nếu Ollama đang có model.
- Set default models nếu tìm thấy chat model và embedding model.

2. Tạo script start/stop/status

Thêm các lệnh thân thiện:

```bash
make bootstrap
make app-start
make app-stop
make app-status
make app-logs
```

Hoặc với script:

```bash
./start-my-notebook.sh
./stop-my-notebook.sh
./status-my-notebook.sh
```

`start` nên bật đủ:

- SurrealDB.
- API.
- Frontend.
- Worker.
- Ollama nếu chọn local AI qua Docker.

3. Tự động chạy migration khi API startup

Hiện migration cần chạy thủ công. Trước khi công bố, nên chọn một trong hai cách:

- Chạy migration trong bootstrap script.
- Hoặc chạy migration trong FastAPI lifespan trước khi app ready.

Nếu chọn chạy trong API startup, cần cẩn thận:

- Không chạy migration song song từ nhiều process.
- Log rõ migration nào đã apply.
- Nếu migration fail thì `/ready` phải trả `degraded` hoặc API startup fail rõ ràng.

4. Seed dữ liệu hệ thống idempotent

Seed phải chạy lại nhiều lần mà không tạo trùng dữ liệu. Nên có một module riêng:

```text
my_notebook/database/seed.py
```

Module này nên đảm nhiệm:

- `ensure_default_notebook()`
- `ensure_default_transformations()`
- `ensure_default_podcast_profiles()`
- `ensure_default_models_from_ollama()`
- `ensure_default_model_selection()`

5. Đưa worker vào Docker Compose

Hiện worker cần chạy riêng. Trước khi công bố, thêm service:

```yaml
worker:
  build: .
  command: uv run surreal-commands-worker
  env_file:
    - .env
  depends_on:
    - surrealdb
```

Nếu dùng image production thay vì `uv` trong container, command có thể đổi theo entrypoint thực tế.

6. Đóng gói frontend production

Không nên yêu cầu user chạy `npm run dev`. Bản công bố nên chạy:

```bash
cd frontend && npm run build && npm run start
```

Hoặc build frontend vào Docker image riêng:

```yaml
frontend:
  build:
    context: ./frontend
  environment:
    NEXT_PUBLIC_API_BASE_URL: http://localhost:5055
  ports:
    - "127.0.0.1:3000:3000"
```

7. Tạo trang onboarding trong UI

Khi user mở app lần đầu, UI nên hiển thị wizard:

- Bước 1: kiểm tra database.
- Bước 2: kiểm tra encryption key.
- Bước 3: kiểm tra Ollama.
- Bước 4: chọn hoặc tải model gợi ý.
- Bước 5: tạo Notebook đầu tiên.
- Bước 6: thử ingest một đoạn text mẫu.

Điều này giúp người dùng non-tech không cần đọc log terminal.

8. Bỏ mock frontend hoặc chuyển thành demo mode rõ ràng

Không nên để mock tự động xuất hiện khi backend lỗi, vì user sẽ tưởng app chạy thật. Nên đổi thành:

- Nếu backend lỗi: hiển thị lỗi kết nối rõ.
- Nếu muốn demo: có biến `NEXT_PUBLIC_DEMO_MODE=true`.
- Demo mode phải có nhãn rõ trong UI.

9. Thêm tài liệu cài đặt cho người dùng cuối

Nên tạo tài liệu riêng:

```text
docs/user-installation-guide.md
```

Nội dung chỉ nên gồm:

- Cài Docker Desktop.
- Tải My Notebook.
- Chạy `start-my-notebook`.
- Mở `http://localhost:3000`.
- Cách dừng app.
- Cách backup dữ liệu.
- Cách cập nhật phiên bản mới.

Không đưa quá nhiều chi tiết kỹ thuật vào tài liệu user-facing.

10. Backup, restore và update

Trước khi công bố, cần có luồng an toàn cho dữ liệu người dùng:

```bash
make backup
make restore BACKUP_FILE=...
make update
```

Backup nên bao gồm:

- `surreal_data/`
- `data/`
- `.env` hoặc ít nhất nhắc user lưu `MY_NOTEBOOK_ENCRYPTION_KEY`.

Lưu ý quan trọng: nếu mất `MY_NOTEBOOK_ENCRYPTION_KEY`, credential đã mã hóa có thể không phục hồi được.

### Trải nghiệm mong muốn cho user cuối

Mục tiêu cuối cùng nên là:

```bash
git clone <repo-url>
cd my-notebook-ultimates
./start-my-notebook.sh
```

Script sẽ tự:

- Tạo `.env` nếu chưa có.
- Khởi động services.
- Chạy migrations.
- Seed dữ liệu mặc định.
- Kiểm tra model local.
- Mở trình duyệt tại `http://localhost:3000`.

Với người không dùng terminal, mục tiêu tiếp theo là:

```text
Double click: Start My Notebook
```

Sau đó launcher tự mở UI.

### Checklist công bố public beta

Trước khi gửi cho user khác, cần kiểm tra:

- Cài mới từ máy sạch chạy được bằng một lệnh hoặc một launcher.
- Không cần chỉnh tay `.env` cho luồng local mặc định.
- Không cần chạy migration thủ công.
- Không cần seed Notebook/Recipe thủ công.
- Worker tự chạy cùng app.
- Frontend dùng production build, không dùng dev server.
- App báo lỗi rõ nếu thiếu Docker, thiếu Ollama hoặc thiếu model.
- Có nút hoặc hướng dẫn tải model gợi ý.
- Có hướng dẫn backup/restore.
- Không còn mock data âm thầm.
- Không expose SurrealDB/Ollama/API ra mạng ngoài mặc định.
- Không log secret, token, encryption key.
- Có release note ghi rõ giới hạn: local-first, single-user, beta.

### Lộ trình triển khai khuyến nghị

Thứ tự nên làm sau checklist vận hành:

1. Thêm migration `019_operational_readiness`.
2. Thêm `my_notebook/database/seed.py`.
3. Thêm `scripts/bootstrap-local.sh` và `scripts/bootstrap-local.ps1`.
4. Thêm `make bootstrap`, `make app-start`, `make app-stop`, `make app-status`.
5. Đưa worker vào Docker Compose.
6. Tạo Dockerfile cho API và frontend production.
7. Bỏ mock frontend hoặc thêm demo mode rõ ràng.
8. Tạo onboarding wizard trong UI.
9. Viết `docs/user-installation-guide.md`.
10. Test trên máy sạch trước khi gửi cho user đầu tiên.
