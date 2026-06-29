from __future__ import annotations

from typing import Any

from stage1.common import build_capture_template, build_feature_template


def build_stage1_capture_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return build_capture_template(participant_id, session_id, task_id)


def build_stage1_feature_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return build_feature_template(participant_id, session_id, task_id)
