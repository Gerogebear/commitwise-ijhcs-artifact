from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from urllib import error, request
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import (  # noqa: E402
    build_llm_output_template,
    compact_code_packet_for_llm,
    ensure_dirs,
    extract_fatigue_score_seq_from_summary,
    fatigue_label_from_score,
    format_stage2_fatigue_summary,
    iter_schedule_sessions,
    llm_input_path,
    llm_output_path,
    neutralize_feature_evidence_for_llm,
    read_json,
    rollup_path,
    write_json,
)


def _rollup_fatigue_score(score_seq: list[float], context_packet: dict[str, Any]) -> float:
    sleep_min = context_packet.get('sleep_last_night_min')
    low_sleep = isinstance(sleep_min, int) and sleep_min < 345
    if not score_seq:
        return 3.6 if low_sleep else 1.8
    mean_score = sum(score_seq) / len(score_seq)
    max_score = max(score_seq)
    trend = score_seq[-1] - score_seq[0] if len(score_seq) >= 2 else 0.0
    rolled = (mean_score * 0.88) + (max_score * 0.12)
    if trend > 0:
        rolled += min(0.6, trend * 0.18)
    if low_sleep:
        rolled += 0.55
    elif isinstance(sleep_min, int) and sleep_min >= 450:
        rolled -= 0.2
    return max(1.0, min(9.0, rolled))


def _code_risk(code_packet: dict[str, Any]) -> float:
    diff_stats = code_packet.get('diff_stats', {})
    files_changed = float(diff_stats.get('files') or 0)
    added = float(diff_stats.get('added') or 0)
    deleted = float(diff_stats.get('deleted') or 0)
    focus_blocks = code_packet.get('focus_blocks', [])
    text_parts: list[str] = []
    commit_message = code_packet.get('commit_message')
    if isinstance(commit_message, str):
        text_parts.append(commit_message)
    for block in focus_blocks:
        if isinstance(block, dict):
            for key in ('file_path', 'block_name', 'before_code', 'after_code', 'summary'):
                value = block.get(key)
                if isinstance(value, str):
                    text_parts.append(value)
        elif isinstance(block, str):
            text_parts.append(block)
    text = '\n'.join(text_parts).lower()
    debt_cues = (
        'fragile',
        'late-session patch',
        'old_rule_still_ok',
        'old_month_window',
        'zero_case_again',
        'archived_seed_id_reuse',
        'rank_weight',
        'accepts_old_wording',
        'summary_missing_high_priority',
        'legacy_abbreviation_fallback',
        'hides_completed_seed',
        'priority_bucket',
        'old_report',
        'cli_copy',
        'legacy_open_overdue',
        'rank weights',
        'handoff',
        'side by side',
        'mismatch',
    )
    cue_hits = sum(1 for cue in debt_cues if cue in text)
    structural_risk = files_changed * 0.18 + added * 0.006 + deleted * 0.008 + len(focus_blocks) * 0.18
    if cue_hits:
        return max(structural_risk, 2.5 + min(cue_hits, 4) * 0.7)
    return structural_risk


def _code_risk_label(code_packet: dict[str, Any]) -> str:
    score = _code_risk(code_packet)
    if score < 2.0:
        return 'low'
    if score < 5.0:
        return 'medium'
    return 'high'


def _has_named_quick_check(code_packet: dict[str, Any]) -> bool:
    parts: list[str] = []
    commit_message = code_packet.get('commit_message')
    if isinstance(commit_message, str):
        parts.append(commit_message)
    for block in code_packet.get('focus_blocks', []):
        if not isinstance(block, dict):
            continue
        for key in ('file_path', 'block_name', 'before_code', 'after_code'):
            value = block.get(key)
            if isinstance(value, str):
                parts.append(value)
    text = '\n'.join(parts).lower()
    quick_cues = ('tests/quick', 'quick test', 'unit test', 'focused script', 'targeted reproduction')
    return any(cue in text for cue in quick_cues)


