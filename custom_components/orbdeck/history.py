"""Recorder-backed graph queries, kept off the Home Assistant event loop."""

from datetime import timedelta
import logging

from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

from .formatting import raw_history_samples

_LOGGER = logging.getLogger(__name__)


def _query(hass, entity_id, minutes):
    from homeassistant.components.recorder.history import get_significant_states

    end = dt_util.utcnow()
    start = end - timedelta(minutes=minutes)
    rows = get_significant_states(
        hass, start, end, [entity_id],
        include_start_time_state=True, significant_changes_only=True,
        minimal_response=False, no_attributes=True,
    ).get(entity_id, [])
    changes = [(row.last_updated.timestamp(), row.state) for row in rows]
    samples = raw_history_samples(changes, start.timestamp(), end.timestamp())
    _LOGGER.debug("Recorder query for %s (%s min): %s state rows, %s samples", entity_id, minutes, len(rows), len(samples))
    return samples


async def async_graph_history(hass, entity_id, minutes):
    """Return raw samples or an empty list if Recorder is unavailable."""
    if "recorder" not in hass.config.components:
        return []
    try:
        instance = get_instance(hass)
        return await instance.async_add_executor_job(
            _query, hass, entity_id, minutes
        )
    except Exception as err:
        # Recorder errors can include SQL parameters, database URLs or values.
        # Startup, migrations and failures must not stop live values.
        _LOGGER.debug("Recorder history unavailable for %s (%s)", entity_id, type(err).__name__)
        return []
