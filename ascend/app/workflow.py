"""Downstream application dispatch and failure-state publication.

Scientific services own calculations. This boundary owns workflow eligibility,
ordered invalidation, state transitions, exception classification and persistence.
"""
from __future__ import annotations

from collections.abc import Callable

from ascend.app.contracts import Invalidate, LogEvent
from ascend.app.state import ApplicationState
from ascend.layer2.graph.service import OutsideValidatedScope
from ascend.models.case import ASCENDCase, LayerRun
from ascend.models.status import CalculationStatus, InterpretationStatus, Layer1Status
from ascend.validation.provenance import run_id


def run_downstream(
    case: ASCENDCase, attribute: str, function: Callable[[ASCENDCase], LayerRun], label: str,
    *, invalidate: Invalidate, log: LogEvent, state: ApplicationState,
) -> LayerRun:
    """Run a downstream service and retain blocked, failed and outside-scope distinctions.

    The case is saved on every completed attempt, and busy state is cleared in
    finally. Eligibility checks occur before dispatch. The supplied function may
    raise; the established exception classes determine the stored LayerRun state.
    """
    if attribute in {"layer2_1", "layer2_2", "layer3_1"}:
        invalidate(["layer3_2"], f"{label} rerun requested")
    current_layer1_states = {
        CalculationStatus.COMPLETED.value,
        CalculationStatus.COMPLETED_WITH_WARNINGS.value,
    }
    if (
        case.layer1.calculation_status not in current_layer1_states
        or case.layer1_status not in {Layer1Status.PASS.value, Layer1Status.WARN.value}
    ):
        record = LayerRun(
            attribute,
            CalculationStatus.BLOCKED.value,
            InterpretationStatus.NOT_INTERPRETABLE.value,
            error=(
                "A current validated Layer 1 result is required. "
                f"Layer 1 is {case.layer1.calculation_status!r}; rerun Layer 1 after configuration changes."
            ),
        )
        setattr(case, attribute, record)
        case.save()
        return record
    if not case.layer1.result or not case.layer1.result.get("eligibility", {}).get("layer_2_eligible"):
        record = LayerRun(attribute, CalculationStatus.BLOCKED.value, InterpretationStatus.NOT_INTERPRETABLE.value, error="Layer 1 eligibility is closed.")
        setattr(case, attribute, record)
        case.save()
        return record
    state.update(busy=True, message=f"{label}: running")
    try:
        record = function(case)
        setattr(case, attribute, record)
        state.update(message=f"{label}: {record.calculation_status}")
        log(f"{attribute}_complete", "WARN" if record.warnings else "INFO", attribute, record.calculation_status)
    except OutsideValidatedScope as exc:
        record = LayerRun(
            attribute, CalculationStatus.OUTSIDE_VALIDATED_SCOPE.value,
            InterpretationStatus.NOT_INTERPRETABLE.value, run_id=run_id(attribute),
            parent_layer1_run_id=case.layer1.run_id, warnings=[str(exc)],
        )
        setattr(case, attribute, record)
        state.update(message=f"{label}: outside validated scope")
        log(f"{attribute}_outside_scope", "INFO", attribute, str(exc))
    except (ValueError, RuntimeError) as exc:
        record = LayerRun(attribute, CalculationStatus.BLOCKED.value, InterpretationStatus.NOT_INTERPRETABLE.value, run_id=run_id(attribute), parent_layer1_run_id=case.layer1.run_id, error=str(exc))
        setattr(case, attribute, record)
        case.warnings.append(f"{label} blocked: {exc}")
        state.update(message=f"{label} blocked: {exc}")
        log(f"{attribute}_blocked", "WARN", attribute, str(exc))
    except Exception as exc:
        record = LayerRun(attribute, CalculationStatus.FAILED.value, InterpretationStatus.NOT_INTERPRETABLE.value, run_id=run_id(attribute), parent_layer1_run_id=case.layer1.run_id, error=str(exc))
        setattr(case, attribute, record)
        case.errors.append(f"{label}: {exc}")
        state.update(message=f"{label} failed: {exc}")
        log(f"{attribute}_failed", "ERROR", attribute, str(exc))
    finally:
        state.update(busy=False)
        case.save()
    return record