def _recommended_action(label: str, score_seq: list[float], code_packet: dict[str, Any], context_packet: dict[str, Any]) -> str:
    sleep_min = context_packet.get('sleep_last_night_min')
    low_sleep = isinstance(sleep_min, int) and sleep_min < 345
    rolled_score = _rollup_fatigue_score(score_seq, context_packet)
    if not score_seq:
        return 'FATIGUE_AWARENESS' if low_sleep else 'PASSIVE_STATUS_TAG'
    risk = _code_risk(code_packet)
    if risk >= 2.0:
        return 'CODE_QUALITY_WARNING'
    if label == 'heavy' or (low_sleep and rolled_score >= 5.8):
        return 'FATIGUE_AWARENESS'
    return 'PASSIVE_STATUS_TAG'


def _placeholder_result(rollup_payload: dict[str, Any]) -> dict[str, Any]:
    """Dev-only fallback used only when backend=placeholder is explicitly requested."""
    fatigue_score_seq = [
        float(v)
        for v in rollup_payload.get('fatigue_packet', {}).get('fatigue_score_seq', [])
        if isinstance(v, (int, float))
    ]
    code_packet = rollup_payload.get('code_packet', {})
    context_packet = rollup_payload.get('context_packet', {})
    rolled_score = _rollup_fatigue_score(fatigue_score_seq, context_packet)
    fatigue_label = fatigue_label_from_score(rolled_score)
    code_risk = _code_risk_label(code_packet)
    recommended_action = _recommended_action(fatigue_label, fatigue_score_seq, code_packet, context_packet)
    quick_check = 'yes' if _has_named_quick_check(code_packet) else 'no'
    return {
        'fatigue_label': fatigue_label,
        'code_risk': code_risk,
        'recommended_action': recommended_action,
        'cot': (
            f'Rolled fatigue score {rolled_score:.1f} maps to {fatigue_label}; '
            f'code risk is {code_risk}; cheap quick check is {quick_check}, so action is {recommended_action}.'
        ),
        'code_quality_suggestion': (
            'Revisit the visible quality-debt cue before committing.'
            if recommended_action == 'CODE_QUALITY_WARNING'
            else 'No code-quality warning.'
        ),
    }


def _prepare_evidence_packet_for_prompt(evidence_packet: dict[str, Any]) -> dict[str, Any]:
    prompt_packet = dict(evidence_packet)

    score_seq = extract_fatigue_score_seq_from_summary(prompt_packet.get('fatigue_summary'))
    if score_seq:
        prompt_packet['fatigue_summary'] = format_stage2_fatigue_summary(score_seq)

    prompt_packet['feature_evidence'] = neutralize_feature_evidence_for_llm(prompt_packet.get('feature_evidence'))

    code_packet = prompt_packet.get('code_packet')
    if isinstance(code_packet, dict):
        prompt_packet['code_packet'] = compact_code_packet_for_llm(code_packet)

    return prompt_packet


