from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Any, Tuple
from datetime import datetime, timezone

app = FastAPI(title="Team Task Manager API")

# ==========================================
# 1. IN-MEMORY DATABASE
# ==========================================
tasks_db = [
    {
        "id": 1, 
        "title": "Thiet ke database Shop AI", 
        "description": "Xay dung bang va toi uu index", 
        "assignee": "QuyDev", 
        "priority": 1, 
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2, 
        "title": "Code bo API Authen", 
        "description": "Trien khai filter verify JWT token", 
        "assignee": "FixerQ", 
        "priority": 2, 
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

# ==========================================
# 2. PYDANTIC SCHEMAS (Validation Tầng Gateway)
# ==========================================
class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)
    # strip_whitespace=True giúp tự động xóa khoảng trắng thừa ở đầu/cuối
    assignee: str = Field(..., min_length=1, json_schema_extra={"strip_whitespace": True})
    priority: int = Field(..., ge=1, le=5)

class TaskStatusUpdateSchema(BaseModel):
    # Ràng buộc trạng thái chỉ được phép là một trong 3 giá trị này
    status: str = Field(..., pattern="^(todo|in_progress|done)$")

# Schema chuẩn hóa phản hồi (Unified Envelope)
class APIResponse(BaseModel):
    statusCode: int
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
    timestamp: str
    path: str

# Helper function tạo response chuẩn
def create_response(status_code: int, message: str, path: str, data: Any = None, error: str = None) -> dict:
    return APIResponse(
        statusCode=status_code,
        message=message,
        data=data,
        error=error,
        timestamp=datetime.now(timezone.utc).isoformat() + "Z",
        path=path
    ).model_dump()

# ==========================================
# 3. NGHIỆP VỤ NỘI BỘ (Business Logic)
# ==========================================
def calculate_team_metrics() -> Tuple[int, int, float]:
    """
    Hàm tính toán thuần túy: Không chứa response hay exception của FastAPI.
    Trả về: (tổng_số_công_việc, số_lượng_việc_đã_hoàn_thành, tỷ_lệ_hoàn_thành_phần_trăm)
    """
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return (0, 0, 0.0)
    
    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate = (completed_tasks / total_tasks) * 100
    
    return (total_tasks, completed_tasks, round(completion_rate, 2))

# ==========================================
# 4. ENDPOINTS (Path Operation Functions)
# ==========================================

# Chức năng 1: Lấy danh sách công việc
@app.get("/tasks")
async def get_all_tasks(request: Request, status: Optional[str] = None):
    result = tasks_db
    if status:
        result = [task for task in tasks_db if task["status"] == status]
        
    return JSONResponse(
        status_code=200,
        content=create_response(200, "Lấy danh sách công việc thành công!", request.url.path, data=result)
    )

# Chức năng 2: Tạo công việc mới
@app.post("/tasks")
async def create_task(task_in: TaskCreateSchema, request: Request):
    # Kiểm tra trùng tiêu đề
    for task in tasks_db:
        if task["title"] == task_in.title:
            # Gắn kèm thông tin chi tiết vào HTTPException để Handler xử lý
            raise HTTPException(status_code=400, detail="ERR-TASK-01: Task conflict: Title field duplicates an existing record.||Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!")

    new_id = max([t["id"] for t in tasks_db], default=0) + 1
    
    new_task = {
        "id": new_id,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.assignee.strip(),
        "priority": task_in.priority,
        "status": "todo",
        "created_at": datetime.now(timezone.utc).isoformat() + "Z"
    }
    
    tasks_db.append(new_task)
    
    return JSONResponse(
        status_code=201,
        content=create_response(201, "Khởi tạo công việc mới thành công!", request.url.path, data=new_task)
    )

# Chức năng 3: Cập nhật trạng thái
@app.put("/tasks/{task_id}")
async def update_task_status(task_id: int, status_in: TaskStatusUpdateSchema, request: Request):
    target_task = None
    for task in tasks_db:
        if task["id"] == task_id:
            target_task = task
            break
            
    if not target_task:
        raise HTTPException(status_code=404, detail="ERR-TASK-03: Task not found.||Lỗi: Không tìm thấy công việc này trong hệ thống!")
        
    if target_task["status"] == "done":
        raise HTTPException(status_code=400, detail="ERR-TASK-04: Cannot rollback a completed task.||Lỗi: Công việc đã hoàn thành, không thể cập nhật lùi trạng thái!")
        
    target_task["status"] = status_in.status
    
    return JSONResponse(
        status_code=200,
        content=create_response(200, "Cập nhật tiến độ công việc thành công!", request.url.path, data=target_task)
    )

# Chức năng 4: Thống kê hiệu suất (Sử dụng hàm Tuple)
@app.get("/tasks/analytics/dashboard")
async def get_dashboard_analytics(request: Request):
    # Gọi hàm xử lý tính toán thuần túy và giải nén Tuple
    total, completed, rate = calculate_team_metrics()
    
    data = {
        "total_tasks": total,
        "completed_tasks": completed,
        "completion_rate_percentage": rate
    }
    
    return JSONResponse(
        status_code=200,
        content=create_response(200, "Lấy số liệu thống kê hiệu suất nhóm thành công!", request.url.path, data=data)
    )

# ==========================================
# 5. GLOBAL EXCEPTION HANDLERS (Trạm kiểm soát lỗi)
# ==========================================

# Xử lý lỗi Pydantic Validation (422)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=create_response(
            status_code=422,
            message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
            path=request.url.path,
            error="ERR-VAL-422: Validation error at Request Body fields constraint layout."
        )
    )

# Xử lý lỗi Nghiệp vụ chủ động (HTTPException)
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Tách mã lỗi kỹ thuật và lời nhắn tiếng Việt từ detail (Ví dụ: "ERR-TASK-01||Lỗi tiếng Việt")
    parts = exc.detail.split("||")
    error_code = parts[0]
    message = parts[1] if len(parts) > 1 else "Lỗi hệ thống không xác định."
    
    return JSONResponse(
        status_code=exc.status_code,
        content=create_response(
            status_code=exc.status_code,
            message=message,
            path=request.url.path,
            error=error_code
        )
    )

# Xử lý lỗi Bất ngờ (500) - Che giấu Stack Trace hoàn toàn
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # DEV NOTE: Ở môi trường thực tế, ta sẽ dùng thư viện 'logging' để ghi log lỗi exc xuống file.
    # Nhưng đối với Client, ta chỉ trả về lỗi chung chung, giấu tuyệt đối stack trace.
    return JSONResponse(
        status_code=500,
        content=create_response(
            status_code=500,
            message="Lỗi: Hệ thống gặp sự cố nội bộ. Vui lòng thử lại sau!",
            path=request.url.path,
            error="ERR-SYS-500: Internal Server Error unhandled exception."
        )
    )