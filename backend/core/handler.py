"""Entry point of the Core Lambda."""
from common.router import router
from core import (allocations_handler, audit_handler, auth_handler, donations_handler,
                  inventory_handler, requests_handler, uploads_handler)

handler = router({
    route: func
    for module in (auth_handler, requests_handler, donations_handler, inventory_handler,
                   uploads_handler, allocations_handler, audit_handler)
    for route, func in module.ROUTES.items()
})