def _build_prompt_verbose(llm_input_payload: dict[str, Any]) -> str:
    evidence_packet = llm_input_payload.get('evidence_packet', {}) or {}
    scene_summary = evidence_packet.get('scene_summary') or 'No scene summary provided.'
    prompt_evidence_packet = _prepare_evidence_packet_for_prompt(evidence_packet)
    prompt_evidence_packet.pop('scene_summary', None)
    prompt_packet = prompt_evidence_packet
    return (
        'You are CommitWiseRawPlanner.\n'
        '\n'
        'At commit time, infer one fatigue_label, one code_risk, one recommended_action, and one cot paragraph from the packet evidence.\n'
        'Also output one code_quality_suggestion string.\n'
        'This is a label-decision task, not a code review task. Use only the packet evidence. Return JSON only.\n'
        '\n'
        'Allowed labels:\n'
        '- fatigue_label: awake | mild | heavy\n'
        '- code_risk: low | medium | high\n'
        '- recommended_action: PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING\n'
        '\n'
        '<scene_context>\n'
        f'{scene_summary}\n'
        '</scene_context>\n'
        '\n'
        '<scene_use_rule>\n'
        'scene_context is neutral narrative background only.\n'
        'You may use it to begin cot with a short situated phrase, but do not interpret sleep, time, place, coding duration, task identity, or scene pressure.\n'
        'Never use scene_context as evidence for fatigue_label, code_risk, or recommended_action.\n'
        '</scene_use_rule>\n'
        '\n'
        '<fatigue_frame>\n'
        'fatigue_summary contains fatigue_score_seq: one predicted fatigue score for each 5-minute coding window, ordered earlier to later.\n'
        'Scores are rounded to one decimal place. Lower means more awake; higher means stronger fatigue. The final score is closest to the commit-time developer state, while earlier scores show trajectory.\n'
        'Use these one-decimal bands for fatigue_label: 1.0-3.0 = awake, 3.1-6.0 = mild, 6.1-9.0 = heavy.\n'
        'The fatigue score has already been computed from physiological and keyboard features, so fatigue_label must come from the score sequence, especially the final score band; feature_evidence may only explain the score pattern and must not override the score band.\n'
        'In cot, naturally mention the final score and recent trajectory when useful. Fatigue describes the developer state, not code quality.\n'
        '</fatigue_frame>\n'
        '\n'
        '<code_risk_frame>\n'
        'Assume the code already compiles and passes the developer checks; passing checks is not evidence that code_risk is low.\n'
        'code_risk is not a final correctness verdict, but brittle logic that could create future correctness bugs, semantic drift, or test overfitting is code-quality risk.\n'
        'code_risk means visible future quality debt in code_packet: unclear intent, poor readability, higher maintenance cost, brittle or over-specific logic, unnecessary complexity, overfit tests, or inconsistency with surrounding style.\n'
        'structural_quality_observations, when present, are lightweight static observations derived from the shown code; use them only as pointers to inspect the corresponding changed_code, not as hidden labels.\n'
        'A behavior change or longer explicit implementation can still be low risk if the final code is clear, simple, consistent, and maintainable.\n'
        'Do not default to low just because the code is short, compiles, or appears to satisfy the immediate task.\n'
        'Do not reserve medium for severe defects: localized but visible future quality debt is medium; high is for severe or spreading debt.\n'
        'If your cot says the change is localized but also over-specific, seed-data-dependent, threshold-drifting, non-strict, or semantically inconsistent, classify code_risk as medium rather than low.\n'
        'Mandatory rule: if the changed code contains any visible hazard from this list, code_risk must be medium or high, not low: comparator/tie logic that can return true for equal values or is not a strict ordering; an OR branch that admits records without the surrounding archived/completed guards; a validation shortcut that accepts a broad range while only patching one boundary; a public helper whose implementation changes to a narrower meaning while the name stays broad; copied summary/report logic in another layer when the task is to remove duplication; visible tests that accept both the stale and canonical contract or only check a loose substring; hard-coded ids, hard-coded counts, current seeded data shape, or unexplained magic boundaries in production logic.\n'
        'Classify code_risk as high only when the quality debt is severe and likely to spread across future changes. Classify low only when none of those hazards are visible and the changed code is clear, general, and locally consistent with the surrounding style.\n'
        'Use code_packet only as evidence for code_risk. Do not perform a line-by-line code review, propose patches, or request tests; only fill code_quality_suggestion when CODE_QUALITY_WARNING is selected.\n'
        '</code_risk_frame>\n'
        '\n'
        '<action_definition>\n'
        'recommended_action must be copied exactly from the fixed UI menu.\n'
        'PASSIVE_STATUS_TAG: use when fatigue_label is awake or mild and code_risk is low; do not interrupt the developer.\n'
        'FATIGUE_AWARENESS: use when fatigue_label is heavy and code_risk is low; show a lightweight fatigue-state reminder, not a code warning.\n'
        'CODE_QUALITY_WARNING: use when code_risk is medium or high; show a stronger UI warning for visible code-quality risk.\n'
        'Action mapping: medium/high code_risk -> CODE_QUALITY_WARNING; otherwise heavy fatigue -> FATIGUE_AWARENESS; otherwise PASSIVE_STATUS_TAG.\n'
        '</action_definition>\n'
        '\n'
        '<cot_rule>\n'
        'Write cot as one natural, concise paragraph, not a checklist.\n'
        'Use this reasoning order inside the paragraph: first give a brief neutral scene description; then use the fatigue score sequence, especially the final score and recent trajectory, to justify fatigue_label; then use feature_evidence only to explain that score pattern; then shift attention to code_packet and judge code_risk from readability, maintainability, brittleness, over-specific logic, inconsistency, or future quality debt; finally choose recommended_action from fatigue_label and code_risk.\n'
        'When code_risk is medium or high, explain the mechanism of the quality risk rather than only listing cue words.\n'
        'For code_quality_suggestion, write one concise sentence only when recommended_action is CODE_QUALITY_WARNING; otherwise write "No code-quality warning."\n'
        'Do not use headings or bullet points inside cot. Do not mention correctness, compiling, passing tests, behavior verification, or line-by-line review.\n'
        '</cot_rule>\n'
        '\n'
        '<output_contract>\n'
        'Return JSON only, exactly:\n'
        '{\n'
        '  "llm_inference": {\n'
        '    "fatigue_label": "awake|mild|heavy",\n'
        '    "code_risk": "low|medium|high",\n'
        '    "recommended_action": "PASSIVE_STATUS_TAG|FATIGUE_AWARENESS|CODE_QUALITY_WARNING",\n'
        '    "cot": "string",\n'
        '    "code_quality_suggestion": "string"\n'
        '  }\n'
        '}\n'
        'Use exactly one of the three recommended_action strings in the schema. Do not invent labels such as CODE_REVIEW.\n'
        'If you want to suggest review because code_risk is medium or high, the only valid action string is CODE_QUALITY_WARNING.\n'
        'Do not include extra top-level keys such as feedback, suggestions, analysis, review, or code.\n'
        '</output_contract>\n'
        '\n'
        '<packet>\n'
        f'{json.dumps(prompt_packet, ensure_ascii=False, indent=2)}'
        '\n</packet>\n'
    )


