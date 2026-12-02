"""The built-in agent plug-ins (customers, businesses, scammers, mules), from Phase 2 step 2 on.

Each plug-in module is imported here so that `@register` runs and configs can name it.
"""

from scamsim.agents import (
    fraudsters,  # noqa: F401 - unauthorised fraud (stolen cards, takeovers)
    mules,  # noqa: F401 - money mules
    population,  # noqa: F401 - customers, businesses, outside
    scammers,  # noqa: F401 - scammer gangs and their victims
)
