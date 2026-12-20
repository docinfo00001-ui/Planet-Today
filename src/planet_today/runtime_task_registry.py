"""Extensible registry for runtime task handlers.

Extensions are injected at worker construction time. Built-in handlers remain
reserved so extensions cannot bypass review, approval, or publication gates.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

TaskHandler = Callable[[dict[str, Any]], Any]


class RuntimeTaskHandlerRegistry:
    """Validate and hold application-specific task handlers."""

    def __init__(self) -> None:
        self._handlers: dict[str, TaskHandler] = {}

    def register(self, task_type: str, handler: TaskHandler) -> None:
        if not isinstance(task_type, str) or not task_type.strip():
            raise ValueError("task_type must not be blank")
        if not callable(handler):
            raise TypeError("task handler must be callable")
        task_type = task_type.strip()
        if task_type in self._handlers:
            raise ValueError(f"Task handler already registered: {task_type}")
        self._handlers[task_type] = handler

    def handlers(self) -> dict[str, TaskHandler]:
        """Return a defensive copy of registered handlers."""
        return dict(self._handlers)

    def extend(self, handlers: dict[str, TaskHandler]) -> None:
        """Add handlers to a worker without replacing existing safety gates."""
        collisions = sorted(set(handlers).intersection(self._handlers))
        if collisions:
            raise ValueError(
                "Task handler already registered: " + ", ".join(collisions)
            )
        handlers.update(self._handlers)


def build_worker_with_extensions(
    database_path: str,
    worker_id: str,
    registry: RuntimeTaskHandlerRegistry,
):
    """Build the standard Planet Today worker with separately registered extensions.

    Built-in task names cannot be overridden. The standard worker remains the
    owner of feed review, editorial approval, bilingual parity and production
    preview gates; extensions can add new task types only.
    """
    if not isinstance(registry, RuntimeTaskHandlerRegistry):
        raise TypeError("registry must be a RuntimeTaskHandlerRegistry")

    from scripts.runtime_worker import build_worker

    worker = build_worker(database_path, worker_id)
    registry.extend(worker.handlers)
    return worker


def runtime_task_registry_from_extensions(extension_registry) -> RuntimeTaskHandlerRegistry:
    """Adapt enabled P1 agent and workflow-stage extensions to worker task handlers.

    ExtensionRegistry remains the authority for contract, capability, enabled-state
    and typed invocation checks. Channel publishing is deliberately not adapted:
    it requires a separate trusted owner-approval verifier and exact package approval.
    """
    from .extension_contracts import ExtensionKind
    from .extension_registry import ExtensionRegistry

    if not isinstance(extension_registry, ExtensionRegistry):
        raise TypeError("extension_registry must be an ExtensionRegistry")

    registry = RuntimeTaskHandlerRegistry()
    for info in extension_registry.list_extensions(enabled_only=True):
        extension_id = info.manifest.extension_id
        kind = info.manifest.kind
        if kind is ExtensionKind.AGENT:
            registry.register(
                f"extension.agent.{extension_id}",
                lambda payload, extension_id=extension_id: extension_registry.run_agent(
                    extension_id, payload
                ),
            )
        elif kind is ExtensionKind.WORKFLOW_STAGE:
            registry.register(
                f"extension.stage.{extension_id}",
                lambda payload, extension_id=extension_id: extension_registry.run_stage(
                    extension_id, payload
                ),
            )
    return registry
