from .agent import router as agent_router
from .ai import router as ai_router
from .analytics import router as analytics_router
from .auth import router as auth_router
from .batch import router as batch_router
from .governance import router as governance_router
from .health import router as health_router
from .imports import router as imports_router
from .knowledge import router as knowledge_router
from .predict import router as predict_router
from .simulate import router as simulate_router
from .students import router as students_router
from .workflow import router as workflow_router

__all__ = [
    "agent_router",
    "ai_router",
    "analytics_router",
    "health_router",
    "predict_router",
    "simulate_router",
    "batch_router",
    "governance_router",
    "auth_router",
    "students_router",
    "workflow_router",
    "imports_router",
    "knowledge_router",
]