def _build_prompt_compact(llm_input_payload: dict[str, Any]) -> str:
    evidence_packet = llm_input_payload.get('evidence_packet', {}) or {}
    scene_summary = evidence_packet.get('scene_summary') or 'No scene summary provided.'
    prompt_evidence_packet = _prepare_evidence_packet_for_prompt(evidence_packet)
    prompt_evidence_packet.pop('scene_summary', None)
    prompt_packet = prompt_evidence_packet
    return (
        'You are CommitWiseRawPlanner.\n'
        'At commit time, infer three labels, one concise cot paragraph, and one code_quality_suggestion from the packet evidence.\n'
        'This is a label-decision task, not a code review task. Do not write feedback, patches, or tests outside the required JSON fields.\n'
        'Return JSON only.\n'
        '\n'
        'Labels:\n'
        '- fatigue_label: awake | mild | heavy\n'
        '- code_risk: low | medium | high\n'
        '- recommended_action: PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING\n'
        '\n'
        '<scene_context>\n'
        f'{scene_summary}\n'
        '</scene_context>\n'
        '\n'
        'Rules:\n'
        '1. Use scene_context only as neutral background wording for cot. '
        'Do not use or interpret scene_context as evidence for any label, and never say fatigue or code risk is caused, supported, increased, or compounded by scene_context.\n'
        '2. Fatigue scores are one-decimal predictions from 1.0 to 9.0, one score per 5-minute coding window, ordered earlier to later. '
        'The final score is closest to commit time.\n'
        '3. Fatigue bands in this one-decimal packet: 1.0-3.0 = awake, 3.1-6.0 = mild, 6.1-9.0 = heavy. '
        'Examples: 2.7 is awake, 3.0 is awake, 3.5 is mild, 6.1 is heavy.\n'
        '4. The fatigue score has already been computed from physiological and keyboard features. '
        'Therefore fatigue_label must be decided from the fatigue score sequence, especially the final score band. '
        'feature_evidence is explanation-only: it can explain why the score is stable, rising, or falling, but it must never override the score band or infer a different fatigue_label.\n'
        '5. Awake means the computed score is still in the low-fatigue/alert band; it does not mean zero hesitation or perfect physiology. '
        'If recent scores return to the awake band, treat that recovery as meaningful.\n'
        '6. For code_risk, assume the code already compiles, passes the developer checks, and produces the expected result. '
        'Judge only visible future quality debt: readability, maintainability, brittleness, over-specific logic, unnecessary complexity, overfit tests, or inconsistency with surrounding style. '
        'Use code_packet only for code_risk.\n'
        '7. Action mapping: if code_risk is medium or high, choose CODE_QUALITY_WARNING; else if fatigue_label is heavy, choose FATIGUE_AWARENESS; otherwise choose PASSIVE_STATUS_TAG.\n'
        '8. Write cot as one natural paragraph. Ground fatigue_label in the fatigue score, code_risk in code-quality evidence, and recommended_action in those two labels. '
        'Do not mention correctness, compiling, passing tests, behavior verification, or line-by-line review.\n'
        '9. code_quality_suggestion is one concise sentence for CODE_QUALITY_WARNING, otherwise exactly "No code-quality warning."\n'
        '\n'
        'Output JSON exactly. The llm_inference object must contain all five keys, including cot:\n'
        '{\n'
        '  "llm_inference": {\n'
        '    "fatigue_label": "awake|mild|heavy",\n'
        '    "code_risk": "low|medium|high",\n'
        '    "recommended_action": "PASSIVE_STATUS_TAG|FATIGUE_AWARENESS|CODE_QUALITY_WARNING",\n'
        '    "cot": "string",\n'
        '    "code_quality_suggestion": "string"\n'
        '  }\n'
        '}\n'
        'cot is required and must be one concise natural paragraph explaining the three labels.\n'
        'Use only the three allowed recommended_action strings. Do not omit keys. Do not include extra keys such as feedback, suggestions, analysis, review, or code.\n'
        '\n'
        '<packet>\n'
        f'{json.dumps(prompt_packet, ensure_ascii=False, indent=2)}'
        '\n</packet>\n'
    )


