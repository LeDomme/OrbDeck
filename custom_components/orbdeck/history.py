"""Recorder-backed graph queries, kept off the Home Assistant event loop."""

from datetime import timedelta
import logging

from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

from .formatting import history_samples

_LOGGER = logging.getLogger(__name__)


def _query(hass, entity_id, minutes, minimum, maximum):
    from homeassistant.components.recorder.history import get_significant_states

    end = dt_util.utcnow()
    start = end - timedelta(minutes=minutes)
    rows = get_significant_states(
        hass, start, end, [entity_id],
        include_start_time_state=True, significant_changes_only=True,
        minimal_response=False, no_attributes=True,
    ).get(entity_id, [])
    changes = [(row.last_updated.timestamp(), row.state) for row in rows]
    return history_samples(changes, start.timestamp(), end.timestamp(), minimum, maximum)


async def async_graph_history(hass, entity_id, minutes, minimum, maximum):
    """Return normalized samples or an empty list if Recorder is unavailable."""
    if "recorder" not in hass.config.components:
        return []
    try:
        instance = get_instance(hass)
        return await instance.async_add_executor_job(
            _query, hass, entity_id, minutes, minimum, maximum
        )
    except Exception:
        # Recorder startup, migrations or database errors must not stop live values.
        _LOGGER.debug("Recorder history unavailable for %s", entity_id, exc_info=True)
        return []
