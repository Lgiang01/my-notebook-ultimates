# Open Notebook Parity Plan

## Mục tiêu

Tài liệu này ghi lại mức độ đối chiếu hiện tại giữa `my-notebook-ultimates` và repo tham khảo:

`/home/nhattu/WorkSpace/GitHub-Repo/open-notebook`

Mục tiêu kỹ thuật là tái sử dụng các workflow/API đã chạy thật của Open Notebook, đổi namespace sang `my_notebook`, và giữ các ràng buộc local-first/private-by-default của My Notebook. Không coi tài liệu này là bằng chứng runtime; bằng chứng runtime nằm ở test và code được nêu bên dưới.

## Router Parity

| Upstream router | Local status | Local file | Ghi chú |
| --- | --- | --- | --- |
| `chat.py` | Implemented | `api/routers/chat.py` | Chat session API đã có test session. |
| `commands.py` | Implemented | `api/routers/commands.py` | Submit/status/list/cancel command job dùng namespace `my_notebook`. |
| `context.py` | Implemented | `api/routers/context.py` | Dựng context source/note theo config tại `/api/notebooks/{notebook_id}/context`. |
| `credentials.py` | Implemented | `api/routers/credentials.py` | Có test credentials/models/settings. |
| `embedding.py` | Implemented | `api/routers/embedding.py` | Đã harden safe error cho 500. |
| `embedding_rebuild.py` | Implemented | `api/routers/embedding_rebuild.py` | Đã harden safe error cho 500. |
| `episode_profiles.py` | Implemented | `api/routers/episode_profiles.py` | CRUD/duplicate episode profile, local schema bỏ legacy provider fields. |
| `insights.py` | Implemented | `api/routers/insights.py` | Get/delete/save-as-note cho source insight. |
| `languages.py` | Implemented | `api/routers/languages.py` | Trả danh sách BCP 47 từ `pycountry`/`babel`. |
| `models.py` | Implemented | `api/routers/models.py` | Mounted tại `/api/models`. |
| `notebooks.py` | Implemented | `api/routers/notebooks.py` | Local có thêm workflow Evidence Workspace. |
| `notes.py` | Implemented | `api/routers/notes.py` | Compatibility endpoint `/api/notes`; AI title dùng `prompt_graph`. |
| `search.py` | Implemented | `api/routers/search.py` | Search/Ask endpoint đã có regression tests. |
| `settings.py` | Implemented | `api/routers/settings.py` | Mounted tại `/api/settings`. |
| `speaker_profiles.py` | Implemented | `api/routers/speaker_profiles.py` | CRUD/duplicate speaker profile, local schema bỏ legacy TTS fields. |
| `source_chat.py` | Implemented | `api/routers/source_chat.py` | Compatibility endpoint và session endpoints đã có tests. |
| `sources.py` | Implemented | `api/routers/sources.py` | Source CRUD/process/retry/transform routes đã port. |
| `transformations.py` | Implemented | `api/routers/transformations.py` | CRUD/execute transformation đã có tests. |
| `podcasts.py` | Implemented/local-first | `api/routers/podcast.py`, `commands/podcast_commands.py` | Local router mounted ở cả `/api/podcast/*` và `/api/podcasts/*`; `/generate`, `/jobs/{job_id}`, retry và delete episode dùng local command/service. Audio generation vẫn tách thành endpoint local riêng. |
| `auth.py` | Local equivalent | `api/auth.py`, `api/main.py` | Local dùng middleware password auth, không cùng router shape. |
| `config.py` | Local equivalent | `api/main.py` | Local expose `/api/config` trong app assembly. |

Local cũng có các router riêng không phải mirror upstream trực tiếp: `clipper.py`, `context_packs.py`, `digest.py`, `exports.py`, `inbox.py`, `privacy.py`, và `recipes.py`. Đây là phần mở rộng local-first hiện có của My Notebook.

## Bằng Chứng Kiểm Thử Hiện Tại

Lần kiểm thử gần nhất:

```bash
.venv/bin/python -m pytest -q
```

Kết quả:

```text
187 passed, 2 warnings
```

Các test bổ sung cho parity trong đợt này:

- `tests/api/test_notes_router.py`
- `tests/api/test_languages_router.py`
- `tests/api/test_commands_router.py`
- `tests/api/test_context_router.py`
- `tests/api/test_insights_router.py`
- `tests/api/test_podcast_profiles_router.py`
- `tests/api/test_podcast.py` alias cases for `/api/podcasts/*`
- `tests/api/test_podcast_commands.py`

## Ưu Tiên Tiếp Theo

1. Nếu cần parity sâu hơn cho podcast, chuẩn hóa audio generation thành command nền riêng thay vì endpoint đồng bộ local.
2. Sau mỗi router, thêm unit test mock domain/service và cập nhật changelog/module docs nếu ảnh hưởng AI, dữ liệu, embedding, privacy hoặc workflow.

## Ràng Buộc Khi Port Phần Còn Thiếu

- Không bulk-copy nguyên file rồi rename đại trà.
- Không đưa `open_notebook`/`OPEN_NOTEBOOK_*` vào active code.
- Không trả raw exception cho client ở lỗi 500.
- Không log secret, API key, token, hoặc full local private path.
- External provider vẫn phải theo opt-in của My Notebook.
- Nếu behavior local khác upstream vì privacy/local-first, phải ghi lý do trong docs.