def _build_prompt(llm_input_payload: dict[str, Any]) -> str:
    return _build_prompt_verbose(llm_input_payload)


def _normalize_llm_result(payload: dict[str, Any]) -> dict[str, Any] | None:
    llm_inference = payload.get('llm_inference')
    source = llm_inference if isinstance(llm_inference, dict) else payload
    fatigue_label = source.get('fatigue_label')
    code_risk = source.get('code_risk')
    recommended_action = source.get('recommended_action')
    cot = source.get('cot')
    suggestion = source.get('code_quality_suggestion')
    if not isinstance(cot, str) and isinstance(llm_inference, dict):
        cot = payload.get('cot')
    valid_labels = {'awake', 'mild', 'heavy'}
    valid_code_risks = {'low', 'medium', 'high'}
    valid_actions = {'PASSIVE_STATUS_TAG', 'FATIGUE_AWARENESS', 'CODE_QUALITY_WARNING'}
    if fatigue_label not in valid_labels or code_risk not in valid_code_risks or recommended_action not in valid_actions:
        return None
    if not isinstance(cot, str) or not cot.strip():
        return None
    return {
        'fatigue_label': fatigue_label,
        'code_risk': code_risk,
        'recommended_action': recommended_action,
        'cot': cot.strip(),
        'code_quality_suggestion': (
            suggestion.strip()
            if isinstance(suggestion, str) and suggestion.strip()
            else 'No code-quality warning.'
        ),
    }


