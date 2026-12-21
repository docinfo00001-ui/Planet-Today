"""Task lifecycle rules for the Supervisor foundation."""

from dataclasses import dataclass


TASK_STATUSES = {
    "REQUESTED", "PLANNED", "READY", "RUNNING", "REVIEW_REQUIRED",
    "APPROVED", "COMPLETED", "FAILED", "RETRY_PENDING", "BLOCKED",
}

ALLOWED_TRANSITIONS = {
    "REQUESTED": {"PLANNED", "BLOCKED"},
    "PLANNED": {"READY", "BLOCKED"},
    "READY": {"RUNNING", "BLOCKED"},
    "RUNNING": {"REVIEW_REQUIRED", "FAILED", "BLOCKED"},
    "REVIEW_REQUIRED": {"APPROVED", "FAILED", "BLOCKED"},
    "APPROVED": {"COMPLETED", "BLOCKED"},
    "FAILED": {"RETRY_PENDING", "BLOCKED"},
    "RETRY_PENDING": {"READY", "BLOCKED"},
    "BLOCKED": {"PLANNED"},
    "COMPLETED": set(),
}


@dataclass
class Task:
    task_id: str
    title: str
    status: str = "REQUESTED"

    def __post_init__(self) -> None:
        if not self.task_id.strip() or not self.title.strip():
            raise ValueError("task_id and title are required")
        if self.status not in TASK_STATUSES:
            raise ValueError(f"Unknown task status: {self.status}")

    def transition_to(self, next_status: str) -> None:
        if next_status not in TASK_STATUSES:
            raise ValueError(f"Unknown task status: {next_status}")
        if next_status not in ALLOWED_TRANSITIONS[self.status]:
            raise ValueError(
                f"Invalid task transition: {self.status} -> {next_status}"
            )
        self.status = next_status