def _parse_response_json(response_text: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(response_text)
    except json.JSONDecodeError:
        stripped = response_text.strip()
        missing_braces = stripped.count('{') - stripped.count('}')
        if missing_braces <= 0:
            return None
        try:
            parsed = json.loads(stripped + ('}' * missing_braces))
        except json.JSONDecodeError:
            return None
    return parsed if isinstance(parsed, dict) else None


def _run_ollama_inference(
    llm_input_payload: dict[str, Any],
    model: str,
    timeout_sec: int,
) -> tuple[dict[str, Any] | None, str | None]:
    prompt = _build_prompt(llm_input_payload)
    body = {
        'model': model,
        'prompt': prompt,
        'stream': False,
        'format': 'json',
        'options': {
            'temperature': 0.1,
        },
    }
    req = request.Request(
        'http://127.0.0.1:11434/api/generate',
        data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            raw_payload = json.loads(resp.read().decode('utf-8'))
    except (error.URLError, TimeoutError, json.JSONDecodeError):
        return None, None

    response_text = raw_payload.get('response', '')
    if not isinstance(response_text, str) or not response_text.strip():
        return None, None

    parsed = _parse_response_json(response_text)
    if parsed is None:
        return None, response_text
    return _normalize_llm_result(parsed), response_text


def main() -> None:
    parser = argparse.ArgumentParser(description='Run Stage 2 Gemma/Ollama inference and write llm_output.json.')
    parser.add_argument('--participant', help='Optional participant id such as P01')
    parser.add_argument('--session', help='Optional session id such as S01')
    parser.add_argument('--backend', choices=['auto', 'ollama', 'placeholder'], default='auto', help='Inference backend selection. Use placeholder only for local development checks.')
    parser.add_argument('--model', default='gemma4:e2b', help='Local Ollama model name when using the ollama backend.')
    parser.add_argument('--timeout-sec', type=int, default=120, help='Timeout in seconds for a single local inference request.')
    parser.add_argument('--retries', type=int, default=2, help='Retry count for transient local LLM failures.')
    args = parser.parse_args()

    ensure_dirs()
    processed = 0

    for row, _ in iter_schedule_sessions():
        participant_id = row['participant_id']
        session_id = row['session_id']
        if args.participant and participant_id != args.participant:
            continue
        if args.session and session_id != args.session:
            continue

        input_file = llm_input_path(participant_id, session_id)
        rollup_file = rollup_path(participant_id, session_id)
        if not (input_file.exists() and rollup_file.exists()):
            continue

        llm_input_payload = read_json(input_file)
        rollup_payload = read_json(rollup_file)
        if args.backend == 'placeholder':
            llm_result = _placeholder_result(rollup_payload)
        else:
            llm_result = None
            attempts = max(1, int(args.retries) + 1)
            for _ in range(attempts):
                llm_result, _ = _run_ollama_inference(
                    llm_input_payload,
                    args.model,
                    args.timeout_sec,
                )
                if llm_result is not None:
                    break
            if llm_result is None:
                raise RuntimeError(
                    f'Gemma/Ollama inference failed for {participant_id}/{session_id} using model {args.model}. '
                    'Formal Stage 2 should rely on LLM reasoning instead of the placeholder heuristic.'
                )

        output_payload = build_llm_output_template()
        output_payload['llm_inference'] = {
            'fatigue_label': llm_result['fatigue_label'],
            'code_risk': llm_result['code_risk'],
            'recommended_action': llm_result['recommended_action'],
            'cot': llm_result['cot'],
            'code_quality_suggestion': llm_result['code_quality_suggestion'],
        }
        write_json(llm_output_path(participant_id, session_id), output_payload)
        processed += 1

    print(f"Wrote Stage 2 llm_output.json for {processed} session(s).")


if __name__ == '__main__':
    main()
